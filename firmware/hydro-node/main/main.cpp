// ESP32 firmware of the hydroponic node: its pins, sensors and pumps. The rules are in components/hydro_core.
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "app.h"
#include "driver/pulse_cnt.h"
#include "driver/uart.h"
#include "ds18b20.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hydro_core.h"
#include "onewire_bus.h"
#include "pins.h"
#include "slow_value.h"

using namespace hydro;

namespace {

const char* TAG = "hal";
Channels channels;

// ---- outputs ----
esp_timer_handle_t pulse_timer;
Dose active = NO_DOSE;

void set_pin(Part part, bool on) { pins::set(channels.pin[part], on); }

void doses_off(void* = nullptr) {
    for (int part = P_PH_UP; part <= P_NUTRIENT_B; part++) set_pin(static_cast<Part>(part), false);
}

void start_outputs() {
    for (int part = P_CIRCULATION; part <= P_TOPUP; part++)
        if (channels.pin[part] >= 0) pins::start_output(channels.pin[part]);
    esp_timer_create_args_t args = {};
    args.callback = doses_off;
    args.name = "pulse";
    ESP_ERROR_CHECK(esp_timer_create(&args, &pulse_timer));
}

// ---- slow sensors, read by their own task ----
SlowValue temperature{10'000'000}, distance{10'000'000};

#if !CONFIG_SFMS_BENCH
adc_oneshot_unit_handle_t adc;
adc_cali_handle_t adc_scale;

void start_adc() {
    adc_oneshot_unit_init_cfg_t unit = {};
    unit.unit_id = ADC_UNIT_1;  // ADC2 cannot be used with Wi-Fi (C-06)
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &adc));
    adc_oneshot_chan_cfg_t config = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
    for (Part part : {P_PH, P_EC, P_BATTERY}) {
        adc_unit_t id;
        adc_channel_t channel;
        if (channels.has(part) && adc_oneshot_io_to_channel(channels.pin[part], &id, &channel) == ESP_OK)
            ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, channel, &config));
    }
    adc_cali_line_fitting_config_t scale = {};
    scale.unit_id = ADC_UNIT_1;
    scale.atten = ADC_ATTEN_DB_12;
    scale.bitwidth = ADC_BITWIDTH_12;
    scale.default_vref = 1100;
    ESP_ERROR_CHECK(adc_cali_create_scheme_line_fitting(&scale, &adc_scale));
}

Sample read_adc(Part part) {
    adc_unit_t id;
    adc_channel_t channel;
    if (!channels.has(part) || adc_oneshot_io_to_channel(channels.pin[part], &id, &channel) != ESP_OK) return {};
    int sum = 0, raw = 0, mv = 0;
    for (int i = 0; i < 16; i++) {
        if (adc_oneshot_read(adc, channel, &raw) != ESP_OK) return {};
        sum += raw;
    }
    if (adc_cali_raw_to_voltage(adc_scale, sum / 16, &mv) != ESP_OK) return {};
    return {true, static_cast<double>(mv)};
}

void start_input(Part part) {
    if (channels.has(part)) pins::start_input(channels.pin[part]);
}
// All contacts connect to GND, so a cut cable reads "no water", "no flow" and "no mains"
bool closed(Part part) { return channels.has(part) && pins::closed(channels.pin[part]); }

#if !CONFIG_SFMS_FLOW_SWITCH
pcnt_unit_handle_t counter;

void start_flow() {
    if (!channels.has(P_FLOW)) return;
    pcnt_unit_config_t unit = {};
    unit.low_limit = -1;
    unit.high_limit = 30000;
    ESP_ERROR_CHECK(pcnt_new_unit(&unit, &counter));
    pcnt_glitch_filter_config_t filter = {.max_glitch_ns = 10000};
    ESP_ERROR_CHECK(pcnt_unit_set_glitch_filter(counter, &filter));
    pcnt_chan_config_t config = {};
    config.edge_gpio_num = channels.pin[P_FLOW];
    config.level_gpio_num = -1;
    pcnt_channel_handle_t channel;
    ESP_ERROR_CHECK(pcnt_new_channel(counter, &config, &channel));
    ESP_ERROR_CHECK(pcnt_channel_set_edge_action(channel, PCNT_CHANNEL_EDGE_ACTION_HOLD, PCNT_CHANNEL_EDGE_ACTION_INCREASE));
    ESP_ERROR_CHECK(pcnt_unit_enable(counter));
    ESP_ERROR_CHECK(pcnt_unit_clear_count(counter));
    ESP_ERROR_CHECK(pcnt_unit_start(counter));
    start_input(P_FLOW);  // the counter driver changes the pull-up, so set it last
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
void start_flow() { start_input(P_FLOW); }
bool flowing() { return closed(P_FLOW); }
#endif

void temperature_task(void*) {
    onewire_bus_handle_t bus = nullptr;
    onewire_bus_config_t config = {};
    config.bus_gpio_num = channels.pin[P_TEMP];
    onewire_bus_rmt_config_t rmt = {.max_rx_bytes = 10};
    ESP_ERROR_CHECK(onewire_new_bus_rmt(&config, &rmt, &bus));
    ds18b20_device_handle_t probe = nullptr;
    while (true) {
        ds18b20_config_t options = {};
        float celsius = 0;
        if (!probe && ds18b20_new_device_from_bus(bus, &options, &probe) != ESP_OK) probe = nullptr;
        const bool asked = probe && ds18b20_trigger_temperature_conversion(probe) == ESP_OK;
        vTaskDelay(pdMS_TO_TICKS(1000));
        // The library checks the CRC of the answer
        if (asked && ds18b20_get_temperature(probe, &celsius) == ESP_OK) temperature.set(celsius);
    }
}

// Ultrasonic sensor with serial output (A02YYUW type): 9600 baud, it sends by itself
void distance_task(void*) {
    uart_config_t config = {};
    config.baud_rate = 9600;
    config.data_bits = UART_DATA_8_BITS;
    config.parity = UART_PARITY_DISABLE;
    config.stop_bits = UART_STOP_BITS_1;
    config.source_clk = UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_1, 256, 0, 0, nullptr, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_1, &config));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_1, UART_PIN_NO_CHANGE, channels.pin[P_LEVEL], UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    DistanceReader reader;
    while (true) {
        uint8_t byte;
        if (uart_read_bytes(UART_NUM_1, &byte, 1, pdMS_TO_TICKS(1000)) == 1 && reader.feed(byte)) distance.set(reader.centimetres());
    }
}

