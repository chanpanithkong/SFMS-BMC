#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "hydro_core.h"
#include "node_json.h"

namespace hydro {

namespace {

constexpr uint32_t DAY = 24 * 60 * MINUTE;
constexpr uint32_t WATER_STEADY = MINUTE, FLOW_FAULT = 30 * SECOND, SAMPLE = 30 * SECOND;
constexpr uint32_t FLOAT_DEBOUNCE = 200, FIRST_START = SECOND, ADC_INTERVAL = 100, WINDOW_SAVE = 10 * MINUTE;
constexpr double MIN_EFFECT[LOOP_COUNT] = {0.1, 0.05};
constexpr double PLAUSIBLE[METRIC_COUNT][2] = {{3, 10}, {0, 5}, {0, 50}, {0, 100}};
constexpr int NO_EFFECT_LIMIT = 5;

// Electrical limits of a connected probe board. A cut cable pulls the input to 0 V.
constexpr double PH_MIN_MV = 100, PROBE_MAX_MV = 3000, MIN_POINT_MV = 100;
constexpr double EC_STANDARD = 1.413, EC_PER_DEGREE = 0.02, EC_MIN = 0.05;

const char* const METRICS[METRIC_COUNT] = {"ph", "ec", "solution_temp", "level"};
const Part METRIC_PART[METRIC_COUNT] = {P_PH, P_EC, P_TEMP, P_LEVEL};
const char* const DOSES[DOSE_COUNT] = {"ph_up", "ph_down", "nutrient_a", "nutrient_b"};
const char* const LOOPS[LOOP_COUNT] = {"ph", "ec"};
const char* const POINTS[LOOP_COUNT][2] = {{"ph7", "ph4"}, {"dry", "standard"}};
const char* const NO_EFFECT_REASON[LOOP_COUNT] = {"ph_dosing_no_effect", "ec_dosing_no_effect"};

Loop loop_of(Dose channel) { return channel <= PH_DOWN ? PH : EC; }
Part part_of(Dose channel) { return static_cast<Part>(P_PH_UP + static_cast<int>(channel)); }
}  // namespace

// ---- median ----
void Median::add(const Sample& sample) {
    if (!sample.ok) {
        count_ = next_ = 0;
        return;
    }
    values_[next_] = sample.value;
    next_ = (next_ + 1) % 9;
    if (count_ < 9) count_++;
}

double Median::value() const {
    if (!ready()) return NAN;
    double sorted[9];
    for (int i = 0; i < count_; i++) {
        int place = i;
        for (; place > 0 && sorted[place - 1] > values_[i]; place--) sorted[place] = sorted[place - 1];
        sorted[place] = values_[i];
    }
    return count_ % 2 ? sorted[count_ / 2] : (sorted[count_ / 2 - 1] + sorted[count_ / 2]) / 2;
}

bool DistanceReader::feed(uint8_t byte) {
    if (length_ == 0 && byte != 0xFF) return false;
    frame_[length_++] = byte;
    if (length_ < 4) return false;
    length_ = 0;
    if (static_cast<uint8_t>(frame_[0] + frame_[1] + frame_[2]) != frame_[3]) return false;
    millimetres_ = frame_[1] << 8 | frame_[2];
    return true;
}

// ---- start and storage ----
HydroNode::HydroNode(const Start& start) : BaseNode(start) {
    std::fill(reading_, reading_ + METRIC_COUNT, NAN);
    std::fill(pending_, pending_ + LOOP_COUNT, NAN);
    load();
    lockout_ms_ = config_.settings.lockout_min * MINUTE;  // a full lockout at every boot (FR-HYDRO-18)
}

void HydroNode::load() {
    std::string text;
    // Defaults are used, but never written, when a stored value cannot be read (NFR-REL-11)
    if (store_.load("config", text) == Load::ok) {
        cJSON* body = cJSON_Parse(text.c_str());
        parse_config(body, config_);
        cJSON_Delete(body);
    }
    int used[DOSE_COUNT], no_effect[LOOP_COUNT];
    unsigned window;
    Load result = store_.load("dosing", text);
    if (result == Load::ok && sscanf(text.c_str(), "%d %d %d %d %u %d %d", &used[0], &used[1], &used[2], &used[3], &window, &no_effect[0], &no_effect[1]) == 7) {
        std::copy(used, used + DOSE_COUNT, used_ms_);
        std::copy(no_effect, no_effect + LOOP_COUNT, no_effect_);
        window_ms_ = window_saved_ms_ = window;
    } else if (result != Load::missing) {
        // The total of the day is unknown: no dosing until 24 h have passed
        std::fill(used_ms_, used_ms_ + DOSE_COUNT, 300 * SECOND);
    }
    if (store_.load("topup", text) == Load::ok) topup_fault_ = text == "fault";
    if (store_.load("cal_ph", text) == Load::ok) ph_calibrated_ = sscanf(text.c_str(), "%lf %lf", &ph7_mv_, &ph4_mv_) == 2;
    if (store_.load("cal_ec", text) == Load::ok) ec_calibrated_ = sscanf(text.c_str(), "%lf %lf %lf", &dry_mv_, &standard_mv_, &standard_temp_) == 3;
}

// `extra_ms` is added to the running channel, so that a power cut during a pulse counts the whole pulse.
bool HydroNode::save_dosing(int32_t extra_ms) {
    int used[DOSE_COUNT];
    for (int c = 0; c < DOSE_COUNT; c++) used[c] = used_ms_[c] + (c == pulse_.channel ? extra_ms : 0);
    char text[96];
    snprintf(text, sizeof text, "%d %d %d %d %u %d %d", used[0], used[1], used[2], used[3], static_cast<unsigned>(window_ms_), no_effect_[PH], no_effect_[EC]);
    storage_ok_ = store_.save("dosing", text);
    if (storage_ok_) window_saved_ms_ = window_ms_;
    return storage_ok_;
}

// ---- main loop ----
void HydroNode::tick(uint32_t dt, const Inputs& in) {
    advance(dt);
    window_ms_ += dt;
    if (window_ms_ >= DAY) {
        window_ms_ -= DAY;
        std::fill(used_ms_, used_ms_ + DOSE_COUNT, 0);
        std::fill(refused_, refused_ + DOSE_COUNT, false);
        save_dosing(pulse_.left_ms);
    }
    // A restart may lose up to 10 minutes of the window, which only makes the limit stricter
    const bool used = std::any_of(used_ms_, used_ms_ + DOSE_COUNT, [](int32_t ms) { return ms > 0; });
    if (used && window_ms_ - window_saved_ms_ >= WINDOW_SAVE) save_dosing(pulse_.left_ms);
    if (!storage_ok_ && (storage_retry_ms_ += dt) >= MINUTE) {
        storage_retry_ms_ = 0;
        save_dosing(pulse_.left_ms);
    }
    circulation(dt, in);
    flow(dt, in);
    supply(in);
    sample(dt, in);
    topup(dt, in);
    dosing(dt);
    report(dt);
}

Outputs HydroNode::outputs() const { return {pump_, pulse_.channel, static_cast<uint32_t>(pulse_.left_ms), topup_on_}; }

// ---- top-up valve (FR-HYDRO-11) ----
// The fill stops at the high-level switch, at 98 % on the level sensor, or after 600 s. A fill that reaches
// 600 s keeps the valve closed until an admin enables top-up again, and raises a critical alert.
void HydroNode::topup(uint32_t dt, const Inputs& in) {
    const Settings& s = config_.settings;
    topup_wait_ms_ = topup_wait_ms_ > dt ? topup_wait_ms_ - dt : 0;
    const bool fitted = config_.channels.has(P_TOPUP) && config_.channels.has(P_HIGH);
    const double level = reading_[M_LEVEL];
    if (topup_on_) {
        topup_ms_ += dt;
        if (!in.room || (!std::isnan(level) && level >= TOPUP_FULL_PCT)) end_topup("full");
        else if (topup_ms_ >= TOPUP_MAX_MS) end_topup("timeout");
        else if (!s.topup || !fitted || maintenance()) end_topup("stopped");
        return;
    }
    if (!s.topup || !fitted || topup_fault_ || maintenance() || topup_wait_ms_ > 0 || !in.room || std::isnan(level) || level >= s.topup_start_pct) return;
    topup_on_ = true;
    topup_ms_ = 0;
    topup_wait_ms_ = TOPUP_GAP_MS;
    cJSON* data = cJSON_CreateObject();
    add_text(data, "result", "started");
    add_number(data, "level", rounded(level, 10));
    event("topup", data);
}

void HydroNode::end_topup(const char* result) {
    topup_on_ = false;
    if (!strcmp(result, "timeout")) {
        topup_fault_ = true;
        store_.save("topup", "fault");  // when it cannot be stored, the hour between fills still limits the water
    }
    cJSON* data = cJSON_CreateObject();
    add_text(data, "result", result);
    add_number(data, "duration_sec", seconds(topup_ms_));
    add_number(data, "level", std::isnan(reading_[M_LEVEL]) ? NAN : rounded(reading_[M_LEVEL], 10));
    event("topup", data);
}

const char* HydroNode::topup_state() const {
    if (!config_.settings.topup || !config_.channels.has(P_TOPUP) || !config_.channels.has(P_HIGH)) return "off";
    if (topup_fault_) return "fault";
    if (topup_on_) return "filling";
    return topup_wait_ms_ > 0 ? "waiting" : "ready";
}

// ---- circulation ----
bool HydroNode::programme_on(uint32_t dt) {
    const Settings& s = config_.settings;
    if (!s.interval) {
        phase_on_ = true;
        phase_ms_ = 0;
        return true;
    }
    bool night = false;
    if (time_valid() && s.night_on_min) {  // without valid time the day values apply (FR-HYDRO-01)
        const int local = static_cast<int>(local_ms() / MINUTE % 1440);
        night = s.day_start < s.night_start ? local < s.day_start || local >= s.night_start : local >= s.night_start && local < s.day_start;
    }
    const int on = night ? s.night_on_min : s.day_on_min, off = night ? s.night_off_min : s.day_off_min;
    phase_ms_ += dt;
    if (phase_ms_ >= static_cast<uint32_t>((phase_on_ ? on : off) * MINUTE)) {
        phase_on_ = !phase_on_;
        phase_ms_ = 0;
    }
    return phase_on_;
}

void HydroNode::circulation(uint32_t dt, const Inputs& in) {
    const bool planned = programme_on(dt);
    if (override_ != NONE && (override_ms_ = sub(override_ms_, dt)) == 0) override_ = NONE;

    // Small waves must not stop the pump, so a low level counts after 0.2 s (limit of FR-HYDRO-03: 1 s)
    low_ms_ = in.water ? 0 : low_ms_ + dt;
    tank_low_ = low_ms_ >= FLOAT_DEBOUNCE;
    if (!in.water) {
        steady_ms_ = 0;
        if (tank_low_) water_blocked_ = started_ = true;
    } else if (water_blocked_ && (steady_ms_ += dt) >= WATER_STEADY) {
        water_blocked_ = false;  // 60 s of water without a break (FR-HYDRO-05)
    }
    // After a start the float must report water for 1 s before the pump runs for the first time
    if (!started_) {
        start_ms_ = in.water ? start_ms_ + dt : 0;
        started_ = start_ms_ >= FIRST_START;
    }
    apply_circulation(planned);
}

void HydroNode::apply_circulation(bool planned) {
    bool on = false;
    const char* reason;
    if (water_blocked_) {
        reason = "tank_low";
    } else if (!started_) {
        reason = "starting";
    } else if (maintenance()) {
        reason = "maintenance";
    } else if (override_ == PAUSE) {
        reason = "paused";
    } else if (override_ == RUN) {
        on = true;
        reason = "manual_run";
    } else {
        on = planned;
        reason = planned ? "running" : "off_interval";
    }
    if (on == pump_ && !strcmp(reason, reason_)) return;
    if (strcmp(reason, "off_interval") && strcmp(reason_, "off_interval")) {
        cJSON* data = cJSON_CreateObject();
        add_text(data, "result", on ? "started" : "stopped");
        add_text(data, "reason", reason);
        event("circulation", data);
    }
    pump_ = on;
    reason_ = reason;
}

void HydroNode::flow(uint32_t dt, const Inputs& in) {
    flow_ = pump_ && in.flow;
    if (pump_ && !flow_) {
        no_flow_ms_ += dt;
        if (no_flow_ms_ >= FLOW_FAULT && !flow_fault_) {
            flow_fault_ = true;  // the pump output stays ON (FR-HYDRO-07)
            cJSON* data = cJSON_CreateObject();
            add_text(data, "reason", "flow");
            event("fault", data);
        }
    } else {
        no_flow_ms_ = 0;
        if (flow_) flow_fault_ = false;
    }
}

// ---- measurement ----
void HydroNode::supply(const Inputs& in) {
    mains_ = in.mains || !config_.channels.has(P_MAINS);
    battery_.add(in.battery_v);
    if (!config_.channels.has(P_BATTERY)) {
        battery_lost_ = battery_low_ = false;
        return;
    }
    const double volts = battery_.value();
    if (!in.battery_v.ok) {
        battery_lost_ = true;
    } else if (battery_.ready()) {
        // The input is wired to the battery pole, so an unplugged battery reads almost 0 V
        battery_lost_ = volts < config_.settings.battery_low_v / 2;
        battery_low_ = volts < config_.settings.battery_low_v + (battery_low_ ? 0.2 : 0);
    }
}

double HydroNode::measure(Metric metric) const {
    const double raw = raw_[metric].value();
    if (std::isnan(raw)) return NAN;
    double value = raw;
    if (metric == M_PH) {
        if (!ph_calibrated_ || raw < PH_MIN_MV || raw > PROBE_MAX_MV) return NAN;
        value = 7 - 3 * (raw - ph7_mv_) / (ph4_mv_ - ph7_mv_);
    } else if (metric == M_EC) {
        const double temp = measure(M_TEMP);  // without a temperature the value cannot be compensated to 25 °C
        if (!ec_calibrated_ || raw > PROBE_MAX_MV || std::isnan(temp)) return NAN;
        const double at_calibration = 1 + EC_PER_DEGREE * (standard_temp_ - 25), now = 1 + EC_PER_DEGREE * (temp - 25);
        value = EC_STANDARD * (raw - dry_mv_) / (standard_mv_ - dry_mv_) * at_calibration / now;
        // A probe in air or a cut cable reads 0, which would look like "add nutrients"
        if (value < EC_MIN) return NAN;
    } else if (metric == M_LEVEL) {
        const Settings& s = config_.settings;
        value = 100 * (s.sensor_gap_cm + s.tank_depth_cm - raw) / s.tank_depth_cm;
        if (value > -5 && value < 105) value = std::min(100.0, std::max(0.0, value));  // small errors of the tank size
    }
    if (value < PLAUSIBLE[metric][0] || value > PLAUSIBLE[metric][1]) return NAN;
    return rounded(value, 100);
}

void HydroNode::sample(uint32_t dt, const Inputs& in) {
    adc_in_ms_ -= static_cast<int32_t>(dt);
    if (adc_in_ms_ <= 0) {
        adc_in_ms_ = ADC_INTERVAL;
        raw_[M_PH].add(in.ph_mv);
        raw_[M_EC].add(in.ec_mv);
        raw_[M_TEMP].add(in.temp_c);
        raw_[M_LEVEL].add(in.distance_cm);
        // A probe that fails between two readings must stop a running pulse within 1 s (FR-HYDRO-19)
        for (Metric metric : {M_PH, M_EC})
            if (!std::isnan(reading_[metric]) && std::isnan(measure(metric))) {
                reading_[metric] = NAN;
                sample_in_ms_ = 0;
            }
    }
    sample_in_ms_ -= static_cast<int32_t>(dt);
    if (sample_in_ms_ > 0) return;
    sample_in_ms_ = SAMPLE;
    for (int m = 0; m < METRIC_COUNT; m++) reading_[m] = measure(static_cast<Metric>(m));
    publish_readings();

    const Settings& s = config_.settings;
    const double ph = reading_[M_PH], ec = reading_[M_EC];
    // Comparisons with NAN are false, so a fault counts as "not out of range". High EC is never dosed (FR-HYDRO-17).
    out_count_[PH] = ph < s.ph_min || ph > s.ph_max ? out_count_[PH] + 1 : 0;
    out_count_[EC] = ec < s.ec_min ? out_count_[EC] + 1 : 0;
}

void HydroNode::publish_readings() {
    cJSON* body = cJSON_CreateObject();
    cJSON* list = cJSON_AddArrayToObject(body, "readings");
    for (int m = 0; m < METRIC_COUNT; m++) {
        if (!config_.channels.has(METRIC_PART[m])) continue;  // disabled by the admin
        cJSON* item = cJSON_CreateObject();
        add_text(item, "metric", METRICS[m]);
        add_number(item, "value", reading_[m]);
        add_text(item, "quality", std::isnan(reading_[m]) ? "fault" : "good");
        cJSON_AddItemToArray(list, item);
    }
    send("telemetry", body, 0, false);
}

std::string HydroNode::broken_sensors() const {
    std::string names;
    for (int m = 0; m < METRIC_COUNT; m++)
        if (config_.channels.has(METRIC_PART[m]) && std::isnan(reading_[m])) names += std::string(" ") + METRICS[m] + " ";
    return names;
}

// ---- dosing ----
const char* HydroNode::block_reason(int loop) const {
    if (maintenance()) return "maintenance_active";
    if (updating()) return "updating";
    if (tank_low_ || water_blocked_) return "tank_low";
    if (!pump_ || !flow_) return "dosing_blocked";
    if (!storage_ok_) return "storage";  // the daily total could not be kept (FR-HYDRO-18)
    if (std::isnan(reading_[loop])) return "sensor_fault";
    return nullptr;
}

bool HydroNode::over_limit(Dose channel, int32_t ms) const { return used_ms_[channel] + ms > config_.settings.daily_limit_sec * SECOND; }

bool HydroNode::limited(Dose channel) const { return used_ms_[channel] >= config_.settings.daily_limit_sec * SECOND || refused_[channel]; }

bool HydroNode::start_pulse(Dose channel, int32_t ms, bool manual, Dose then) {
    pulse_ = {channel, then, manual, ms, ms, reading_[M_PH], reading_[M_EC]};
    if (save_dosing(ms)) return true;
    pulse_ = {};
    return false;
}

void HydroNode::end_pulse(bool done) {
    const Pulse p = pulse_;
    pulse_ = {};
    if (done && p.then != NO_DOSE) {
        wait_ = p;
        wait_ms_ = config_.settings.ab_wait_sec * SECOND;
    } else {
        lockout_ms_ = config_.settings.lockout_min * MINUTE;
    }
    std::fill(out_count_, out_count_ + LOOP_COUNT, 0);
    save_dosing();
    cJSON* data = cJSON_CreateObject();
    add_text(data, "channel", DOSES[p.channel]);
    add_number(data, "duration_ms", p.total_ms - p.left_ms);
    add_text(data, "trigger", p.manual ? "manual" : "auto");
    add_text(data, "result", done ? "done" : "interrupted");
    add_number(data, "ph", p.ph);
    add_number(data, "ec", p.ec);
    add_number(data, "lockout_sec", seconds(lockout_ms_));
    event("dose", data);
}

void HydroNode::dosing(uint32_t dt) {
    if (pulse_.channel != NO_DOSE) {
        if (block_reason(loop_of(pulse_.channel))) return end_pulse(false);
        const int32_t step = std::min(pulse_.left_ms, static_cast<int32_t>(dt));
        pulse_.left_ms -= step;
        used_ms_[pulse_.channel] += step;
        if (pulse_.left_ms <= 0) end_pulse(true);
        return;
    }
    if (wait_.channel != NO_DOSE) {
        if (block_reason(EC)) {
            wait_ = {};
            lockout_ms_ = config_.settings.lockout_min * MINUTE;
            cJSON* data = cJSON_CreateObject();
            add_text(data, "channel", DOSES[NUTRIENT_B]);
            add_text(data, "reason", "dosing_blocked");
            event("dosing_blocked", data);
            return;
        }
        if ((wait_ms_ = sub(wait_ms_, dt)) > 0) return;
        const Pulse next = wait_;
        wait_ = {};
        if (!start_pulse(next.then, next.total_ms, next.manual, NO_DOSE)) lockout_ms_ = config_.settings.lockout_min * MINUTE;
        return;
    }
    if (lockout_ms_ > 0) {
        lockout_ms_ = sub(lockout_ms_, dt);
        return;
    }
    judge_effect();
    automatic();
}

// Five doses in a row without a clear change stop this kind of dosing (FR-HYDRO-20)
void HydroNode::judge_effect() {
    for (int loop = 0; loop < LOOP_COUNT; loop++) {
        if (!watching_[loop] || std::isnan(reading_[loop])) continue;
        watching_[loop] = false;
        const double moved = (reading_[loop] - before_[loop]) * direction_[loop];
        no_effect_[loop] = moved >= MIN_EFFECT[loop] - 1e-9 ? 0 : no_effect_[loop] + 1;
        save_dosing();
        if (no_effect_[loop] < NO_EFFECT_LIMIT) continue;
        cJSON* data = cJSON_CreateObject();
        add_text(data, "reason", NO_EFFECT_REASON[loop]);
        event("fault", data);
    }
}

void HydroNode::automatic() {
    const Settings& s = config_.settings;
    const int32_t ms = s.pulse_sec * SECOND;
    for (int loop = 0; loop < LOOP_COUNT; loop++) {  // pH first, then nutrients
        if (!s.automatic[loop] || no_effect_[loop] >= NO_EFFECT_LIMIT || out_count_[loop] < 3 || block_reason(loop)) continue;
        const Dose first = loop == EC ? NUTRIENT_A : reading_[M_PH] > s.ph_max ? PH_DOWN : PH_UP;
        const Dose second = loop == EC ? NUTRIENT_B : NO_DOSE;
        bool allowed = true;
        for (Dose channel : {first, second}) {
            if (channel == NO_DOSE) continue;
            if (!config_.channels.has(part_of(channel))) allowed = false;
            if (!over_limit(channel, ms)) continue;
            allowed = false;
            if (refused_[channel]) continue;
            refused_[channel] = true;
            cJSON* data = cJSON_CreateObject();
            add_text(data, "channel", DOSES[channel]);
            add_text(data, "reason", "daily_limit");
            event("dosing_blocked", data);
        }
        if (!allowed) continue;
        const double value = reading_[loop];
        if (!start_pulse(first, ms, false, second)) return;
        watching_[loop] = true;
        before_[loop] = value;
        direction_[loop] = first == PH_DOWN ? -1 : 1;
        return;
    }
}

// ---- reports ----
void HydroNode::loop_state(Loop loop, const char*& state, const char*& reason) const {
    reason = nullptr;
    if (no_effect_[loop] >= NO_EFFECT_LIMIT) {
        state = "no_effect";
    } else if (!config_.settings.automatic[loop]) {
        state = "off";
    } else if ((reason = block_reason(loop))) {
        state = "blocked";
    } else {
        state = lockout_ms_ > 0 ? "lockout" : "ready";
    }
}

int32_t HydroNode::remaining_ms() const {
    if (override_ != NONE) return override_ms_;
    if (maintenance()) return maintenance_ms();
    return water_blocked_ && !tank_low_ ? static_cast<int32_t>(WATER_STEADY - steady_ms_) : 0;
}

std::string HydroNode::state_key() const {
    const char *state[LOOP_COUNT], *reason[LOOP_COUNT];
    for (Loop loop : {PH, EC}) loop_state(loop, state[loop], reason[loop]);
    int limits = 0;
    for (Dose channel : {PH_UP, PH_DOWN, NUTRIENT_A, NUTRIENT_B}) limits |= limited(channel) << channel;
    char key[200];
    snprintf(key, sizeof key, "%d %s %d%d%d%d%d%d %s %s %s %s %d %d %d %s", pump_, reason_, flow_, flow_fault_, tank_low_, mains_,
             battery_low_, battery_lost_, state[PH], reason[PH] ? reason[PH] : "", state[EC], reason[EC] ? reason[EC] : "", pulse_.channel, lockout_ms_ > 0, limits,
             topup_state());
    return key;
}

void HydroNode::add_state(cJSON* body) const {
    cJSON* circulation = cJSON_AddObjectToObject(body, "circulation");
    cJSON_AddBoolToObject(circulation, "on", pump_);
    add_text(circulation, "state", reason_);
    add_number(circulation, "remaining_sec", remaining_ms() ? seconds(remaining_ms()) : NAN);
    cJSON_AddBoolToObject(body, "flow", flow_);
    cJSON_AddBoolToObject(body, "flow_fault", flow_fault_);
    add_text(body, "tank", tank_low_ ? "low" : "ok");
    cJSON* power = cJSON_AddObjectToObject(body, "supply");
    cJSON_AddBoolToObject(power, "mains", mains_);
    add_text(power, "battery", battery_lost_ ? "disconnected" : battery_low_ ? "low" : "ok");
    add_number(power, "battery_v", battery_lost_ ? NAN : rounded(battery_.value(), 10));
    cJSON* dosing = cJSON_AddObjectToObject(body, "dosing");
    for (Loop loop : {PH, EC}) {
        const char *state, *reason;
        loop_state(loop, state, reason);
        cJSON* item = cJSON_AddObjectToObject(dosing, LOOPS[loop]);
        cJSON_AddBoolToObject(item, "auto", config_.settings.automatic[loop]);
        add_text(item, "state", state);
        add_text(item, "reason", reason);
    }
    add_text(dosing, "active", pulse_.channel == NO_DOSE ? nullptr : DOSES[pulse_.channel]);
    cJSON_AddNumberToObject(dosing, "lockout_sec", seconds(lockout_ms_));
    cJSON* used = cJSON_AddObjectToObject(dosing, "used_ms");
    cJSON* limits = cJSON_AddArrayToObject(dosing, "limited");
    for (Dose channel : {PH_UP, PH_DOWN, NUTRIENT_A, NUTRIENT_B}) {
        cJSON_AddNumberToObject(used, DOSES[channel], used_ms_[channel]);
        if (limited(channel)) cJSON_AddItemToArray(limits, cJSON_CreateString(DOSES[channel]));
    }
    cJSON* fill = cJSON_AddObjectToObject(body, "topup");
    add_text(fill, "state", topup_state());
    add_number(fill, "fill_sec", topup_on_ ? seconds(topup_ms_) : NAN);
    add_number(fill, "wait_sec", !topup_on_ && topup_wait_ms_ ? seconds(topup_wait_ms_) : NAN);
}

// ---- messages from the server ----
bool HydroNode::configure(const cJSON* body) {
    Config next = config_;
    if (!parse_config(body, next) || next.version == config_.version || !store_.save("config", config_json(next))) return false;
    const Config old = config_;
    config_ = next;
    if (!(old.channels == next.channels)) {  // the outputs are about to move to other pins
        if (pulse_.channel != NO_DOSE) end_pulse(false);
        for (Median& median : raw_) median = Median();
        battery_ = Median();
        std::fill(reading_, reading_ + METRIC_COUNT, NAN);
        sample_in_ms_ = 5 * SECOND;
    }
    bool cleared = false;
    for (int loop = 0; loop < LOOP_COUNT; loop++) {
        // An admin enabled dosing again. Without an old configuration there is nothing to compare with.
        if (!old.version || next.settings.reset[loop] == old.settings.reset[loop]) continue;
        no_effect_[loop] = 0;
        watching_[loop] = false;
        cleared = true;
    }
    if (cleared) save_dosing(pulse_.left_ms);
    if (old.version && next.settings.topup_reset != old.settings.topup_reset && topup_fault_) {
        topup_fault_ = false;  // an admin checked the valve and enabled top-up again
        store_.save("topup", "ok");
    }
    if (next.settings.daily_limit_sec != old.settings.daily_limit_sec) std::fill(refused_, refused_ + DOSE_COUNT, false);
    return true;
}

const char* HydroNode::execute(const std::string& channel, const std::string& action, const cJSON* params, cJSON* data) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(params, "duration_sec");
    const double duration = cJSON_IsNumber(item) ? item->valuedouble : -1;  // -1 is outside every range
    const auto within = [duration](double low, double high) { return duration >= low && duration <= high; };
    const int32_t ms = within(0, 7200) ? static_cast<int32_t>(std::lround(duration * SECOND)) : 0;

