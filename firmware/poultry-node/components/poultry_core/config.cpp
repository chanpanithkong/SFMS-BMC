// Checks and stores the configuration sent by the server. Limits: PoultrySettings in backend/app/services/farm.py.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "node_json.h"
#include "poultry_core.h"

namespace poultry {

namespace {

const char* const OUTPUTS[OUTPUT_COUNT] = {"fan", "heat_lamp", "lights"};
const char* const METRICS[METRIC_COUNT] = {"temperature", "humidity", "brooder_temp", "water_temp"};
constexpr uint64_t I2C_PINS = 1ULL << 21 | 1ULL << 22;

// null: the node chooses
void read_probe(Reader& read, const char* key, uint64_t& rom) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(read.object, key);
    if (!item) return;
    rom = 0;
    if (cJSON_IsNull(item)) return;
    const char* text = cJSON_IsString(item) ? item->valuestring : "";
    if (strlen(text) != 16 || strspn(text, "0123456789abcdef") != 16 || strncmp(text, "28", 2)) read.good = false;
    else rom = strtoull(text, nullptr, 16);
}

void read_start(Reader& read, int64_t& days) {
    const cJSON* item = cJSON_GetObjectItemCaseSensitive(read.object, "brooding_start");
    if (!item) return;
    days = -1;
    if (cJSON_IsNull(item)) return;
    int year = 0, month = 0, day = 0, end = 0;
    if (!cJSON_IsString(item) || sscanf(item->valuestring, "%4d-%2d-%2d%n", &year, &month, &day, &end) != 3 || item->valuestring[end] || year < 1970 ||
        month < 1 || month > 12 || day < 1 || day > 31) {
        read.good = false;
        return;
    }
    days = days_from_civil(year, month, day);
}

void read_steps(Reader& read, std::vector<Step>& steps) {
    const cJSON* list = cJSON_GetObjectItemCaseSensitive(read.object, "brooding_steps");
    if (!list) return;
    steps.clear();
    if (!cJSON_IsArray(list) || cJSON_GetArraySize(list) > 12) read.good = false;
    const cJSON* item;
    cJSON_ArrayForEach(item, list) {
        Step step{0, 0};
        Reader one{item};
        one.integer("day", step.day, 1, 100);
        one.number("setpoint", step.setpoint, 20, 35);
        if (!one.good || !step.day || step.setpoint == 0) read.good = false;
        steps.push_back(step);
    }
    std::sort(steps.begin(), steps.end(), [](const Step& a, const Step& b) { return a.day < b.day; });
}

bool parse_channels(const cJSON* object, Config& config) {
    uint64_t used = 0;
    for (int m = 0; m < METRIC_COUNT; m++) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, METRICS[m]);
        config.measured[m] = item != nullptr;  // a disabled part is not in the message
        if (!item) continue;
        if (m == M_AIR || m == M_HUMIDITY) {
            if (strcmp(text_of(object, METRICS[m]), "i2c")) return false;
            used |= I2C_PINS;
        }
    }
    int8_t probe = -1;
    for (Metric m : {M_BROODER, M_WATER}) {
        if (!config.measured[m]) continue;
        uint64_t others = used;
        int8_t pin = -1;
        if (!parse_pin(cJSON_GetObjectItemCaseSensitive(object, METRICS[m]), Pin::OUTPUT, others, pin) || (probe >= 0 && pin != probe)) return false;
        probe = pin;
    }
    config.probe_pin = probe;
    if (probe >= 0) used |= 1ULL << probe;
    for (int o = 0; o < OUTPUT_COUNT; o++) {
        const cJSON* item = cJSON_GetObjectItemCaseSensitive(object, OUTPUTS[o]);
        config.pin[o] = -1;
        if (item && !parse_pin(item, Pin::OUTPUT, used, config.pin[o])) return false;
    }
    // Both protect the birds from heat and cannot be disabled (FR-POULTRY-04)
    return config.measured[M_AIR] && config.pin[FAN] >= 0;
}

std::string date_text(int64_t days) {
    // Counts up from the first of January; the programme starts at most some decades after 1970
    int year = 1970, month = 1;
    while (days_from_civil(year + 1, 1, 1) <= days) year++;
    while (month < 12 && days_from_civil(year, month + 1, 1) <= days) month++;
    char text[40];
    snprintf(text, sizeof text, "%04d-%02d-%02d", year, month, static_cast<int>(days - days_from_civil(year, month, 1)) + 1);
    return text;
}

}  // namespace

