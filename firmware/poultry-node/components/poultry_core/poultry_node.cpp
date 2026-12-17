#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "node_json.h"
#include "poultry_core.h"

namespace poultry {

namespace {

constexpr int32_t SAMPLE = 2 * SECOND, PUBLISH = 30 * SECOND, FIRST_SAMPLE = 5 * SECOND;
constexpr uint32_t SENSOR_FAULT = 60 * SECOND;
constexpr double PLAUSIBLE[METRIC_COUNT][2] = {{-10, 60}, {0, 100}, {-10, 80}, {-10, 80}};  // -127 and 85 are outside (FR-POULTRY-03)

const char* const OUTPUTS[OUTPUT_COUNT] = {"fan", "heat_lamp", "lights"};
const char* const METRICS[METRIC_COUNT] = {"temperature", "humidity", "brooder_temp", "water_temp"};
const char* const FAILSAFES[FAILSAFE_COUNT] = {"air_sensor", "fan_hot", "brooder_probe", "brooder_hot", "air_hot"};

}  // namespace

// ---- start and settings ----
PoultryNode::PoultryNode(const Start& start) : BaseNode(start), sample_in_ms_(FIRST_SAMPLE), publish_in_ms_(FIRST_SAMPLE), programme_setpoint_(NAN) {
    std::fill(reading_, reading_ + METRIC_COUNT, NAN);
    std::string text;
    // Defaults are used, but never written, when a stored value cannot be read (NFR-REL-11)
    if (store_.load("config", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        parse_config(body, config_);
        cJSON_Delete(body);
    }
    double value;
    if (store_.load("setpoint", text) == Load::ok && sscanf(text.c_str(), "%lf", &value) == 1 && value >= 20 && value <= 35) programme_setpoint_ = value;
    unsigned long long brooder, water;
    if (store_.load("probes", text) == Load::ok && sscanf(text.c_str(), "%llx %llx", &brooder, &water) == 2) auto_brooder_ = brooder, auto_water_ = water;
    update_setpoint();
}

bool PoultryNode::configure(const cJSON* body) {
    Config next = config_;
    if (!parse_config(body, next) || next.version == config_.version || !store_.save("config", config_json(next))) return false;
    config_ = next;
    control(0);
    return true;
}

// ---- measurement ----
// Without a choice of the admin, the first probe is the brooder probe. The node stores this: if it chose again after
// a restart with a broken brooder probe, the lamp would follow the water temperature and could overheat the chicks.
void PoultryNode::choose_probes(const Inputs& in) {
    const auto found = [&in](uint64_t rom) { return std::any_of(in.probes, in.probes + in.probe_count, [rom](const Probe& p) { return p.rom == rom; }); };
    const auto first_except = [this](uint64_t other) {
        for (int i = 0; i < found_count_; i++)
            if (found_[i] != other) return found_[i];
        return uint64_t{0};
    };
    uint64_t brooder = auto_brooder_, water = auto_water_;
    if (config_.measured[M_BROODER] && !config_.brooder_probe && (!brooder || brooder == config_.water_probe)) brooder = first_except(config_.water_probe);
    const uint64_t in_brooder = !config_.measured[M_BROODER] ? 0 : config_.brooder_probe ? config_.brooder_probe : brooder;
    if (!config_.water_probe && (water == in_brooder || !found(water))) {
        const uint64_t other = first_except(in_brooder);
        if (other || water == in_brooder) water = other;
    }
    if (brooder == auto_brooder_ && water == auto_water_) return;
    auto_brooder_ = brooder;
    auto_water_ = water;
    store_.save("probes", rom_text(brooder) + " " + rom_text(water));
}

void PoultryNode::sample(const Inputs& in) {
    found_count_ = in.probe_count;
    for (int i = 0; i < found_count_; i++) found_[i] = in.probes[i].rom;
    std::sort(found_, found_ + found_count_);
    choose_probes(in);

    const auto probe = [&in](uint64_t rom) {
        for (int i = 0; i < in.probe_count; i++)
            if (in.probes[i].rom == rom) return in.probes[i].value;
        return Sample{};
    };
    const Sample raw[METRIC_COUNT] = {in.temperature, in.humidity, probe(config_.brooder_probe ? config_.brooder_probe : auto_brooder_),
                                      probe(config_.water_probe ? config_.water_probe : auto_water_)};
    for (int m = 0; m < METRIC_COUNT; m++) {
        const bool good = config_.measured[m] && raw[m].ok && raw[m].value >= PLAUSIBLE[m][0] && raw[m].value <= PLAUSIBLE[m][1];
        reading_[m] = good ? raw[m].value : NAN;
    }
    sampled_ = true;
}

void PoultryNode::publish_readings() {
    cJSON* body = cJSON_CreateObject();
    cJSON* list = cJSON_AddArrayToObject(body, "readings");
    for (int m = 0; m < METRIC_COUNT; m++) {
        if (!config_.measured[m] || (m == M_WATER && !config_.water_probe && !auto_water_)) continue;  // disabled, or only one probe
        cJSON* item = cJSON_CreateObject();
        add_text(item, "metric", METRICS[m]);
        add_number(item, "value", rounded(reading_[m], 100));
        add_text(item, "quality", std::isnan(reading_[m]) ? "fault" : "good");
        cJSON_AddItemToArray(list, item);
    }
    send("telemetry", body, 0, false);
}

// ---- programmes ----
// Heat lamp setpoint for the age of the flock (FR-POULTRY-14). The first day has the number 1.
void PoultryNode::update_setpoint() {
    setpoint_ = config_.lamp_setpoint;
    if (!config_.brooding) return;
    if (!time_valid()) {
        if (!std::isnan(programme_setpoint_)) setpoint_ = programme_setpoint_;
        return;
    }
    const int day = static_cast<int>(local_ms() / (24 * 60 * MINUTE) - config_.brooding_start) + 1;
    setpoint_ = config_.steps.front().setpoint;
    for (const Step& step : config_.steps)
        if (step.day <= day) setpoint_ = step.setpoint;
    if (std::fabs(setpoint_ - programme_setpoint_) < 0.005) return;
    cJSON* data = cJSON_CreateObject();
    add_text(data, "result", "changed");
    add_number(data, "from", programme_setpoint_);
    add_number(data, "to", setpoint_);
    add_number(data, "day", day);
    event("setpoint", data);
    programme_setpoint_ = setpoint_;
    char text[16];
    snprintf(text, sizeof text, "%.2f", setpoint_);
    store_.save("setpoint", text);
}

// Without valid time the lights stay OFF (FR-POULTRY-11)
bool PoultryNode::lights_planned() const {
    if (!time_valid()) return false;
    const int64_t since = (local_ms() / SECOND + 86400 - config_.lights_on * 60) % 86400;
    return since < config_.light_hours * 3600;
}

// ---- control ----
void PoultryNode::tick(uint32_t dt, const Inputs& in) {
    advance(dt);
    sample_in_ms_ -= static_cast<int32_t>(dt);
    if (sample_in_ms_ <= 0) {
        sample_in_ms_ = SAMPLE;
        sample(in);
    }
    for (Override& item : override_) item.left_ms = sub(item.left_ms, dt);
    control(dt);
    publish_in_ms_ -= static_cast<int32_t>(dt);
    if (publish_in_ms_ <= 0) {
        publish_in_ms_ = PUBLISH;
        publish_readings();
    }
    report(dt);
}

void PoultryNode::control(uint32_t dt) {
    update_setpoint();
    const double air = reading_[M_AIR], brooder = reading_[M_BROODER];
    bool active[FAILSAFE_COUNT] = {};
    const char* blocked = nullptr;
    if (sampled_) {
        if (std::isnan(air)) {
            air_lost_ms_ = std::min(air_lost_ms_ + dt, SENSOR_FAULT);  // a short gap keeps the last decision
        } else {
            air_lost_ms_ = 0;
            fan_rule_ = air > config_.fan_on || (fan_rule_ && air >= config_.fan_off);
        }
        active[F_AIR_SENSOR] = air_lost_ms_ >= SENSOR_FAULT;
        if (active[F_AIR_SENSOR]) fan_rule_ = false;
        active[F_FAN_HOT] = fan_rule_;

        if (!std::isnan(brooder)) lamp_rule_ = brooder <= setpoint_ - 1 || (lamp_rule_ && brooder < setpoint_ + 1);
        const Failsafe reason = std::isnan(brooder) ? F_BROODER_PROBE : brooder > CUT_OFF ? F_BROODER_HOT : fan_rule_ ? F_AIR_HOT : FAILSAFE_COUNT;
        if (reason != FAILSAFE_COUNT) {
            active[reason] = true;
            blocked = FAILSAFES[reason];
            lamp_rule_ = false;
            override_[HEAT_LAMP] = {};  // a manual ON does not come back afterwards
        }
    }
    for (int f = 0; f < FAILSAFE_COUNT; f++) {
        if (active[f] == failsafe_[f]) continue;
        failsafe_[f] = active[f];
        cJSON* data = cJSON_CreateObject();
        add_text(data, "channel", FAILSAFES[f]);
        add_text(data, "result", active[f] ? "started" : "ended");
        event("failsafe", data);
    }
    drive(FAN, fan_forced(), fan_rule_ ? "hot" : fan_forced() ? "air_sensor" : "auto");
    drive(HEAT_LAMP, lamp_rule_, blocked ? blocked : "auto");
    drive(LIGHTS, lights_planned(), time_valid() ? "auto" : "no_time");
}

// The fan rule beats a manual OFF; otherwise a running override beats the automatic value (FR-POULTRY-06, -15)
void PoultryNode::drive(Output output, bool automatic, const char* source) {
    const Override& item = override_[output];
    if (config_.pin[output] < 0) {
        on_[output] = false;
        source_[output] = "disabled";
    } else if (item.left_ms > 0 && !(output == FAN && automatic)) {
        on_[output] = item.on;
        source_[output] = "override";
    } else {
        on_[output] = automatic;
        source_[output] = source;
    }
}

std::string PoultryNode::broken_sensors() const {
    std::string names;
    for (int m = 0; m < METRIC_COUNT; m++)
        if (config_.measured[m] && std::isnan(reading_[m])) names += std::string(" ") + METRICS[m] + " ";
    return names;
}

// ---- messages ----
void PoultryNode::maintenance_changed() {
    if (maintenance()) std::fill(override_, override_ + OUTPUT_COUNT, Override{});
}

const char* PoultryNode::execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON*) {
    if (maintenance() && action != "off") return "maintenance_active";
    const auto name = std::find_if(OUTPUTS, OUTPUTS + OUTPUT_COUNT, [&channel](const char* o) { return channel == o; });
    if (name == OUTPUTS + OUTPUT_COUNT || (action != "on" && action != "off" && action != "auto")) return "rejected";
    const Output output = static_cast<Output>(name - OUTPUTS);
    if (config_.pin[output] < 0) return "rejected";
    if (action == "auto") {
        override_[output] = {};
        return nullptr;
    }
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(params, "duration_sec");
    if (!cJSON_IsNumber(item) || !(item->valuedouble >= 60 && item->valuedouble <= 43200)) return "duration_out_of_range";
    const bool on = action == "on";
    if (output == FAN && !on && fan_forced()) return "failsafe_active";
    if (output == HEAT_LAMP && on && lamp_blocked()) return "failsafe_active";
    override_[output] = {on, static_cast<int32_t>(std::lround(item->valuedouble * SECOND))};
    return nullptr;
}

void PoultryNode::add_state(cJSON* body) const {
    cJSON_AddBoolToObject(body, "time_valid", time_valid());
    cJSON* outputs = cJSON_AddObjectToObject(body, "outputs");
    for (int o = 0; o < OUTPUT_COUNT; o++) {
        cJSON* item = cJSON_AddObjectToObject(outputs, OUTPUTS[o]);
        cJSON_AddBoolToObject(item, "on", on_[o]);
        add_text(item, "source", source_[o]);
        add_number(item, "remaining_sec", override_[o].left_ms ? seconds(override_[o].left_ms) : NAN);
    }
    cJSON* failsafes = cJSON_AddArrayToObject(body, "failsafes");
    for (int f = 0; f < FAILSAFE_COUNT; f++)
        if (failsafe_[f]) cJSON_AddItemToArray(failsafes, cJSON_CreateString(FAILSAFES[f]));
    cJSON_AddNumberToObject(body, "setpoint", setpoint_);
    cJSON* probes = cJSON_AddArrayToObject(body, "probes");
    for (int i = 0; i < found_count_; i++) cJSON_AddItemToArray(probes, cJSON_CreateString(rom_text(found_[i]).c_str()));
}

std::string PoultryNode::state_key() const {
    std::string key = std::to_string(std::lround(setpoint_ * 100));
    for (int o = 0; o < OUTPUT_COUNT; o++) key += std::string(on_[o] ? " 1 " : " 0 ") + source_[o] + (override_[o].left_ms ? " t" : "");
    for (bool active : failsafe_) key += active ? " 1" : " 0";
    for (int i = 0; i < found_count_; i++) key += " " + rom_text(found_[i]);
    return key;
}

}  // namespace poultry