    if (channel == "circulation") {
        if (action == "resume") {
            override_ = NONE;
            return nullptr;
        }
        const bool run = action == "run";
        if (!run && action != "pause") return "rejected";
        if (!within(60, run ? 3600 : 1800)) return "duration_out_of_range";
        if (maintenance()) return "maintenance_active";
        if (run && (tank_low_ || water_blocked_)) return "tank_low";
        override_ = run ? RUN : PAUSE;
        override_ms_ = ms;
        return nullptr;
    }
    for (Loop loop : {PH, EC})
        if (channel == LOOPS[loop] && action == "calibrate") return calibrate(loop, text_of(params, "point"), data);
    for (Dose dose : {PH_UP, PH_DOWN, NUTRIENT_A, NUTRIENT_B}) {
        if (channel != DOSES[dose] || action != "dose") continue;
        if (!within(1, MAX_PULSE_SEC)) return "duration_out_of_range";
        if (!config_.channels.has(part_of(dose))) return "rejected";
        if (const char* reason = block_reason(loop_of(dose))) return reason;
        if (lockout_ms_ > 0 || pulse_.channel != NO_DOSE || wait_.channel != NO_DOSE) return "dosing_lockout";
        if (over_limit(dose, ms)) return "daily_limit";
        return start_pulse(dose, ms, true, NO_DOSE) ? nullptr : "storage";
    }
    return "rejected";
}

