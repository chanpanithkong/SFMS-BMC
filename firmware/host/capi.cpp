// Plain C functions around the node classes, so that the Python tests can run the real firmware logic.
#include <cstdio>
#include <map>

#include "air_sensor.h"
#include "cJSON.h"
#include "house_core.h"
#include "hydro_core.h"
#include "irrigation_core.h"
#include "poultry_core.h"

using namespace sfms;

namespace {
struct MemoryStore : Store {
    std::map<std::string, std::string> values;
    bool fail_save = false, fail_load = false;
    int saves = 0;
    Load load(const char* key, std::string& value) override {
        auto found = values.find(key);
        if (found == values.end()) return Load::missing;
        if (fail_load) return Load::error;
        value = found->second;
        return Load::ok;
    }
    bool save(const char* key, const std::string& value) override {
        if (fail_save) return false;
        saves++;
        values[key] = value;
        return true;
    }
    bool erase(const char* key) override { return values.erase(key) > 0; }
};
struct Flash {
    MemoryStore settings, events;
    std::string firmware = "1.2.0";
    bool trial = false;
    Start start(const char* boot_id) { return {settings, events, boot_id, "power_on", firmware.c_str(), 7 * 60, trial}; }
};
std::string text;  // result of the last call

hydro::HydroNode* hydro_of(BaseNode* node) { return static_cast<hydro::HydroNode*>(node); }
house::HouseNode* house_of(BaseNode* node) { return static_cast<house::HouseNode*>(node); }
poultry::PoultryNode* poultry_of(BaseNode* node) { return static_cast<poultry::PoultryNode*>(node); }
irrigation::IrrigationNode* irrigation_of(BaseNode* node) { return static_cast<irrigation::IrrigationNode*>(node); }
}  // namespace