void start_sensors() {
    start_adc();
    for (Part part : {P_FLOAT, P_MAINS, P_HIGH}) start_input(part);
    start_flow();
    if (channels.has(P_TEMP)) xTaskCreatePinnedToCore(temperature_task, "temperature", 3072, nullptr, 3, nullptr, 0);
    if (channels.has(P_LEVEL)) xTaskCreatePinnedToCore(distance_task, "distance", 3072, nullptr, 3, nullptr, 0);
}

void read_sensors(Inputs& in) {
    static int64_t next = 0;
    static Sample ph, ec, battery;
    if (esp_timer_get_time() >= next) {
        next = esp_timer_get_time() + 90'000;
        ph = read_adc(P_PH);
        ec = read_adc(P_EC);
        battery = read_adc(P_BATTERY);
        battery.value *= CONFIG_SFMS_BATTERY_DIVIDER_PERMILLE / 1000.0 / 1000.0;
    }
    in = {closed(P_FLOAT), flowing(), closed(P_MAINS), battery, ph, ec, temperature.get(), distance.get(), closed(P_HIGH)};
}
#else
// ---- test build: inputs from the console ----
portMUX_TYPE bench_lock = portMUX_INITIALIZER_UNLOCKED;
Inputs bench = {true, true, true, {true, 13.4}, {true, 1677}, {true, 870}, {true, 25}, {true, 15}, true};

void start_sensors() { ESP_LOGW(TAG, "TEST BUILD: the inputs are not real. Do not connect a pump."); }
void read_sensors(Inputs& in) {
    taskENTER_CRITICAL(&bench_lock);
    in = bench;
    taskEXIT_CRITICAL(&bench_lock);
}
#endif

class HydroBoard : public Board {
public:
    const char* name() const override { return "hydro"; }

    sfms::BaseNode& make(const sfms::Start& start) override {
        static HydroNode made(start);
        node_ = &made;
        return made;
    }

    void start() override {
        channels = node_->config().channels;
        start_outputs();
        start_sensors();
    }

    void step(uint32_t dt_ms) override {
        static Inputs inputs;
        read_sensors(inputs);
        node_->tick(dt_ms, inputs);
    }

    // A dosing output also has its own timer, which ends the pulse even when the control loop is late
    void write() override {
        const Outputs outputs = node_->outputs();
        static bool running = false;
        set_pin(P_CIRCULATION, outputs.circulation);
        set_pin(P_TOPUP, outputs.topup);
        if (outputs.circulation != running) {
            running = outputs.circulation;
            ESP_LOGI(TAG, "circulation %s", running ? "ON" : "OFF");
        }
        if (outputs.dose == active) return;
        esp_timer_stop(pulse_timer);  // an error only means that it was not running
        doses_off();
        active = outputs.dose;
        if (active == NO_DOSE) return;
        const uint32_t limit = MAX_PULSE_SEC * 1000;
        const uint32_t ms = outputs.dose_left_ms < limit ? outputs.dose_left_ms : limit;
        if (esp_timer_start_once(pulse_timer, (ms + 50) * 1000ULL) == ESP_OK) set_pin(static_cast<Part>(P_PH_UP + static_cast<int>(active)), true);
    }

    void all_off() override {
        doses_off();
        set_pin(P_CIRCULATION, false);
        set_pin(P_TOPUP, false);
    }

    bool pins_moved() const override { return !(node_->config().channels == channels); }

#if CONFIG_SFMS_BENCH
    const char* input_help() const override { return "input water|flow|mains|room 0|1, or input battery_v|ph_mv|ec_mv|temp_c|distance_cm <number>|none"; }
    bool input(const char* name, const char* value) override {
        const struct { const char* name; bool Inputs::*flag; } flags[] = {{"water", &Inputs::water}, {"flow", &Inputs::flow}, {"mains", &Inputs::mains}, {"room", &Inputs::room}};
        const struct { const char* name; Sample Inputs::*sample; } samples[] = {
            {"battery_v", &Inputs::battery_v}, {"ph_mv", &Inputs::ph_mv}, {"ec_mv", &Inputs::ec_mv}, {"temp_c", &Inputs::temp_c}, {"distance_cm", &Inputs::distance_cm}};
        const double number = atof(value);
        bool found = false;
        taskENTER_CRITICAL(&bench_lock);
        for (const auto& item : flags)
            if (!strcmp(item.name, name)) bench.*item.flag = number != 0, found = true;
        for (const auto& item : samples)
            if (!strcmp(item.name, name)) bench.*item.sample = {strcmp(value, "none") != 0, number}, found = true;
        taskEXIT_CRITICAL(&bench_lock);
        return found;
    }
#endif

private:
    HydroNode* node_ = nullptr;
};

}  // namespace

extern "C" void app_main() {
    static HydroBoard board;
    run_node(board);
}
