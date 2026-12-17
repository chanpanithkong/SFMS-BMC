#include <algorithm>
#include <cmath>
#include <cstring>

#include "house_core.h"
#include "node_json.h"

namespace house {

namespace {

constexpr uint32_t DEBOUNCE = 40;
const char* const KINDS[KIND_COUNT] = {"lamp", "fan", "appliance"};

bool parse_output(const cJSON* item, const cJSON* channels, uint64_t& used, OutputSpec& spec) {
    spec.key = item->string;
    if (spec.key.empty() || spec.key.size() > 24 || spec.key.find(' ') != std::string::npos) return false;
    const char* name = text_of(item, "kind");
    const auto kind = std::find_if(KINDS, KINDS + KIND_COUNT, [name](const char* k) { return !strcmp(k, name); });
    if (kind == KINDS + KIND_COUNT) return false;
    spec.kind = static_cast<Kind>(kind - KINDS);
    if (!parse_pin(cJSON_GetObjectItemCaseSensitive(channels, item->string), Pin::OUTPUT, used, spec.pin)) return false;

    Reader read{item};
    if (spec.kind == APPLIANCE) {
        // Never with a push-button or with "restore": an appliance starts only after a confirmation (FR-HOUSE-08)
        read.integer("max_runtime_sec", spec.max_runtime_sec, 60, MAX_RUNTIME_SEC);
        return read.good && spec.max_runtime_sec > 0;
    }
    read.boolean("restore", spec.restore);
    const cJSON* button = cJSON_GetObjectItemCaseSensitive(item, "button");
    return read.good && (!button || parse_pin(button, Pin::INPUT, used, spec.button));
}

}  // namespace

bool parse_config(const cJSON* body, Config& config) {
    const cJSON* version = cJSON_GetObjectItemCaseSensitive(body, "version");
    const cJSON* outputs = cJSON_GetObjectItemCaseSensitive(cJSON_GetObjectItemCaseSensitive(body, "house"), "outputs");
    const cJSON* channels = cJSON_GetObjectItemCaseSensitive(body, "channels");
    if (!cJSON_IsNumber(version) || version->valueint < 1 || !cJSON_IsObject(outputs) || cJSON_GetArraySize(outputs) > MAX_OUTPUTS) return false;
    Config next;
    next.version = version->valueint;
    uint64_t used = 0;
    const cJSON* item;
    cJSON_ArrayForEach(item, outputs) {
        OutputSpec spec;
        if (!parse_output(item, channels, used, spec)) return false;
        next.outputs.push_back(spec);
    }
    config = next;
    return true;
}

std::string config_json(const Config& config) {
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "version", config.version);
    cJSON* channels = cJSON_AddObjectToObject(body, "channels");
    cJSON* outputs = cJSON_AddObjectToObject(cJSON_AddObjectToObject(body, "house"), "outputs");
    for (const OutputSpec& spec : config.outputs) {
        add_text(channels, spec.key.c_str(), pin_name(spec.pin).c_str());
        cJSON* item = cJSON_AddObjectToObject(outputs, spec.key.c_str());
        add_text(item, "kind", KINDS[spec.kind]);
        if (spec.kind == APPLIANCE) add_number(item, "max_runtime_sec", spec.max_runtime_sec);
        if (spec.restore) cJSON_AddBoolToObject(item, "restore", true);
        if (spec.button >= 0) add_text(item, "button", pin_name(spec.button).c_str());
    }
    return take(body);
}