extern "C" {
// ---- storage ----
Flash* flash_new() { return new Flash; }
void flash_free(Flash* flash) { delete flash; }
void flash_fail(Flash* flash, int save, int load) {
    flash->settings.fail_save = save;
    flash->settings.fail_load = load;
}
int flash_saves(Flash* flash) { return flash->settings.saves; }
const char* flash_get(Flash* flash, int events, const char* key) {
    auto& values = (events ? flash->events : flash->settings).values;
    auto found = values.find(key);
    return found == values.end() ? nullptr : found->second.c_str();
}
void flash_set(Flash* flash, int events, const char* key, const char* value) { (events ? flash->events : flash->settings).values[key] = value; }

void flash_firmware(Flash* flash, const char* version, int trial) {  // for the next start
    flash->firmware = version;
    flash->trial = trial;
}

// ---- every node ----
void node_free(BaseNode* node) { delete node; }
void node_command(BaseNode* node, const char* payload, int length, int retained) { node->on_command(payload, length, retained); }
void node_config(BaseNode* node, const char* payload, int length) { node->on_config(payload, length); }
void node_time(BaseNode* node, int64_t epoch_ms) { node->set_time(epoch_ms); }
void node_connected(BaseNode* node, int connected) { node->set_connected(connected); }
const char* node_state(BaseNode* node) { return (text = node->state_json()).c_str(); }
// "topic qos retain payload" or null
const char* node_message(BaseNode* node) {
    if (node->outbox().empty()) return nullptr;
    const Message& m = node->outbox().front();
    text = std::string(m.topic) + " " + std::to_string(m.qos) + " " + (m.retain ? "1 " : "0 ") + m.payload;
    node->outbox().pop_front();
    return text.c_str();
}
const char* node_event(BaseNode* node, uint32_t* seq) { return node->next_event(*seq, text) ? text.c_str() : nullptr; }
int node_load_events(BaseNode* node, int slots) { return node->load_events(slots); }
void node_confirm(BaseNode* node, uint32_t seq) { node->confirm_event(seq); }
int node_stored(BaseNode* node) { return node->stored_events(); }
// "version path port size" or null
const char* node_next_update(BaseNode* node) {
    Update u;
    if (!node->next_update(u)) return nullptr;
    return (text = u.version + " " + u.path + " " + std::to_string(u.port) + " " + std::to_string(u.size)).c_str();
}
void node_update_failed(BaseNode* node, const char* reason) { node->update_failed(reason); }
int node_save_update(BaseNode* node) { return node->save_update(); }
int node_trial(BaseNode* node) { return static_cast<int>(node->trial()); }
int node_trial_without_outputs(BaseNode* node) { return static_cast<int>(node->trial(false)); }
void node_end_trial(BaseNode* node, int good) { node->end_trial(good); }
int64_t version_parse(const char* value) { return version_number(value); }
int64_t time_parse(const char* value) {
    int64_t ms;
    return parse_time(value, ms) ? ms : -1;
}

// ---- hydroponics ----
struct CInputs {
    int32_t water, flow, mains;
    int32_t ok[5];  // battery_v, ph_mv, ec_mv, temp_c, distance_cm
    double value[5];
    int32_t room;
};
BaseNode* hydro_new(Flash* flash, const char* boot_id) { return new hydro::HydroNode(flash->start(boot_id)); }
void hydro_tick(BaseNode* node, uint32_t dt_ms, const CInputs* in) {
    hydro::Inputs inputs;
    inputs.water = in->water, inputs.flow = in->flow, inputs.mains = in->mains, inputs.room = in->room;
    Sample* samples[] = {&inputs.battery_v, &inputs.ph_mv, &inputs.ec_mv, &inputs.temp_c, &inputs.distance_cm};
    for (int i = 0; i < 5; i++) *samples[i] = {in->ok[i] != 0, in->value[i]};
    hydro_of(node)->tick(dt_ms, inputs);
}
// Pump in bit 0, dosing output + 1 in bits 1 to 3, top-up valve in bit 4
int hydro_outputs(BaseNode* node) {
    const hydro::Outputs out = hydro_of(node)->outputs();
    return out.circulation | (out.dose + 1) << 1 | out.topup << 4;
}
int hydro_dose_left(BaseNode* node) { return hydro_of(node)->outputs().dose_left_ms; }
int hydro_pin(BaseNode* node, int part) { return hydro_of(node)->config().channels.pin[part]; }
const char* hydro_config_json(BaseNode* node) { return (text = hydro::config_json(hydro_of(node)->config())).c_str(); }
// Last correct value in the bytes, or -1
double distance_parse(const uint8_t* bytes, int length) {
    hydro::DistanceReader reader;
    double result = -1;
    for (int i = 0; i < length; i++)
        if (reader.feed(bytes[i])) result = reader.centimetres();
    return result;
}

// ---- house ----
BaseNode* house_new(Flash* flash, const char* boot_id) { return new house::HouseNode(flash->start(boot_id)); }
void house_tick(BaseNode* node, uint32_t dt_ms, uint64_t closed) { house_of(node)->tick(dt_ms, closed); }
uint64_t house_pins(BaseNode* node) { return house_of(node)->on_pins(); }
const char* house_config_json(BaseNode* node) { return (text = house::config_json(house_of(node)->config())).c_str(); }

// ---- poultry ----
BaseNode* poultry_new(Flash* flash, const char* boot_id) { return new poultry::PoultryNode(flash->start(boot_id)); }
// NAN: the sensor does not answer
void poultry_tick(BaseNode* node, uint32_t dt_ms, double air, double humidity, const uint64_t* roms, const double* values, int count) {
    const auto sample = [](double value) { return Sample{value == value, value}; };
    poultry::Inputs in;
    in.temperature = sample(air);
    in.humidity = sample(humidity);
    in.probe_count = count;
    for (int i = 0; i < count; i++) in.probes[i] = {roms[i], sample(values[i])};
    poultry_of(node)->tick(dt_ms, in);
}
int poultry_outputs(BaseNode* node) {  // bits: fan, heat lamp, lights
    int bits = 0;
    for (int o = 0; o < poultry::OUTPUT_COUNT; o++) bits |= poultry_of(node)->on(static_cast<poultry::Output>(o)) << o;
    return bits;
}
double poultry_reading(BaseNode* node, int metric) { return poultry_of(node)->reading(static_cast<poultry::Metric>(metric)); }
const char* poultry_config_json(BaseNode* node) { return (text = poultry::config_json(poultry_of(node)->config())).c_str(); }
// Compares two `channels` objects
int poultry_pins_differ(const char* first, const char* second) {
    poultry::Config configs[2];
    for (int i = 0; i < 2; i++) {
        cJSON* body = cJSON_Parse((std::string("{\"version\":1,\"poultry\":{},\"channels\":") + (i ? second : first) + "}").c_str());
        poultry::parse_config(body, configs[i]);
        cJSON_Delete(body);
    }
    return !configs[0].same_pins(configs[1]);
}
int sht31_parse(const uint8_t* raw, double* out) {
    const poultry::AirValue value = poultry::sht31_value(raw);
    out[0] = value.temperature, out[1] = value.humidity;
    return value.ok;
}
// -1: no calibration, 0: no value, 1: good
int bme280_parse(const uint8_t* low, const uint8_t* high, const uint8_t* raw, double* out) {
    poultry::Bme280 sensor;
    if (!sensor.calibrate(low, high)) return -1;
    const poultry::AirValue value = sensor.value(raw);
    out[0] = value.temperature, out[1] = value.humidity;
    return value.ok;
}

// ---- irrigation ----
struct CIrrigationInputs {
    int32_t water, flow, rain;
    int32_t ok[irrigation::MAX_PROBES];
    double value[irrigation::MAX_PROBES];
};
BaseNode* irrigation_new(Flash* flash, const char* boot_id) { return new irrigation::IrrigationNode(flash->start(boot_id)); }
void irrigation_tick(BaseNode* node, uint32_t dt_ms, const CIrrigationInputs* in) {
    irrigation::Inputs inputs;
    inputs.water = in->water, inputs.flow = in->flow, inputs.rain = in->rain;
    for (int i = 0; i < irrigation::MAX_PROBES; i++) inputs.probe[i] = {in->ok[i] != 0, in->value[i]};
    irrigation_of(node)->tick(dt_ms, inputs);
}
uint64_t irrigation_pins(BaseNode* node) { return irrigation_of(node)->on_pins(); }
const char* irrigation_config_json(BaseNode* node) { return (text = irrigation::config_json(irrigation_of(node)->config())).c_str(); }
}