std::string rom_text(uint64_t rom) {
    char text[20];
    snprintf(text, sizeof text, "%08lx%08lx", static_cast<unsigned long>(rom >> 32), static_cast<unsigned long>(rom & 0xFFFFFFFF));
    return text;
}

bool Config::same_pins(const Config& other) const {
    return probe_pin == other.probe_pin && !memcmp(pin, other.pin, sizeof pin) &&
           (measured[M_AIR] || measured[M_HUMIDITY]) == (other.measured[M_AIR] || other.measured[M_HUMIDITY]);
}

bool parse_config(const cJSON* body, Config& config) {
    Config next = config;
    const cJSON* version = cJSON_GetObjectItemCaseSensitive(body, "version");
    const cJSON* settings = cJSON_GetObjectItemCaseSensitive(body, "poultry");
    const cJSON* channels = cJSON_GetObjectItemCaseSensitive(body, "channels");
    if (!cJSON_IsNumber(version) || version->valueint < 1 || !cJSON_IsObject(settings)) return false;
    next.version = version->valueint;
    Reader read{settings};
    read.number("fan_on", next.fan_on, 26, 38);
    read.number("fan_off", next.fan_off, 24, 37.5);
    read.boolean("fan_on_fault", next.fan_on_fault);
    read.number("lamp_setpoint", next.lamp_setpoint, 20, 35);
    read.clock("lights_on", next.lights_on);
    read.number("light_hours", next.light_hours, 0, 24);
    read_probe(read, "brooder_probe", next.brooder_probe);
    read_probe(read, "water_probe", next.water_probe);
    read.boolean("brooding_enabled", next.brooding);
    read_start(read, next.brooding_start);
    read_steps(read, next.steps);
    if (!read.good || next.fan_off > next.fan_on - 0.5 || (next.brooder_probe && next.brooder_probe == next.water_probe) ||
        (next.brooding && (next.brooding_start < 0 || next.steps.empty())))
        return false;
    if (channels && (!cJSON_IsObject(channels) || !parse_channels(channels, next))) return false;
    config = next;
    return true;
}

std::string config_json(const Config& config) {
    cJSON* body = cJSON_CreateObject();
    cJSON_AddNumberToObject(body, "version", config.version);
    cJSON* poultry = cJSON_AddObjectToObject(body, "poultry");
    cJSON_AddNumberToObject(poultry, "fan_on", config.fan_on);
    cJSON_AddNumberToObject(poultry, "fan_off", config.fan_off);
    cJSON_AddBoolToObject(poultry, "fan_on_fault", config.fan_on_fault);
    cJSON_AddNumberToObject(poultry, "lamp_setpoint", config.lamp_setpoint);
    add_text(poultry, "lights_on", clock_text(config.lights_on).c_str());
    cJSON_AddNumberToObject(poultry, "light_hours", config.light_hours);
    add_text(poultry, "brooder_probe", config.brooder_probe ? rom_text(config.brooder_probe).c_str() : nullptr);
    add_text(poultry, "water_probe", config.water_probe ? rom_text(config.water_probe).c_str() : nullptr);
    cJSON_AddBoolToObject(poultry, "brooding_enabled", config.brooding);
    add_text(poultry, "brooding_start", config.brooding_start < 0 ? nullptr : date_text(config.brooding_start).c_str());
    cJSON* steps = cJSON_AddArrayToObject(poultry, "brooding_steps");
    for (const Step& step : config.steps) {
        cJSON* item = cJSON_CreateObject();
        cJSON_AddNumberToObject(item, "day", step.day);
        cJSON_AddNumberToObject(item, "setpoint", step.setpoint);
        cJSON_AddItemToArray(steps, item);
    }
    cJSON* channels = cJSON_AddObjectToObject(body, "channels");
    for (int m = 0; m < METRIC_COUNT; m++)
        if (config.measured[m]) add_text(channels, METRICS[m], m == M_BROODER || m == M_WATER ? pin_name(config.probe_pin).c_str() : "i2c");
    for (int o = 0; o < OUTPUT_COUNT; o++)
        if (config.pin[o] >= 0) add_text(channels, OUTPUTS[o], pin_name(config.pin[o]).c_str());
    return take(body);
}

}  // namespace poultry
