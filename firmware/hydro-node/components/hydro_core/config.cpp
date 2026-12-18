// Checks and stores the configuration sent by the server. Limits: HydroSettings in backend/app/services/hydro.py.
#include <cstring>

#include "hydro_core.h"
#include "node_json.h"

namespace hydro {

namespace {

struct PartInfo {
    const char* name;
    Pin kind;
};
const PartInfo PARTS[PART_COUNT] = {
    {"ph", Pin::ANALOG},      {"ec", Pin::ANALOG},     {"battery_voltage", Pin::ANALOG}, {"solution_temp", Pin::OUTPUT}, {"level", Pin::INPUT},
    {"float", Pin::INPUT},    {"flow", Pin::INPUT},    {"mains", Pin::INPUT},            {"circulation", Pin::OUTPUT},     {"ph_up", Pin::OUTPUT},
    {"ph_down", Pin::OUTPUT}, {"nutrient_a", Pin::OUTPUT}, {"nutrient_b", Pin::OUTPUT}, {"topup_valve", Pin::OUTPUT},
    {"high_level", Pin::INPUT},
};

bool parse_settings(const cJSON* object, Settings& s) {
    Reader read{object};
    if (const cJSON* mode = cJSON_GetObjectItemCaseSensitive(object, "programme_mode")) {
        if (!cJSON_IsString(mode)) return false;
        s.interval = !strcmp(mode->valuestring, "interval");
        if (!s.interval && strcmp(mode->valuestring, "continuous")) return false;
    }
    read.integer("day_on_min", s.day_on_min, 1, 60);
    read.integer("day_off_min", s.day_off_min, 1, 30);
    read.optional_integer("night_on_min", s.night_on_min, 1, 60);
    read.optional_integer("night_off_min", s.night_off_min, 1, 30);
    read.clock("day_start", s.day_start);
    read.clock("night_start", s.night_start);
    read.number("ph_min", s.ph_min, 4.5, 7.5);
    read.number("ph_max", s.ph_max, 4.5, 7.5);
    read.number("ec_min", s.ec_min, 0.5, 3.0);
    read.number("ec_max", s.ec_max, 0.5, 3.0);
    read.number("tank_depth_cm", s.tank_depth_cm, 0.1, 500);
    read.number("sensor_gap_cm", s.sensor_gap_cm, 0, 200);
    read.number("battery_low_v", s.battery_low_v, 3, 60);
    read.boolean("auto_ph", s.automatic[PH]);
    read.boolean("auto_ec", s.automatic[EC]);
    read.integer("pulse_sec", s.pulse_sec, 1, MAX_PULSE_SEC);
    read.integer("lockout_min", s.lockout_min, 5, 120);
    read.integer("ab_wait_sec", s.ab_wait_sec, 5, 300);
    read.integer("daily_limit_sec", s.daily_limit_sec, 5, 300);
    read.integer("ph_reset", s.reset[PH], 0, 1000000000);
    read.integer("ec_reset", s.reset[EC], 0, 1000000000);
    read.boolean("auto_topup", s.topup);
    read.integer("topup_start_pct", s.topup_start_pct, 20, 90);
    read.integer("topup_reset", s.topup_reset, 0, 1000000000);
    return read.good && s.ph_min < s.ph_max && s.ec_min < s.ec_max && (s.night_on_min == 0) == (s.night_off_min == 0) && s.day_start != s.night_start;
}

bool parse_channels(const cJSON* object, Channels& channels) {
    uint64_t used = 0;
    for (int part = 0; part < PART_COUNT; part++) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, PARTS[part].name);
        channels.pin[part] = -1;  // a disabled part is not in the message
        if (!item) continue;
        if (!parse_pin(item, PARTS[part].kind, used, channels.pin[part])) return false;
    }
    return channels.has(P_FLOAT) && channels.has(P_CIRCULATION);  // no pump without dry-run protection (FR-HYDRO-03)
}

}  // namespace

bool Channels::operator==(const Channels& other) const { return !memcmp(pin, other.pin, sizeof pin); }

bool parse_config(const cJSON* body, Config& config) {
    Config next = config;
    const cJSON* version = cJSON_GetObjectItemCaseSensitive(body, "version");
    const cJSON* settings = cJSON_GetObjectItemCaseSensitive(body, "hydro");
    const cJSON* channels = cJSON_GetObjectItemCaseSensitive(body, "channels");
    if (!cJSON_IsNumber(version) || version->valueint < 1 || !cJSON_IsObject(settings)) return false;
    next.version = version->valueint;
    if (!parse_settings(settings, next.settings)) return false;
    if (channels && (!cJSON_IsObject(channels) || !parse_channels(channels, next.channels))) return false;
    config = next;
    return true;
}

std::string config_json(const Config& config) {
    const Settings& s = config.settings;
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "version", config.version);
    cJSON* hydro = cJSON_AddObjectToObject(body, "hydro");
    cJSON_AddStringToObject(hydro, "programme_mode", s.interval ? "interval" : "continuous");
    cJSON_AddNumberToObject(hydro, "day_on_min", s.day_on_min);
    cJSON_AddNumberToObject(hydro, "day_off_min", s.day_off_min);
    if (s.night_on_min) {
        cJSON_AddNumberToObject(hydro, "night_on_min", s.night_on_min);
        cJSON_AddNumberToObject(hydro, "night_off_min", s.night_off_min);
    }
    cJSON_AddStringToObject(hydro, "day_start", clock_text(s.day_start).c_str());
    cJSON_AddStringToObject(hydro, "night_start", clock_text(s.night_start).c_str());
    cJSON_AddNumberToObject(hydro, "ph_min", s.ph_min);
    cJSON_AddNumberToObject(hydro, "ph_max", s.ph_max);
    cJSON_AddNumberToObject(hydro, "ec_min", s.ec_min);
    cJSON_AddNumberToObject(hydro, "ec_max", s.ec_max);
    cJSON_AddNumberToObject(hydro, "tank_depth_cm", s.tank_depth_cm);
    cJSON_AddNumberToObject(hydro, "sensor_gap_cm", s.sensor_gap_cm);
    cJSON_AddNumberToObject(hydro, "battery_low_v", s.battery_low_v);
    cJSON_AddBoolToObject(hydro, "auto_ph", s.automatic[PH]);
    cJSON_AddBoolToObject(hydro, "auto_ec", s.automatic[EC]);
    cJSON_AddNumberToObject(hydro, "pulse_sec", s.pulse_sec);
    cJSON_AddNumberToObject(hydro, "lockout_min", s.lockout_min);
    cJSON_AddNumberToObject(hydro, "ab_wait_sec", s.ab_wait_sec);
    cJSON_AddNumberToObject(hydro, "daily_limit_sec", s.daily_limit_sec);
    cJSON_AddNumberToObject(hydro, "ph_reset", s.reset[PH]);
    cJSON_AddNumberToObject(hydro, "ec_reset", s.reset[EC]);
    cJSON_AddBoolToObject(hydro, "auto_topup", s.topup);
    cJSON_AddNumberToObject(hydro, "topup_start_pct", s.topup_start_pct);
    cJSON_AddNumberToObject(hydro, "topup_reset", s.topup_reset);
    cJSON* channels = cJSON_AddObjectToObject(body, "channels");
    for (int part = 0; part < PART_COUNT; part++) {
        if (config.channels.pin[part] < 0) continue;
        cJSON_AddStringToObject(channels, PARTS[part].name, pin_name(config.channels.pin[part]).c_str());
    }
    return take(body);
}

}  // namespace hydro
