#include "hal.h"

#include <atomic>
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "driver/gpio.h"
#include "driver/pulse_cnt.h"
#include "driver/uart.h"
#include "ds18b20.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "onewire_bus.h"
#include "soc/gpio_reg.h"
#include "soc/timer_group_reg.h"

using namespace hydro;

namespace {

const char* TAG = "hal";
Channels channels;

// ---- outputs ----
#if CONFIG_SFMS_OUTPUT_ACTIVE_LOW
constexpr int ON = 0;
#else
constexpr int ON = 1;
#endif
esp_timer_handle_t pulse_timer;
Dose active = NO_DOSE;

void set_pin(Part part, bool on) {
    if (channels.has(part)) gpio_set_level(static_cast<gpio_num_t>(channels.pin[part]), on ? ON : !ON);
}

void doses_off(void* = nullptr) {
    for (int part = P_PH_UP; part <= P_NUTRIENT_B; part++) set_pin(static_cast<Part>(part), false);
}

void start_outputs() {
    for (int part = P_CIRCULATION; part <= P_NUTRIENT_B; part++) {
        if (channels.pin[part] < 0) continue;
        const gpio_num_t pin = static_cast<gpio_num_t>(channels.pin[part]);
        gpio_set_level(pin, !ON);  // the level comes before the direction, so there is no ON pulse
        gpio_config_t config = {};
        config.pin_bit_mask = 1ULL << pin;
        config.mode = GPIO_MODE_OUTPUT;
        ESP_ERROR_CHECK(gpio_config(&config));
        gpio_set_level(pin, !ON);
    }
    esp_timer_create_args_t args = {};
    args.callback = doses_off;
    args.name = "pulse";
    ESP_ERROR_CHECK(esp_timer_create(&args, &pulse_timer));
}

// ---- slow sensors, read by their own task ----
struct Slow {
    std::atomic<float> value{0};
    std::atomic<int64_t> read_at{INT64_MIN / 2};

    void set(float v) {
        value = v;
        read_at = esp_timer_get_time();
    }
    Sample get() const { return {esp_timer_get_time() - read_at < 10'000'000, value}; }  // no new value for 10 s: not answering
};
Slow temperature, distance;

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
    if (!channels.has(part)) return;
    const gpio_num_t pin = static_cast<gpio_num_t>(channels.pin[part]);
    gpio_config_t config = {};
    config.pin_bit_mask = 1ULL << pin;
    config.mode = GPIO_MODE_INPUT;
    config.pull_up_en = pin < 34 ? GPIO_PULLUP_ENABLE : GPIO_PULLUP_DISABLE;
    ESP_ERROR_CHECK(gpio_config(&config));
    if (pin >= 34) ESP_LOGW(TAG, "GPIO%d has no internal pull-up: fit 10 kOhm to 3.3 V", pin);
}
// All contacts connect to GND, so a cut cable reads "no water", "no flow" and "no mains"
bool closed(Part part) { return channels.has(part) && gpio_get_level(static_cast<gpio_num_t>(channels.pin[part])) == 0; }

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
    for (Part part : {P_FLOAT, P_MAINS}) start_input(part);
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
    in = {closed(P_FLOAT), flowing(), closed(P_MAINS), battery, ph, ec, temperature.get(), distance.get()};
}
#else
// ---- test build: inputs from the console ----
portMUX_TYPE bench_lock = portMUX_INITIALIZER_UNLOCKED;
Inputs bench = {true, true, true, {true, 13.4}, {true, 1677}, {true, 870}, {true, 25}, {true, 15}};

void start_sensors() { ESP_LOGW(TAG, "TEST BUILD: the inputs are not real. Do not connect a pump."); }
void read_sensors(Inputs& in) {
    taskENTER_CRITICAL(&bench_lock);
    in = bench;
    taskEXIT_CRITICAL(&bench_lock);
}
#endif

}  // namespace

#if CONFIG_SFMS_BENCH
bool hal::bench_input(const char* name, const char* value) {
    const struct { const char* name; bool Inputs::*flag; } flags[] = {{"water", &Inputs::water}, {"flow", &Inputs::flow}, {"mains", &Inputs::mains}};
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

void IRAM_ATTR hal::release_outputs() {
    // Plain register writes: this also runs in the crash handler
    REG_WRITE(GPIO_ENABLE_W1TC_REG, 0x0EEF6010);  // GPIO 4, 13, 14, 16 to 19, 21 to 23, 25 to 27
    REG_WRITE(GPIO_ENABLE1_W1TC_REG, 0x3);        // GPIO 32, 33
}

// The linker sends every crash and watchdog reset through this function; see CMakeLists.txt
extern "C" void __real_esp_panic_handler(void* info);
extern "C" void IRAM_ATTR __wrap_esp_panic_handler(void* info) {
#if CONFIG_SFMS_BENCH
    const unsigned before = REG_READ(GPIO_ENABLE_REG);
#endif
    hal::release_outputs();
#if CONFIG_SFMS_BENCH
    esp_rom_printf("output pins enabled before %08x, after %08x\n", before, REG_READ(GPIO_ENABLE_REG));
#endif
    __real_esp_panic_handler(info);
}

// ESP-IDF restarts only the processors, so a timer interrupt can stay pending. In the emulator the next start then
// crashed before it had a handler for it, again and again. Every crash, watchdog and normal restart passes here.
extern "C" void __real_esp_restart_noos();
extern "C" void IRAM_ATTR __wrap_esp_restart_noos() {
    REG_WRITE(TIMG_INT_ENA_TIMERS_REG(0), 0);
    REG_WRITE(TIMG_INT_CLR_TIMERS_REG(0), TIMG_LACT_INT_CLR);
    __real_esp_restart_noos();
}

void hal::start(const Channels& stored) {
    channels = stored;
    start_outputs();
    start_sensors();
}

void hal::read(Inputs& inputs) { read_sensors(inputs); }

void hal::write(const Outputs& outputs) {
    static bool running = false;
    set_pin(P_CIRCULATION, outputs.circulation);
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

void hal::all_off() {
    doses_off();
    set_pin(P_CIRCULATION, false);
}
