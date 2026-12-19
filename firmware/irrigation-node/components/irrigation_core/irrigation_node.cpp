#include <algorithm>
#include <cmath>
#include <cstring>

#include "irrigation_core.h"
#include "node_json.h"

namespace irrigation {

namespace {

constexpr int32_t VALVE_DELAY = 2 * SECOND;  // between a valve and the pump (FR-IRR-27)
constexpr int32_t NO_FLOW = 30 * SECOND;     // FR-IRR-30
constexpr int32_t WATER_BACK = 60 * SECOND;  // FR-IRR-29
constexpr int32_t LEAK = 60 * SECOND;        // FR-IRR-46
constexpr int32_t SAMPLE = 10 * SECOND, PUBLISH = 30 * SECOND, SAVE = 300 * SECOND;
constexpr int64_t DAY_MS = 86400000LL;
const char* const MODES[] = {"timer", "moisture", "moisture_timer"};

bool starts_with(const char* text, const char* head) { return strncmp(text, head, strlen(head)) == 0; }

bool parse_times(const cJSON* list, std::vector<StartTime>& times) {
    if (!list) return true;
    if (!cJSON_IsArray(list) || cJSON_GetArraySize(list) > MAX_TIMES) return false;
    const cJSON* item;
    cJSON_ArrayForEach(item, list) {
        StartTime time;
        time.at = -1;
        Reader read{item};
        read.clock("at", time.at);
        read.integer("minutes", time.minutes, 1, MAX_RUN_MIN);
        const cJSON* days = cJSON_GetObjectItemCaseSensitive(item, "days");
        if (!read.good || time.at < 0 || time.minutes < 1 || !cJSON_IsArray(days) || cJSON_GetArraySize(days) == 0) return false;
        const cJSON* day;
        cJSON_ArrayForEach(day, days) {
            if (!cJSON_IsNumber(day) || day->valuedouble != std::floor(day->valuedouble) || day->valueint < 1 || day->valueint > 7) return false;
            time.days |= 1 << day->valueint;
        }
        times.push_back(time);
    }
    return true;
}

bool parse_bed(const cJSON* item, const Config& config, int8_t pin, uint32_t& probes_used, BedSpec& spec) {
    spec.key = item->string;
    spec.pin = pin;
    if (!cJSON_IsObject(item)) return false;
    Reader read{item};
    const char* mode = text_of(item, "mode");
    if (cJSON_GetObjectItemCaseSensitive(item, "mode")) {
        const auto found = std::find_if(MODES, MODES + 3, [mode](const char* m) { return !strcmp(m, mode); });
        if (found == MODES + 3) return false;
        spec.mode = static_cast<Mode>(found - MODES);
    }
    const cJSON* probe = cJSON_GetObjectItemCaseSensitive(item, "probe");
    if (probe && !cJSON_IsNull(probe)) {
        if (!cJSON_IsString(probe)) return false;
        for (size_t i = 0; i < config.probes.size(); i++)
            if (config.probes[i].key == probe->valuestring) spec.probe = static_cast<int>(i);
        if (spec.probe < 0 || (probes_used >> spec.probe & 1)) return false;  // one probe belongs to one bed
        probes_used |= 1u << spec.probe;
    }
    read.integer("run_limit_min", spec.run_limit_min, 1, MAX_RUN_MIN);
    read.integer("daily_limit_min", spec.daily_limit_min, 1, MAX_DAILY_MIN);
    read.integer("start_pct", spec.start_pct, 10, 80);
    read.integer("stop_pct", spec.stop_pct, 15, 95);
    read.integer("rest_min", spec.rest_min, 30, 1440);
    read.clock("from", spec.from);
    read.clock("to", spec.to);
    read.integer("cycle_on_min", spec.cycle_on_min, 0, 30);
    read.integer("cycle_off_min", spec.cycle_off_min, 1, 60);
    return read.good && parse_times(cJSON_GetObjectItemCaseSensitive(item, "times"), spec.times) && (spec.mode == TIMER || spec.probe >= 0) &&
           spec.daily_limit_min >= spec.run_limit_min && spec.stop_pct >= spec.start_pct + 5;
}

}  // namespace

bool parse_config(const cJSON* body, Config& config) {
    const cJSON* version = cJSON_GetObjectItemCaseSensitive(body, "version");
    const cJSON* channels = cJSON_GetObjectItemCaseSensitive(body, "channels");
    const cJSON* settings = cJSON_GetObjectItemCaseSensitive(body, "irrigation");
    if (!cJSON_IsNumber(version) || version->valueint < 1 || !cJSON_IsObject(channels) || !cJSON_IsObject(settings)) return false;
    Config next;
    next.version = version->valueint;
    uint64_t used = 0;
    std::map<std::string, int8_t> valves;
    const cJSON* item;
    cJSON_ArrayForEach(item, channels) {
        const char* key = item->string;
        int8_t pin = -1;
        bool good;
        if (!strcmp(key, "pump")) good = parse_pin(item, Pin::OUTPUT, used, next.pump);
        else if (!strcmp(key, "main_valve")) good = parse_pin(item, Pin::OUTPUT, used, next.main_valve);
        else if (!strcmp(key, "float")) good = parse_pin(item, Pin::INPUT, used, next.float_pin);
        else if (!strcmp(key, "flow")) good = parse_pin(item, Pin::INPUT, used, next.flow);
        else if (!strcmp(key, "rain")) good = parse_pin(item, Pin::INPUT, used, next.rain);
        else if (starts_with(key, "bed_")) {
            good = parse_pin(item, Pin::OUTPUT, used, pin);
            valves[key] = pin;
        } else if (starts_with(key, "moisture_")) {
            good = parse_pin(item, Pin::ANALOG, used, pin) && next.probes.size() < MAX_PROBES;
            next.probes.push_back({key, pin});
        } else {
            good = false;
        }
        if (!good) return false;
    }
    const char* source = text_of(settings, "source");
    if (strcmp(source, "pump") && strcmp(source, "mains")) return false;
    next.pump_source = !strcmp(source, "pump");
    if (next.pump_source && (next.pump < 0 || next.float_pin < 0)) return false;  // dry-run protection is not optional (FR-IRR-23)
    Reader read{settings};
    read.integer("beds_at_once", next.beds_at_once, 1, 4);
    read.integer("rain_hold_h", next.rain_hold_h, 0, 48);
    const cJSON* beds = cJSON_GetObjectItemCaseSensitive(settings, "beds");
    if (!read.good || !cJSON_IsObject(beds) || cJSON_GetArraySize(beds) > MAX_BEDS) return false;
    uint32_t probes_used = 0;
    cJSON_ArrayForEach(item, beds) {
        const auto valve = valves.find(item->string);
        BedSpec spec;
        if (valve == valves.end() || !parse_bed(item, next, valve->second, probes_used, spec)) return false;
        next.beds.push_back(spec);
    }
    config = next;
    return true;
}

std::string config_json(const Config& config) {
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "version", config.version);
    cJSON* channels = cJSON_AddObjectToObject(body, "channels");
    const std::pair<const char*, int8_t> fixed[] = {
        {"pump", config.pump}, {"main_valve", config.main_valve}, {"float", config.float_pin}, {"flow", config.flow}, {"rain", config.rain}};
    for (const auto& [key, pin] : fixed)
        if (pin >= 0) add_text(channels, key, pin_name(pin).c_str());
    for (const ProbeSpec& probe : config.probes) add_text(channels, probe.key.c_str(), pin_name(probe.pin).c_str());
    for (const BedSpec& bed : config.beds) add_text(channels, bed.key.c_str(), pin_name(bed.pin).c_str());
    cJSON* settings = cJSON_AddObjectToObject(body, "irrigation");
    add_text(settings, "source", config.pump_source ? "pump" : "mains");
    add_number(settings, "beds_at_once", config.beds_at_once);
    add_number(settings, "rain_hold_h", config.rain_hold_h);
    cJSON* beds = cJSON_AddObjectToObject(settings, "beds");
    for (const BedSpec& bed : config.beds) {
        cJSON* item = cJSON_AddObjectToObject(beds, bed.key.c_str());
        add_text(item, "mode", MODES[bed.mode]);
        add_text(item, "probe", bed.probe >= 0 ? config.probes[bed.probe].key.c_str() : nullptr);
        const std::pair<const char*, int> numbers[] = {
            {"run_limit_min", bed.run_limit_min}, {"daily_limit_min", bed.daily_limit_min}, {"start_pct", bed.start_pct}, {"stop_pct", bed.stop_pct},
            {"rest_min", bed.rest_min}, {"cycle_on_min", bed.cycle_on_min}, {"cycle_off_min", bed.cycle_off_min}};
        for (const auto& [key, value] : numbers) add_number(item, key, value);
        add_text(item, "from", clock_text(bed.from).c_str());
        add_text(item, "to", clock_text(bed.to).c_str());
        cJSON* times = cJSON_AddArrayToObject(item, "times");
        for (const StartTime& time : bed.times) {
            cJSON* entry = cJSON_CreateObject();
            add_text(entry, "at", clock_text(time.at).c_str());
            cJSON* days = cJSON_AddArrayToObject(entry, "days");
            for (int day = 1; day <= 7; day++)
                if (time.days >> day & 1) cJSON_AddItemToArray(days, cJSON_CreateNumber(day));
            add_number(entry, "minutes", time.minutes);
            cJSON_AddItemToArray(times, entry);
        }
    }
    return take(body);
}

