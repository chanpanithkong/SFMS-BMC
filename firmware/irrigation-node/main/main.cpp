// ESP32 firmware of the irrigation node: its valves, pump and sensors. The rules are in components/irrigation_core.
//
// The pins are read from the stored settings at the start. When the Devices page moves a part to another pin, the
// node restarts to use it (pins_moved).
#include <cstdlib>
#include <cstring>

#include "app.h"
#include "driver/pulse_cnt.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "irrigation_core.h"
#include "pins.h"

using namespace irrigation;

namespace {

const char* TAG = "irrigation";
Config pins_in_use;  // the pins of the start

bool same_pins(const Config& a, const Config& b) {
    if (a.pump != b.pump || a.main_valve != b.main_valve || a.float_pin != b.float_pin || a.flow != b.flow || a.rain != b.rain ||
        a.probes.size() != b.probes.size() || a.beds.size() != b.beds.size())
        return false;
    for (size_t i = 0; i < a.probes.size(); i++)
        if (a.probes[i].pin != b.probes[i].pin) return false;
    for (size_t i = 0; i < a.beds.size(); i++)
        if (a.beds[i].pin != b.beds[i].pin) return false;
    return true;
}

uint64_t output_pins(const Config& c) {
    uint64_t pins = 0;
    for (int8_t pin : {c.pump, c.main_valve})
        if (pin >= 0) pins |= 1ULL << pin;
    for (const BedSpec& bed : c.beds) pins |= 1ULL << bed.pin;
    return pins;
}

#if !CONFIG_SFMS_BENCH
// ---- soil-moisture probes: raw 12-bit readings of ADC1 (C-06). The pull-down makes a cut cable read about 0. ----
adc_oneshot_unit_handle_t adc;

void start_adc() {
    adc_oneshot_unit_init_cfg_t unit = {};
    unit.unit_id = ADC_UNIT_1;
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &adc));
    adc_oneshot_chan_cfg_t config = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
    for (const ProbeSpec& probe : pins_in_use.probes) {
        adc_unit_t id;
        adc_channel_t channel;
        if (adc_oneshot_io_to_channel(probe.pin, &id, &channel) == ESP_OK) ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, channel, &config));
    }
}

sfms::Sample read_probe(int8_t pin) {
    adc_unit_t id;
    adc_channel_t channel;
    if (adc_oneshot_io_to_channel(pin, &id, &channel) != ESP_OK) return {};
    int sum = 0, raw = 0;
    for (int i = 0; i < 16; i++) {
        if (adc_oneshot_read(adc, channel, &raw) != ESP_OK) return {};
        sum += raw;
    }
    return {true, sum / 16.0};
}

// All contacts connect to GND, so a cut cable reads "no water", "no flow" and "no rain"
bool closed(int8_t pin) { return pin >= 0 && pins::closed(pin); }

#if !CONFIG_SFMS_FLOW_SWITCH
pcnt_unit_handle_t counter;

void start_flow() {
    if (pins_in_use.flow < 0) return;
    pcnt_unit_config_t unit = {};
    unit.low_limit = -1;
    unit.high_limit = 30000;
    ESP_ERROR_CHECK(pcnt_new_unit(&unit, &counter));
    pcnt_glitch_filter_config_t filter = {.max_glitch_ns = 10000};
    ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(counter, &filter));
    pcnt_chan_config_t config = {};
    config.edge_gpio_num = pins_in_use.flow;
    config.level_gpio_num = -1;
    pcnt_channel_handle_t channel;
    ESP_ERROR_CHECK(pcnt_new_channel(counter, &config, &channel));
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(channel, PCNT_CHANNEL_EDGE_ACTION_HOLD, PCNT_CHANNEL_EDGE_ACTION_INCREASE));
    ESP_ERROR_CHECK(pcnt_unit_enable(counter));
    ESP_ERROR_CHECK(pcnt_unit_clear_count(counter));
    ESP_ERROR_CHECK(pcnt_unit_start(counter));
    pins::start_input(pins_in_use.flow);  // the counter driver changes the pull-up, so set it last
}