// Two points: pH 7 then pH 4, or dry then the 1.413 mS/cm standard (FR-HYDRO-13)
const char* HydroNode::calibrate(Loop loop, const char* point, cJSON* data) {
    const bool first = !strcmp(point, POINTS[loop][0]);
    if (!first && strcmp(point, POINTS[loop][1])) return "rejected";
    const double raw = rounded(raw_[loop].value(), 10), temp = measure(M_TEMP);
    if (std::isnan(raw) || raw > PROBE_MAX_MV || (loop == PH && raw < PH_MIN_MV) || (loop == EC && !first && std::isnan(temp))) return "sensor_fault";
    // The probe is in a test liquid now. Its value must not start a dose, so the mixing wait starts again.
    if (pulse_.channel != NO_DOSE) return "dosing_lockout";
    wait_ = {};
    lockout_ms_ = config_.settings.lockout_min * MINUTE;
    out_count_[loop] = 0;

    if (first) {
        pending_[loop] = raw;
    } else {
        if (std::isnan(pending_[loop])) return "calibration_order";
        if (std::fabs(raw - pending_[loop]) < MIN_POINT_MV || (loop == EC && raw < pending_[loop])) return "calibration_points_too_close";
        char text[64];
        if (loop == PH) {
            snprintf(text, sizeof text, "%.1f %.1f", pending_[PH], raw);
        } else {
            snprintf(text, sizeof text, "%.1f %.1f %.2f", pending_[EC], raw, temp);
        }
        if (!store_.save(loop == PH ? "cal_ph" : "cal_ec", text)) return "storage";  // saved before it is confirmed
        if (loop == PH) {
            ph7_mv_ = pending_[PH], ph4_mv_ = raw, ph_calibrated_ = true;
        } else {
            dry_mv_ = pending_[EC], standard_mv_ = raw, standard_temp_ = temp, ec_calibrated_ = true;
        }
        cJSON* details = cJSON_CreateObject();
        add_text(details, "result", "ok");
        add_text(details, "probe", LOOPS[loop]);
        cJSON* result = cJSON_AddObjectToObject(data, "calibration");
        for (int i = 0; i < 2; i++) {
            const std::string key = std::string(POINTS[loop][i]) + "_mv";
            add_number(details, key.c_str(), i ? raw : pending_[loop]);
            add_number(result, key.c_str(), i ? raw : pending_[loop]);
        }
        event("calibration", details);
        pending_[loop] = NAN;
    }
    add_text(data, "point", point);
    add_number(data, "raw_mv", raw);
    cJSON_AddBoolToObject(data, "complete", !first);
    return nullptr;
}

}  // namespace hydro
