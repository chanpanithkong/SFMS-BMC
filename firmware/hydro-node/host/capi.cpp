// Plain C functions around HydroNode, so that the Python tests can run the real firmware logic.
#include <cstdio>
#include <map>

#include "hydro_core.h"

using namespace hydro;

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
};
std::string text;  // result of the last call
}  // namespace

extern "C" {
struct CInputs {
    int32_t water, flow, mains;
    int32_t ok[5];  // battery_v, ph_mv, ec_mv, temp_c, distance_cm
    double value[5];
};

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

HydroNode* node_new(Flash* flash, const char* boot_id) { return new HydroNode(flash->settings, flash->events, boot_id, "power_on", "host"); }
void node_free(HydroNode* node) { delete node; }
void node_tick(HydroNode* node, uint32_t dt_ms, const CInputs* in) {
    Inputs inputs;
    inputs.water = in->water, inputs.flow = in->flow, inputs.mains = in->mains;
    Sample* samples[] = {&inputs.battery_v, &inputs.ph_mv, &inputs.ec_mv, &inputs.temp_c, &inputs.distance_cm};
    for (int i = 0; i < 5; i++) *samples[i] = {in->ok[i] != 0, in->value[i]};
    node->tick(dt_ms, inputs);
}
void node_command(HydroNode* node, const char* payload, int length, int retained) { node->on_command(payload, length, retained); }
void node_config(HydroNode* node, const char* payload, int length) { node->on_config(payload, length); }
void node_time(HydroNode* node, int64_t epoch_ms) { node->set_time(epoch_ms); }
void node_connected(HydroNode* node, int connected) { node->set_connected(connected); }
// Pump in bit 0, dosing output + 1 in the next bits
int node_outputs(HydroNode* node) { return node->outputs().circulation | (node->outputs().dose + 1) << 1; }
int node_dose_left(HydroNode* node) { return node->outputs().dose_left_ms; }
int node_pin(HydroNode* node, int part) { return node->config().channels.pin[part]; }
const char* node_state(HydroNode* node) { return (text = node->state_json()).c_str(); }
const char* node_config_json(HydroNode* node) { return (text = config_json(node->config())).c_str(); }
// "topic qos retain payload" or null
const char* node_message(HydroNode* node) {
    if (node->outbox().empty()) return nullptr;
    const Message& m = node->outbox().front();
    text = std::string(m.topic) + " " + std::to_string(m.qos) + " " + (m.retain ? "1 " : "0 ") + m.payload;
    node->outbox().pop_front();
    return text.c_str();
}
const char* node_event(HydroNode* node, uint32_t* seq) { return node->next_event(*seq, text) ? text.c_str() : nullptr; }
int node_load_events(HydroNode* node, int slots) { return node->load_events(slots); }
void node_confirm(HydroNode* node, uint32_t seq) { node->confirm_event(seq); }
int node_stored(HydroNode* node) { return node->stored_events(); }
// Last correct value in the bytes, or -1
double distance_parse(const uint8_t* bytes, int length) {
    DistanceReader reader;
    double result = -1;
    for (int i = 0; i < length; i++)
        if (reader.feed(bytes[i])) result = reader.centimetres();
    return result;
}
int64_t time_parse(const char* value) {
    int64_t ms;
    return parse_time(value, ms) ? ms : -1;
}
}