// ---- start and settings ----
IrrigationNode::IrrigationNode(const Start& start) : BaseNode(start) {
    std::string text;
    if (store_.load("config", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        parse_config(body, config_);
        cJSON_Delete(body);
    }
    if (store_.load("cal", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        const cJSON* item;
        cJSON_ArrayForEach(item, body) {
            const cJSON* dry = cJSON_GetObjectItemCaseSensitive(item, "dry");
            const cJSON* wet = cJSON_GetObjectItemCaseSensitive(item, "wet");
            if (cJSON_IsNumber(dry) && cJSON_IsNumber(wet) && std::abs(dry->valueint - wet->valueint) >= MIN_GAP) cal_[item->string] = {dry->valueint, wet->valueint};
        }
        cJSON_Delete(body);
    }
    if (store_.load("used", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        const cJSON* day = cJSON_GetObjectItemCaseSensitive(body, "day");
        used_day_ = cJSON_IsNumber(day) ? static_cast<int64_t>(day->valuedouble) : -1;
        const cJSON* item;
        cJSON_ArrayForEach(item, cJSON_GetObjectItemCaseSensitive(body, "beds")) {
            if (cJSON_IsNumber(item)) used_[item->string] = static_cast<int32_t>(item->valuedouble);
        }
        cJSON_Delete(body);
    }
    // A run that a power cut ended is never resumed (FR-IRR-26). Its minutes still count for the day.
    if (store_.load("run", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        const std::string bed = text_of(body, "bed"), trigger = text_of(body, "trigger");
        const cJSON* watered = cJSON_GetObjectItemCaseSensitive(body, "watered");
        const cJSON* planned = cJSON_GetObjectItemCaseSensitive(body, "planned");
        const int32_t watered_ms = cJSON_IsNumber(watered) ? static_cast<int32_t>(watered->valuedouble * SECOND) : 0;
        if (!bed.empty()) {
            used_[bed] += watered_ms;
            save_used();
            record(bed, trigger.c_str(), "interrupted", watered_ms, cJSON_IsNumber(planned) ? static_cast<int32_t>(planned->valuedouble * SECOND) : 0, NAN,
                   NAN, nullptr);
        }
        cJSON_Delete(body);
        store_.erase("run");
    }
}

bool IrrigationNode::configure(const cJSON* body) {
    Config next;
    if (!parse_config(body, next) || next.version == config_.version || !store_.save("config", config_json(next))) return false;
    const bool moved = next.pump_source != config_.pump_source;
    config_ = next;
    for (Run& run : runs_) {
        const BedSpec* spec = bed(run.bed);
        if (!spec || moved) {  // a new water source stops every run first (FR-IRR-23)
            run.result = "stopped";
            run.reason = "settings";
        } else {
            run.planned_ms = std::min(run.planned_ms, spec->run_limit_min * MINUTE);  // a lower limit applies at once
        }
        if (!config_.pump_source && run.phase == OPENING) run.phase = WATERING;  // no pump: no delays
    }
    decide(0, last_);
    return true;
}

const BedSpec* IrrigationNode::bed(const std::string& key) const {
    for (const BedSpec& spec : config_.beds)
        if (spec.key == key) return &spec;
    return nullptr;
}

double IrrigationNode::moisture_of(const BedSpec& spec) const {
    if (spec.probe < 0) return NAN;
    const auto found = moisture_.find(config_.probes[spec.probe].key);
    return found == moisture_.end() ? NAN : found->second;
}

// ---- daily totals (FR-IRR-31) ----
int64_t IrrigationNode::today() {
    if (!time_valid()) return used_day_;
    const int64_t day = local_ms() / DAY_MS;
    if (day != used_day_) {
        used_day_ = day;
        used_.clear();
        save_used();
    }
    return day;
}

int32_t IrrigationNode::used_ms(const std::string& key) {
    today();
    int32_t total = used_.count(key) ? used_[key] : 0;
    for (const Run& run : runs_)
        if (run.bed == key) total += run.watered_ms;
    return total;
}

void IrrigationNode::save_used() {
    cJSON* body = cJSON_CreateObject();
    add_number(body, "day", used_day_ >= 0 ? static_cast<double>(used_day_) : NAN);
    cJSON* beds = cJSON_AddObjectToObject(body, "beds");
    for (const auto& [key, ms] : used_) add_number(beds, key.c_str(), ms);
    store_.save("used", take(body));
}

// ---- rules ----
void IrrigationNode::tick(uint32_t dt, const Inputs& inputs) {
    advance(dt);
    uptime_ms_ += dt;
    decide(dt, inputs);
    report(dt);
}

void IrrigationNode::decide(uint32_t dt, const Inputs& inputs) {
    last_ = inputs;
    // tank (FR-IRR-29): low at once, water again only after 60 s without a gap
    water_ms_ = inputs.water ? std::min(water_ms_ + static_cast<int32_t>(dt), 1000 * MINUTE) : 0;
    if (config_.pump_source && !inputs.water) tank_low_ = true;
    else if (water_ms_ >= WATER_BACK || !config_.pump_source) tank_low_ = false;
    // leak (FR-IRR-46): flow while every valve is closed. In maintenance mode people open taps by hand
    if (config_.flow < 0) {
        leak_ = false;
        leak_ms_ = 0;
    } else if (any_valve_open() || maintenance() || inputs.flow == leak_) {
        leak_ms_ = 0;
    } else if ((leak_ms_ += static_cast<int32_t>(dt)) >= LEAK) {
        leak_ = !leak_;
        leak_ms_ = 0;
    }
    // rain (FR-IRR-38)
    rain_left_ms_ = config_.rain >= 0 && inputs.rain ? config_.rain_hold_h * 60 * MINUTE : sub(rain_left_ms_, dt);
    // probes: a cut cable reads as a fault, never as dry soil (FR-IRR-36)
    sample_in_ -= static_cast<int32_t>(dt);
    const bool sampled = sample_in_ <= 0;
    if (sampled) {
        sample_in_ = SAMPLE;
        for (size_t i = 0; i < config_.probes.size(); i++) {
            const ProbeSpec& probe = config_.probes[i];
            const auto cal = cal_.find(probe.key);
            const int dry = cal == cal_.end() ? DRY_RAW : cal->second.first, wet = cal == cal_.end() ? WET_RAW : cal->second.second;
            const double pct = (dry - inputs.probe[i].value) / (dry - wet) * 100;
            moisture_[probe.key] = inputs.probe[i].ok && pct >= -10 && pct <= 110 ? rounded(std::min(100.0, std::max(0.0, pct)), 10) : NAN;
        }
        for (const BedSpec& spec : config_.beds) {
            const double value = moisture_of(spec);
            below_[spec.key] = !std::isnan(value) && value < spec.start_pct ? below_[spec.key] + 1 : 0;
        }
    }
    starts();
    run(dt);
    save_in_ -= static_cast<int32_t>(dt);
    if (save_in_ <= 0) {
        save_in_ = SAVE;
        save_running();
    }
    publish_in_ -= static_cast<int32_t>(dt);
    if (publish_in_ <= 0 && !config_.probes.empty()) {
        publish_in_ = PUBLISH;
        cJSON* body = cJSON_CreateObject();
        cJSON* readings = cJSON_AddArrayToObject(body, "readings");
        for (const ProbeSpec& probe : config_.probes) {
            const auto found = moisture_.find(probe.key);
            const double value = found == moisture_.end() ? NAN : found->second;
            cJSON* item = cJSON_CreateObject();
            add_text(item, "metric", probe.key.c_str());
            add_number(item, "value", value);
            add_text(item, "quality", std::isnan(value) ? "fault" : "good");
            cJSON_AddItemToArray(readings, item);
        }
        send("telemetry", body, 0, false);
    }
}

// Why a run cannot start now, or null
const char* IrrigationNode::blocked(const BedSpec& spec, const char* trigger) {
    if (maintenance()) return "maintenance_active";
    if (config_.pump_source && tank_low_) return "tank_low";
    if (used_ms(spec.key) >= spec.daily_limit_min * MINUTE) return "daily_limit";
    if (strcmp(trigger, "manual") && rain_left_ms_ > 0) return "rain_hold";
    return nullptr;
}

void IrrigationNode::starts() {
    if (!time_valid()) return;
    const int64_t local = local_ms(), minute = local / MINUTE;
    if (boot_minute_ < 0) boot_minute_ = minute;  // a start time in this minute may have passed already
    const int now = static_cast<int>(minute % 1440);
    const int weekday = static_cast<int>((local / DAY_MS + 3) % 7) + 1;  // 1 January 1970 was a Thursday
    for (const BedSpec& spec : config_.beds) {
        if (std::any_of(runs_.begin(), runs_.end(), [&spec](const Run& r) { return r.bed == spec.key; })) continue;
        const bool probe_ok = !std::isnan(moisture_of(spec));
        if (spec.mode == TIMER || (spec.mode == MOISTURE_TIMER && !probe_ok)) {
            for (const StartTime& time : spec.times) {
                const std::string key = spec.key + " " + std::to_string(time.at);
                if (!(time.days >> weekday & 1) || now != time.at || timer_done_[key] == minute || boot_minute_ == minute) continue;
                timer_done_[key] = minute;
                start(spec, "timer", time.minutes * MINUTE);
            }
        } else if (probe_ok && below_[spec.key] >= 3) {
            const bool inside = spec.from <= spec.to ? spec.from <= now && now < spec.to : now >= spec.from || now < spec.to;
            const auto end = last_end_.find(spec.key);
            const bool rested = end == last_end_.end() || uptime_ms_ - end->second >= static_cast<int64_t>(spec.rest_min) * MINUTE;
            if (inside && rested && !blocked(spec, "moisture")) start(spec, "moisture", spec.run_limit_min * MINUTE);
        }
    }
}

const char* IrrigationNode::start(const BedSpec& spec, const char* trigger, int32_t ms) {
    const char* reason = blocked(spec, trigger);
    if (reason) {
        if (!strcmp(trigger, "timer") || !strcmp(trigger, "moisture"))
            record(spec.key, trigger, strcmp(reason, "rain_hold") ? "skipped" : "skipped_rain", 0, ms, NAN, NAN, reason);
        return reason;
    }
    const int32_t limit = spec.run_limit_min * MINUTE;
    runs_.push_back({spec.key, trigger, std::min(ms, limit), ms > limit, moisture_of(spec), asked_++});
    run(0);
    return nullptr;
}

void IrrigationNode::phase(Run& run, Phase next) {
    run.phase = next;
    const BedSpec* spec = bed(run.bed);
    run.phase_left_ms = next == OPENING || next == CLOSING ? VALVE_DELAY : next == SOAKING && spec ? spec->cycle_off_min * MINUTE : 0;
    if (next == WATERING) {
        run.cycle_left_ms = spec ? spec->cycle_on_min * MINUTE : 0;
        run.dry_ms = 0;
    }
}

void IrrigationNode::run(uint32_t dt) {
    const bool flow_fitted = config_.flow >= 0;
    std::vector<std::string> keys;
    for (const Run& r : runs_) keys.push_back(r.bed);
    for (const std::string& key : keys) {
        const auto found = std::find_if(runs_.begin(), runs_.end(), [&key](const Run& r) { return r.bed == key; });
        if (found == runs_.end()) continue;
        Run& r = *found;
        const size_t index = found - runs_.begin();
        const BedSpec* spec = bed(key);
        if (r.phase == QUEUED) continue;
        if (!r.result && spec) {
            if (r.phase == WATERING) {
                r.watered_ms += static_cast<int32_t>(dt);
                if (r.cycle_left_ms) r.cycle_left_ms = sub(r.cycle_left_ms, dt);
                const double value = moisture_of(*spec);
                r.dry_ms = flow_fitted && !last_.flow ? r.dry_ms + static_cast<int32_t>(dt) : 0;
                if (config_.pump_source && tank_low_) r.result = "tank_low";
                else if (r.dry_ms >= NO_FLOW) r.result = "no_flow";
                else if (!strcmp(r.trigger, "moisture") && !std::isnan(value) && value >= spec->stop_pct) r.result = "done";
                else if (used_ms(key) >= spec->daily_limit_min * MINUTE) r.result = "daily_limit";
                else if (r.watered_ms >= r.planned_ms) r.result = r.limited || !strcmp(r.trigger, "moisture") ? "run_limit" : "done";
                else if (spec->cycle_on_min && r.cycle_left_ms == 0) {
                    phase(r, config_.pump_source ? CLOSING : SOAKING);  // a pause of cycle and soak: the slot stays with this bed
                    continue;
                }
            } else {
                r.phase_left_ms -= static_cast<int32_t>(dt);
                if (r.phase_left_ms <= 0) {
                    if (r.phase == CLOSING) phase(r, SOAKING);
                    else phase(r, r.phase == SOAKING && config_.pump_source ? OPENING : WATERING);
                }
                continue;
            }
            if (!r.result) continue;
        }
        if (r.phase == WATERING && config_.pump_source) {
            phase(r, CLOSING);  // the pump stops first, the valve 2 s later
        } else if (r.phase == CLOSING && r.phase_left_ms > 0) {
            r.phase_left_ms -= static_cast<int32_t>(dt);
            if (r.phase_left_ms <= 0) end(index);
        } else {
            end(index);
        }
    }
    // free slots go to the oldest waiting beds
    int active = 0;
    std::vector<std::pair<uint32_t, std::string>> waiting;
    for (const Run& r : runs_) {
        if (r.phase == QUEUED) waiting.push_back({r.asked, r.bed});
        else active++;
    }
    std::sort(waiting.begin(), waiting.end());
    for (const auto& [asked, key] : waiting) {
        const auto found = std::find_if(runs_.begin(), runs_.end(), [&key](const Run& r) { return r.bed == key; });
        Run& r = *found;
        const size_t index = found - runs_.begin();
        if (r.result) {
            end(index);
            continue;
        }
        if (active >= slots()) break;
        const BedSpec* spec = bed(key);
        const char* reason = spec ? blocked(*spec, r.trigger) : "settings";
        if (reason) {
            r.result = strcmp(reason, "rain_hold") ? "skipped" : "skipped_rain";
            r.reason = reason;
            end(index);
            continue;
        }
        phase(r, config_.pump_source ? OPENING : WATERING);
        active++;
        save_running();
    }
}

void IrrigationNode::end(size_t index) {
    const Run r = runs_[index];
    runs_.erase(runs_.begin() + index);
    const BedSpec* spec = bed(r.bed);
    const double after = spec ? moisture_of(*spec) : NAN;
    today();
    if (r.watered_ms) {
        used_[r.bed] += r.watered_ms;
        save_used();
    }
    if (r.phase != QUEUED || r.watered_ms) last_end_[r.bed] = uptime_ms_;
    record(r.bed, r.trigger, r.result ? r.result : "stopped", r.watered_ms, r.planned_ms, r.before, after, r.reason);
    save_running();
}

void IrrigationNode::stop(const std::string& key, const char* result, const char* reason) {
    for (Run& r : runs_) {
        if (!key.empty() && r.bed != key) continue;
        r.result = result;
        r.reason = reason;
    }
    run(0);
}

// The node writes down the run in progress, so that a power cut can be reported after the restart
void IrrigationNode::save_running() {
    const auto found = std::find_if(runs_.begin(), runs_.end(), [](const Run& r) { return r.phase != QUEUED; });
    if (found == runs_.end()) {
        store_.erase("run");
        return;
    }
    cJSON* body = cJSON_CreateObject();
    add_text(body, "bed", found->bed.c_str());
    add_text(body, "trigger", found->trigger);
    add_number(body, "watered", std::round(found->watered_ms / 1000.0));
    add_number(body, "planned", found->planned_ms / 1000.0);
    store_.save("run", take(body));
}

void IrrigationNode::record(const std::string& bed, const char* trigger, const char* result, int32_t watered_ms, int32_t planned_ms, double before,
                            double after, const char* reason) {
    cJSON* data = cJSON_CreateObject();
    add_text(data, "channel", bed.c_str());
    add_text(data, "trigger", trigger);
    add_text(data, "result", result);
    add_number(data, "minutes", rounded(watered_ms / 60000.0, 10));
    add_number(data, "planned_min", rounded(planned_ms / 60000.0, 10));
    add_number(data, "moisture_before", before);
    add_number(data, "moisture_after", after);
    if (reason) add_text(data, "reason", reason);
    event("irrigation", data);
}

// ---- outputs ----
bool IrrigationNode::valve_open(const std::string& key) const {
    return std::any_of(runs_.begin(), runs_.end(), [&key](const Run& r) { return r.bed == key && r.phase != QUEUED && r.phase != SOAKING; });
}

bool IrrigationNode::any_valve_open() const {
    return std::any_of(config_.beds.begin(), config_.beds.end(), [this](const BedSpec& s) { return valve_open(s.key); });
}

bool IrrigationNode::pumping() const {
    return config_.pump_source && !tank_low_ && std::any_of(runs_.begin(), runs_.end(), [](const Run& r) { return r.phase == WATERING && !r.result; });
}

uint64_t IrrigationNode::on_pins() const {
    uint64_t pins = 0;
    bool any = false;
    for (const BedSpec& spec : config_.beds) {
        if (!valve_open(spec.key)) continue;
        pins |= 1ULL << spec.pin;
        any = true;
    }
    if (any && config_.main_valve >= 0) pins |= 1ULL << config_.main_valve;
    if (any && config_.pump >= 0 && pumping()) pins |= 1ULL << config_.pump;
    return pins;
}

// ---- messages ----
void IrrigationNode::maintenance_changed() {
    if (maintenance()) stop("", "stopped", "maintenance");
}

const char* IrrigationNode::execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) {
    if (maintenance() && action != "off") return "maintenance_active";
    if (channel == "irrigation" && action == "stop_all") {
        stop("", "stopped", nullptr);
        return nullptr;
    }
    if (starts_with(channel.c_str(), "moisture_") && action == "calibrate") {
        for (const ProbeSpec& probe : config_.probes)
            if (probe.key == channel) return calibrate(channel, text_of(params, "point"), data);
    }
    const BedSpec* spec = bed(channel);
    if (!spec) return "rejected";
    if (action == "stop" || action == "off") {
        stop(channel, "stopped", nullptr);
        return nullptr;
    }
    if (action != "run" && action != "on") return "rejected";
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(params, "duration_sec");
    if (!cJSON_IsNumber(item) || !(item->valuedouble >= 60 && item->valuedouble <= 3600)) return "duration_out_of_range";
    if (std::any_of(runs_.begin(), runs_.end(), [&channel](const Run& r) { return r.bed == channel; })) return "already_running";
    if (updating()) return "updating";
    const char* trigger = !strcmp(text_of(params, "trigger"), "schedule") ? "schedule" : "manual";
    const int32_t ms = static_cast<int32_t>(std::lround(item->valuedouble * SECOND));
    if (!strcmp(trigger, "schedule") && used_ms(channel) + std::min(ms, spec->run_limit_min * MINUTE) > spec->daily_limit_min * MINUTE)
        return "daily_limit";  // FR-IRR-41
    const char* reason = start(*spec, trigger, ms);
    if (reason) return reason;
    const Run& run = *std::find_if(runs_.begin(), runs_.end(), [&channel](const Run& r) { return r.bed == channel; });
    cJSON_AddBoolToObject(data, "queued", run.phase == QUEUED);
    add_number(data, "planned_sec", std::round(run.planned_ms / 1000.0));
    return nullptr;
}

// Two steps: in air, then in water (FR-IRR-37)
const char* IrrigationNode::calibrate(const std::string& probe, const char* point, cJSON* data) {
    size_t index = 0;
    while (config_.probes[index].key != probe) index++;
    const Sample& sample = last_.probe[index];
    if (!sample.ok) return "sensor_fault";
    const int raw = static_cast<int>(std::lround(sample.value));
    cJSON* details = cJSON_CreateObject();
    add_text(details, "channel", probe.c_str());
    if (!strcmp(point, "dry")) {
        dry_raw_[probe] = raw;
        add_text(details, "result", "dry");
        add_number(details, "raw", raw);
        event("calibration", details);
        add_number(data, "raw", raw);
        cJSON_AddBoolToObject(data, "complete", false);
        return nullptr;
    }
    const auto dry = dry_raw_.find(probe);
    if (strcmp(point, "wet") || dry == dry_raw_.end()) {
        cJSON_Delete(details);
        return strcmp(point, "wet") ? "rejected" : "calibration_order";
    }
    const int dry_value = dry->second;
    dry_raw_.erase(dry);
    if (std::abs(dry_value - raw) < MIN_GAP) {
        cJSON_Delete(details);
        return "calibration_points_too_close";
    }
    cal_[probe] = {dry_value, raw};
    cJSON* stored = cJSON_CreateObject();
    for (const auto& [key, values] : cal_) {
        cJSON* item = cJSON_AddObjectToObject(stored, key.c_str());
        add_number(item, "dry", values.first);
        add_number(item, "wet", values.second);
    }
    store_.save("cal", take(stored));
    sample_in_ = 0;  // the new values are used at once
    add_text(details, "result", "complete");
    add_number(details, "dry", dry_value);
    add_number(details, "wet", raw);
    event("calibration", details);
    add_number(data, "raw", raw);
    cJSON_AddBoolToObject(data, "complete", true);
    cJSON* values = cJSON_AddObjectToObject(data, "calibration");
    add_number(values, "dry", dry_value);
    add_number(values, "wet", raw);
    return nullptr;
}

std::string IrrigationNode::broken_sensors() const {
    std::string names;
    for (const auto& [key, value] : moisture_)
        if (std::isnan(value)) names += " " + key + " ";
    return names;
}

void IrrigationNode::add_state(cJSON* body) const {
    cJSON_AddBoolToObject(body, "time_valid", time_valid());
    const bool any = any_valve_open();
    cJSON* outputs = cJSON_AddObjectToObject(body, "outputs");
    const std::pair<const char*, bool> fixed[] = {{"pump", config_.pump >= 0}, {"main_valve", config_.main_valve >= 0}};
    for (const auto& [key, fitted] : fixed) {
        if (!fitted) continue;
        cJSON* item = cJSON_AddObjectToObject(outputs, key);
        cJSON_AddBoolToObject(item, "on", any && (strcmp(key, "pump") || pumping()));
        add_text(item, "source", "auto");
        add_number(item, "remaining_sec", NAN);
    }
    cJSON* state = cJSON_AddObjectToObject(body, "irrigation");
    add_text(state, "source", config_.pump_source ? "pump" : "mains");
    add_text(state, "tank", config_.float_pin < 0 ? nullptr : tank_low_ ? "low" : "ok");
    if (config_.flow >= 0) cJSON_AddBoolToObject(state, "flow", last_.flow);
    else cJSON_AddNullToObject(state, "flow");
    if (config_.flow >= 0) cJSON_AddBoolToObject(state, "leak", leak_);
    else cJSON_AddNullToObject(state, "leak");
    if (config_.rain >= 0) cJSON_AddBoolToObject(state, "rain", rain_left_ms_ > 0);
    else cJSON_AddNullToObject(state, "rain");
    add_number(state, "rain_hold_sec", seconds(rain_left_ms_));
    cJSON* beds = cJSON_AddObjectToObject(state, "beds");
    static const char* const PHASES[] = {"queued", "opening", "watering", "closing", "soaking"};
    for (const BedSpec& spec : config_.beds) {
        const auto run = std::find_if(runs_.begin(), runs_.end(), [&spec](const Run& r) { return r.bed == spec.key; });
        const bool running = run != runs_.end();
        const double left = running ? seconds(std::max<int32_t>(0, run->planned_ms - run->watered_ms)) : NAN;
        cJSON* output = cJSON_AddObjectToObject(outputs, spec.key.c_str());
        cJSON_AddBoolToObject(output, "on", valve_open(spec.key));
        add_text(output, "source", running ? run->trigger : "idle");
        add_number(output, "remaining_sec", left);
        cJSON* item = cJSON_AddObjectToObject(beds, spec.key.c_str());
        add_text(item, "state", running ? PHASES[run->phase] : "idle");
        add_text(item, "trigger", running ? run->trigger : nullptr);
        add_number(item, "remaining_sec", left);
        int32_t used = used_.count(spec.key) ? used_.at(spec.key) : 0;
        if (running) used += run->watered_ms;
        add_number(item, "used_sec", std::round(used / 1000.0));
        add_number(item, "moisture", moisture_of(spec));
    }
}

std::string IrrigationNode::state_key() const {
    std::string key = tank_low_ ? "L" : "-";
    key += rain_left_ms_ > 0 ? "R" : "-";
    key += pumping() ? "P" : "-";
    key += leak_ ? "W" : "-";
    key += config_.flow >= 0 && last_.flow ? "F " : "- ";  // the screen shows flow at once (FR-IRR-43)
    for (const BedSpec& spec : config_.beds) {
        const auto run = std::find_if(runs_.begin(), runs_.end(), [&spec](const Run& r) { return r.bed == spec.key; });
        key += spec.key + (run == runs_.end() ? " i" : " " + std::to_string(run->phase)) + (std::isnan(moisture_of(spec)) ? "f " : "- ");
    }
    return key;
}

}  // namespace irrigation