// Pulses of the last 2 s, counted in four parts of 0.5 s
bool flowing() {
    static int part[4] = {}, index = 0;
    static int64_t next = 0;
    static bool result = false;
    if (!counter || esp_timer_get_time() < next) return result;
    next = esp_timer_get_time() + 500'000;
    pcnt_unit_get_count(counter, &part[index]);
    pcnt_unit_clear_count(counter);
    index = (index + 1) % 4;
    return result = part[0] + part[1] + part[2] + part[3] >= CONFIG_SFMS_FLOW_MIN_PULSES;
}
#else
void start_flow() {
    if (pins_in_use.flow >= 0) pins::start_input(pins_in_use.flow);
}
bool flowing() { return closed(pins_in_use.flow); }
#endif

void start_sensors() {
    start_adc();
    for (int8_t pin : {pins_in_use.float_pin, pins_in_use.rain})
        if (pin >= 0) pins::start_input(pin);
    start_flow();
}

void read_sensors(Inputs& in) {
    static int64_t next = 0;
    static sfms::Sample probes[MAX_PROBES];
    if (esp_timer_get_time() >= next) {  // the rules use a value every 10 s
        next = esp_timer_get_time() + 1'000'000;
        for (size_t i = 0; i < pins_in_use.probes.size(); i++) probes[i] = read_probe(pins_in_use.probes[i].pin);
    }
    in.water = closed(pins_in_use.float_pin);
    in.flow = flowing();
    in.rain = closed(pins_in_use.rain);
    for (int i = 0; i < MAX_PROBES; i++) in.probe[i] = probes[i];
}
#else
// ---- test build: inputs from the console ----
portMUX_TYPE bench_lock = portMUX_INITIALIZER_UNLOCKED;
Inputs bench;

void start_sensors() {
    ESP_LOGW(TAG, "TEST BUILD: the inputs are not real. Do not connect a pump or valves.");
    for (int i = 0; i < MAX_PROBES; i++) bench.probe[i] = {true, 2000};
}
void read_sensors(Inputs& in) {
    taskENTER_CRITICAL(&bench_lock);
    in = bench;
    taskEXIT_CRITICAL(&bench_lock);
}
#endif

class IrrigationBoard : public Board {
public:
    const char* name() const override { return "irrigation"; }

    sfms::BaseNode& make(const sfms::Start& start) override {
        static IrrigationNode made(start);
        node_ = &made;
        return made;
    }

    // Every valve is normally closed and every output starts OFF (FR-IRR-26)
    void start() override {
        pins_in_use = node_->config();
        outputs_ = output_pins(pins_in_use);
        for (int pin = 0; pin < 40; pin++)
            if (outputs_ >> pin & 1) pins::start_output(pin);
        start_sensors();
    }

    void step(uint32_t dt_ms) override {
        static Inputs inputs;
        read_sensors(inputs);
        node_->tick(dt_ms, inputs);
    }

    void write() override {
        const uint64_t on = node_->on_pins() & outputs_;
        for (int pin = 0; pin < 40; pin++)
            if (outputs_ >> pin & 1) pins::set(pin, on >> pin & 1);
        if (on == last_on_) return;
        ESP_LOGI(TAG, "outputs ON: %02x%08x", static_cast<unsigned>(on >> 32), static_cast<unsigned>(on));
        last_on_ = on;
    }

    // The pump first: a valve that closes against a running pump makes a pressure surge
    void all_off() override {
        if (pins_in_use.pump >= 0) pins::set(pins_in_use.pump, false);
        for (int pin = 0; pin < 40; pin++)
            if (outputs_ >> pin & 1) pins::set(pin, false);
    }

    bool pins_moved() const override { return !same_pins(node_->config(), pins_in_use); }

#if CONFIG_SFMS_BENCH
    const char* input_help() const override { return "input water|flow|rain 0|1, or input moisture_N <raw 0 to 4095>|none"; }
    bool input(const char* name, const char* value) override {
        const double number = atof(value);
        bool found = true;
        taskENTER_CRITICAL(&bench_lock);
        if (!strcmp(name, "water")) bench.water = number != 0;
        else if (!strcmp(name, "flow")) bench.flow = number != 0;
        else if (!strcmp(name, "rain")) bench.rain = number != 0;
        else {
            found = false;
            for (size_t i = 0; i < pins_in_use.probes.size(); i++)
                if (pins_in_use.probes[i].key == name) bench.probe[i] = {strcmp(value, "none") != 0, number}, found = true;
        }
        taskEXIT_CRITICAL(&bench_lock);
        return found;
    }
#endif

private:
    IrrigationNode* node_ = nullptr;
    uint64_t outputs_ = 0, last_on_ = 0;
};

}  // namespace

extern "C" void app_main() {
    static IrrigationBoard board;
    run_node(board);
}
