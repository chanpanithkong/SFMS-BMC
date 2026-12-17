// Checks and stores the configuration sent by the server. Limits: HydroSettings in backend/app/services/hydro.py.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>

#include "cJSON.h"
#include "hydro_core.h"

namespace hydro {

namespace {

enum Kind { ANALOG, INPUT, ONE_WIRE, OUTPUT };
struct PartInfo {
    const char* name;
    Kind kind;
};
const PartInfo PARTS[PART_COUNT] = {
    {"ph", ANALOG},      {"ec", ANALOG},     {"battery_voltage", ANALOG}, {"solution_temp", ONE_WIRE}, {"level", INPUT},
    {"float", INPUT},    {"flow", INPUT},    {"mains", INPUT},            {"circulation", OUTPUT},     {"ph_up", OUTPUT},
    {"ph_down", OUTPUT}, {"nutrient_a", OUTPUT}, {"nutrient_b", OUTPUT},
};

// Pins that are free, stay OFF at boot and are not used by the flash or the serial port (IF-HW-01, C-06)
constexpr uint64_t pins(std::initializer_list<int> list) {
    uint64_t mask = 0;
    for (int pin : list) mask |= 1ULL << pin;
    return mask;
}
constexpr uint64_t OUTPUT_PINS = pins({4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33});
constexpr uint64_t INPUT_PINS = OUTPUT_PINS | pins({34, 35, 36, 39});
constexpr uint64_t ADC1_PINS = pins({32, 33, 34, 35, 36, 39});

bool pin_allowed(Kind kind, int pin) {
    uint64_t allowed = kind == ANALOG ? ADC1_PINS : kind == INPUT ? INPUT_PINS : OUTPUT_PINS;
    return (allowed >> pin) & 1;
}

// Each reader leaves the value alone when the key is missing and clears `good` when it is wrong.
struct Reader {
    const cJSON* object;
    bool good = true;

    void number(const char* key, double& value, double low, double high) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
        if (!item) return;
        if (!cJSON_IsNumber(item) || !(item->valuedouble >= low && item->valuedouble <= high)) {
            good = false;
            return;
        }
        value = item->valuedouble;
    }
    void integer(const char* key, int& value, int low, int high) {
        double number_value = value;
        number(key, number_value, low, high);
        if (number_value != std::floor(number_value)) good = false;
        value = static_cast<int>(number_value);
    }
    void optional_integer(const char* key, int& value, int low, int high) {
        if (cJSON_IsNull(cJSON_GetObjectItemCaseSensitive(object, key))) {
            value = 0;
            return;
        }
        integer(key, value, low, high);
    }
    void boolean(const char* key, bool& value) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
        if (!item) return;
        if (!cJSON_IsBool(item)) good = false;
        value = cJSON_IsTrue(item);
    }
    void clock(const char* key, int& minutes) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, key);
        if (!item) return;
        int hour = 0, minute = 0, end = 0;
        if (!cJSON_IsString(item) || sscanf(item->valuestring, "%2d:%2d%n", &hour, &minute, &end) != 2 || end != 5 || item->valuestring[5] || hour < 0 ||
            hour > 23 || minute < 0 || minute > 59) {
            good = false;
            return;
        }
        minutes = hour * 60 + minute;
    }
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
    return read.good && s.ph_min < s.ph_max && s.ec_min < s.ec_max && (s.night_on_min == 0) == (s.night_off_min == 0) && s.day_start != s.night_start;
}

bool parse_channels(const cJSON* object, Channels& channels) {
    uint64_t used = 0;
    for (int part = 0; part < PART_COUNT; part++) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, PARTS[part].name);
        channels.pin[part] = -1;  // a disabled part is not in the message
        if (!item) continue;
        int pin = 0, end = 0;
        // Expander (`expN`) and external ADC (`adcN`) channels are not supported by this firmware.
        if (!cJSON_IsString(item) || sscanf(item->valuestring, "gpio%2d%n", &pin, &end) != 1 || item->valuestring[end] || pin < 0 || pin > 39 ||
            !pin_allowed(PARTS[part].kind, pin) || (used >> pin & 1))
            return false;
        used |= 1ULL << pin;
        channels.pin[part] = static_cast<int8_t>(pin);
    }
    return channels.has(P_FLOAT) && channels.has(P_CIRCULATION);  // no pump without dry-run protection (FR-HYDRO-03)
}

std::string clock_text(int minutes) {
    char text[16];
    snprintf(text, sizeof text, "%02d:%02d", minutes / 60, minutes % 60);
    return text;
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
    cJSON* channels = cJSON_AddObjectToObject(body, "channels");
    for (int part = 0; part < PART_COUNT; part++) {
        if (config.channels.pin[part] < 0) continue;
        char name[16];
        snprintf(name, sizeof name, "gpio%d", config.channels.pin[part]);
        cJSON_AddStringToObject(channels, PARTS[part].name, name);
    }
    char* text = cJSON_PrintUnformatted(body);
    std::string result = text ? text : "";
    cJSON_free(text);
    cJSON_Delete(body);
    return result;
}

}  // namespace hydro