// ---- start and settings ----
HouseNode::HouseNode(const Start& start) : BaseNode(start) {
    std::string text;
    if (store_.load("config", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        parse_config(body, config_);
        cJSON_Delete(body);
    }
    if (store_.load("last", last_) != Load::ok) last_.clear();
    apply(last_);
}

void HouseNode::apply(const std::string& last) {
    std::vector<Output> next;
    for (const OutputSpec& spec : config_.outputs) {
        const auto old = std::find_if(outputs_.begin(), outputs_.end(), [&spec](const Output& o) {
            return o.spec.key == spec.key && o.spec.kind == spec.kind && o.spec.pin == spec.pin;
        });
        Output output;
        if (old != outputs_.end()) {
            output = *old;
            if (output.spec.button != spec.button) output.contact = output.pressed = true;
            // A lower limit applies at once
            if (spec.kind == APPLIANCE && output.on) output.left_ms = std::min(output.left_ms, spec.max_runtime_sec * SECOND);
        } else if (spec.restore && last.find(" " + spec.key + " ") != std::string::npos) {
            // Everything else starts OFF (NFR-REL-01, NFR-REL-02)
            output.on = true;
            output.source = "restored";
        }
        output.spec = spec;
        next.push_back(output);
    }
    outputs_.swap(next);
    save_last();
}

bool HouseNode::configure(const cJSON* body) {
    Config next;
    if (!parse_config(body, next) || next.version == config_.version || !store_.save("config", config_json(next))) return false;
    config_ = next;
    apply("");
    return true;
}

// A timed run is not restored: the end of its timer would be lost. Written only after a change, to spare the flash.
void HouseNode::save_last() {
    std::string last = " ";  // never empty: an empty value cannot be told from a missing one
    for (const Output& output : outputs_)
        if (output.spec.restore && output.on && output.left_ms == 0) last += " " + output.spec.key + " ";
    if (last != last_ && store_.save("last", last)) last_ = last;
}

// ---- control ----
void HouseNode::set(Output& output, bool on, const char* source, int32_t ms) {
    output.on = on;
    output.source = source;
    output.left_ms = on ? ms : 0;
    output.full = output.cutoff = false;
    save_last();
}

void HouseNode::press(Output& output) {
    if (maintenance()) return;
    set(output, !output.on, "button");
    cJSON* data = cJSON_CreateObject();
    add_text(data, "channel", output.spec.key.c_str());
    add_text(data, "result", output.on ? "on" : "off");
    add_text(data, "source", "button");
    event("output", data);
}

void HouseNode::buttons(uint32_t dt, uint64_t closed) {
    for (Output& output : outputs_) {
        if (output.spec.button < 0) continue;
        const bool contact = closed >> output.spec.button & 1;
        output.contact_ms = contact == output.contact ? output.contact_ms + dt : 0;
        output.contact = contact;
        if (output.contact_ms < DEBOUNCE || contact == output.pressed) continue;
        output.pressed = contact;
        if (contact) press(output);
    }
}

void HouseNode::tick(uint32_t dt, uint64_t closed) {
    advance(dt);
    for (Output& output : outputs_) {
        if (output.left_ms == 0 || (output.left_ms = sub(output.left_ms, dt)) > 0) continue;
        const bool full = output.full;
        set(output, false, "timer");
        if (!full) continue;
        output.cutoff = true;
        cJSON* data = cJSON_CreateObject();
        add_text(data, "channel", output.spec.key.c_str());
        add_text(data, "result", "off");
        add_number(data, "duration_sec", output.spec.max_runtime_sec);
        event("cutoff", data);
    }
    buttons(dt, closed);
    report(dt);
}

uint64_t HouseNode::on_pins() const {
    uint64_t pins = 0;
    for (const Output& output : outputs_)
        if (output.on) pins |= 1ULL << output.spec.pin;
    return pins;
}

// ---- messages ----
void HouseNode::maintenance_changed() {
    if (!maintenance()) return;
    for (Output& output : outputs_)
        if (output.on) set(output, false, "maintenance");
}

// Lamps and fans stay as they are; the restart then switches them OFF like a power cut
void HouseNode::update_started() {
    for (Output& output : outputs_)
        if (output.spec.kind == APPLIANCE && output.on) set(output, false, "update");
}

const char* HouseNode::execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) {
    if (maintenance() && action != "off") return "maintenance_active";
    const auto found = std::find_if(outputs_.begin(), outputs_.end(), [&channel](const Output& o) { return o.spec.key == channel; });
    if (found == outputs_.end() || (action != "on" && action != "off")) return "rejected";
    Output& output = *found;
    if (action == "off") {
        set(output, false, "command");
        return nullptr;
    }
    const bool appliance = output.spec.kind == APPLIANCE;
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(params, "duration_sec");
    int32_t ms = 0;
    if (item && !cJSON_IsNull(item)) {
        if (!cJSON_IsNumber(item) || !(item->valuedouble >= 1 && item->valuedouble <= (appliance ? output.spec.max_runtime_sec : MAX_TIMER_SEC)))
            return "duration_out_of_range";
        ms = static_cast<int32_t>(std::lround(item->valuedouble * SECOND));
    }
    if (appliance && updating()) return "updating";
    if (!appliance) {
        set(output, true, "command", ms);
        return nullptr;
    }
    if (output.on) {
        cJSON_AddBoolToObject(data, "already_on", true);  // never extends a run (FR-HOUSE-10)
    } else {
        set(output, true, "command", ms ? ms : output.spec.max_runtime_sec * SECOND);
        output.full = ms == 0;  // a chosen duration is a planned end, not a cut-off
    }
    add_number(data, "remaining_sec", seconds(output.left_ms));
    return nullptr;
}

void HouseNode::add_state(cJSON* body) const {
    cJSON_AddBoolToObject(body, "time_valid", time_valid());
    cJSON* outputs = cJSON_AddObjectToObject(body, "outputs");
    for (const Output& output : outputs_) {
        cJSON* item = cJSON_AddObjectToObject(outputs, output.spec.key.c_str());
        cJSON_AddBoolToObject(item, "on", output.on);
        add_text(item, "source", output.source);
        add_number(item, "remaining_sec", output.left_ms ? seconds(output.left_ms) : NAN);
        if (output.spec.kind == APPLIANCE) cJSON_AddBoolToObject(item, "cutoff", output.cutoff);
    }
}

std::string HouseNode::state_key() const {
    std::string key;
    for (const Output& output : outputs_) {
        key += output.spec.key + (output.on ? " 1 " : " 0 ") + output.source;
        key += output.left_ms ? " t" : output.cutoff ? " c" : " -";
    }
    return key;
}

}  // namespace house
