#include "sensors.h"

#include <atomic>
#include <cmath>
#include <cstdlib>
#include <cstring>

#include "air_sensor.h"
#include "driver/i2c_master.h"
#include "ds18b20.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "onewire_bus.h"
#include "onewire_device.h"
#include "slow_value.h"

using namespace poultry;

namespace {

const char* TAG = "sensors";

#if !CONFIG_SFMS_BENCH
// 5 s, so that a lost air sensor starts the fan within 70 s (FR-POULTRY-07)
constexpr int64_t LOST_AFTER = 5'000'000;
SlowValue temperature{LOST_AFTER}, humidity{LOST_AFTER};

// ---- air: SHT31 or BME280 on I2C, found by its address ----
class AirSensor {
public:
    void start() {
        i2c_master_bus_config_t config = {};
        config.i2c_port = I2C_NUM_0;
        config.sda_io_num = GPIO_NUM_21;
        config.scl_io_num = GPIO_NUM_22;
        config.clk_source = I2C_CLK_SRC_DEFAULT;
        config.glitch_ignore_cnt = 7;
        config.flags.enable_internal_pullup = true;  // the sensor board has the real ones
        ESP_ERROR_CHECK(i2c_new_master_bus(&config, &bus_));
    }

    AirValue read() {
        if (!device_ && !find()) return {};
        const AirValue value = bosch_ ? read_bme280() : read_sht31();
        failed_ = value.ok ? 0 : failed_ + 1;
        // After a disturbance the sensor may need its set-up again, or another one was connected
        if (failed_ >= 2) forget();
        return value;
    }

private:
    bool add(uint16_t address) {
        i2c_device_config_t config = {};
        config.dev_addr_length = I2C_ADDR_BIT_LEN_7;
        config.device_address = address;
        config.scl_speed_hz = 50000;  // slow, for a cable of some metres
        if (i2c_master_bus_add_device(bus_, &config, &device_) != ESP_OK) device_ = nullptr;
        return device_ != nullptr;
    }

    void forget() {
        if (device_) i2c_master_bus_rm_device(device_);
        device_ = nullptr;
        failed_ = 0;
        i2c_master_bus_reset(bus_);
    }

    bool find() {
        for (uint16_t address : {0x44, 0x45, 0x76, 0x77}) {
            if (i2c_master_probe(bus_, address, 50) != ESP_OK || !add(address)) continue;
            bosch_ = address >= 0x76;
            if (!bosch_ || start_bme280()) {
                ESP_LOGI(TAG, "air sensor %s at address %02x", bosch_ ? "BME280" : "SHT31", address);
                return true;
            }
            forget();
        }
        return false;
    }

    bool registers(uint8_t first, uint8_t* data, size_t length) { return i2c_master_transmit_receive(device_, &first, 1, data, length, 100) == ESP_OK; }
    bool write(uint8_t first, uint8_t second) {
        const uint8_t bytes[] = {first, second};
        return i2c_master_transmit(device_, bytes, sizeof bytes, 100) == ESP_OK;
    }

    AirValue read_sht31() {
        uint8_t raw[6];
        if (!write(0x24, 0x00)) return {};  // one measurement, high precision
        vTaskDelay(pdMS_TO_TICKS(20));
        return i2c_master_receive(device_, raw, sizeof raw, 100) == ESP_OK ? sht31_value(raw) : AirValue{};
    }

    bool start_bme280() {
        uint8_t id = 0, low[26], high[7];
        if (!registers(0xD0, &id, 1) || id != 0x60) {  // 0x58 is a BMP280, which has no humidity
            ESP_LOGE(TAG, "the sensor has the type %02x, not BME280 (60)", id);
            return false;
        }
        return registers(0x88, low, sizeof low) && registers(0xE1, high, sizeof high) && bme280_.calibrate(low, high);
    }

    AirValue read_bme280() {
        uint8_t raw[8];
        // Humidity once, then temperature once without pressure: one measurement and back to sleep, so it stays cool
        if (!write(0xF2, 0x01) || !write(0xF4, 0x21)) return {};
        vTaskDelay(pdMS_TO_TICKS(20));
        return registers(0xF7, raw, sizeof raw) ? bme280_.value(raw) : AirValue{};
    }

    i2c_master_bus_handle_t bus_ = nullptr;
    i2c_master_dev_handle_t device_ = nullptr;
    Bme280 bme280_;
    bool bosch_ = false;
    int failed_ = 0;
};

void air_task(void*) {
    static AirSensor sensor;
    sensor.start();
    while (true) {
        const AirValue value = sensor.read();
        if (value.ok) {
            temperature.set(value.temperature);
            humidity.set(value.humidity);
        }
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}

// ---- DS18B20 probes, all on one cable ----
struct FoundProbe {
    uint64_t rom = 0;
    ds18b20_device_handle_t device = nullptr;
    SlowValue value{LOST_AFTER};
};
FoundProbe probes[MAX_PROBES];
std::atomic<int> probe_count{0};  // raised after the entry is complete
int probe_pin;

void find_probes(onewire_bus_handle_t bus) {
    onewire_device_iter_handle_t search = nullptr;
    if (onewire_new_device_iter(bus, &search) != ESP_OK) return;
    onewire_device_t found;
    while (probe_count < MAX_PROBES && onewire_device_iter_get_next(search, &found) == ESP_OK) {
        const uint64_t rom = __builtin_bswap64(found.address);  // the family code comes first in the text
        bool known = false;
        for (int i = 0; i < probe_count; i++) known |= probes[i].rom == rom;
        FoundProbe& next = probes[probe_count];
        ds18b20_config_t options = {};
        if (known || ds18b20_new_device_from_enumeration(&found, &options, &next.device) != ESP_OK) continue;
        next.rom = rom;
        probe_count++;
        ESP_LOGI(TAG, "probe %s", rom_text(rom).c_str());
    }
    onewire_del_device_iter(search);
}

void probe_task(void*) {
    onewire_bus_handle_t bus = nullptr;
    onewire_bus_config_t config = {};
    config.bus_gpio_num = probe_pin;
    onewire_bus_rmt_config_t rmt = {.max_rx_bytes = 10};
    ESP_ERROR_CHECK(onewire_new_bus_rmt(&config, &rmt, &bus));
    for (uint32_t round = 0;; round++) {
        if (round % 8 == 0) find_probes(bus);
        bool asked[MAX_PROBES] = {};
        for (int i = 0; i < probe_count; i++) asked[i] = ds18b20_trigger_temperature_conversion(probes[i].device) == ESP_OK;
        vTaskDelay(pdMS_TO_TICKS(1000));
        for (int i = 0; i < probe_count; i++) {
            float celsius = 0;
            // The library checks the CRC. 85 is the value after power-on, before any measurement (FR-POULTRY-03).
            if (asked[i] && ds18b20_get_temperature(probes[i].device, &celsius) == ESP_OK && celsius != 85) probes[i].value.set(celsius);
        }
    }
}
#else
// ---- test build: inputs from the console ----
portMUX_TYPE bench_lock = portMUX_INITIALIZER_UNLOCKED;
Sample bench[METRIC_COUNT] = {{true, 29}, {true, 70}, {true, 32}, {true, 27}};
const char* const BENCH_NAMES[METRIC_COUNT] = {"air", "humidity", "brooder", "water"};
constexpr uint64_t BENCH_ROMS[2] = {0x28ff64a1b2c30401, 0x28ff64a1b2c30402};
#endif

}  // namespace

#if CONFIG_SFMS_BENCH
void sensors::start(const Config&) { ESP_LOGW(TAG, "TEST BUILD: the temperatures are not real. Do not connect a heat lamp."); }

void sensors::read(Inputs& in) {
    taskENTER_CRITICAL(&bench_lock);
    in.temperature = bench[M_AIR];
    in.humidity = bench[M_HUMIDITY];
    in.probe_count = 2;
    for (int i = 0; i < 2; i++) in.probes[i] = {BENCH_ROMS[i], bench[M_BROODER + i]};
    taskEXIT_CRITICAL(&bench_lock);
}

bool sensors::bench_input(const char* name, const char* value) {
    for (int m = 0; m < METRIC_COUNT; m++) {
        if (strcmp(name, BENCH_NAMES[m])) continue;
        const Sample sample = {strcmp(value, "none") != 0, atof(value)};
        taskENTER_CRITICAL(&bench_lock);
        bench[m] = sample;
        taskEXIT_CRITICAL(&bench_lock);
        return true;
    }
    return false;
}
#else
void sensors::start(const Config& config) {
    if (config.measured[M_AIR] || config.measured[M_HUMIDITY]) xTaskCreatePinnedToCore(air_task, "air", 4096, nullptr, 3, nullptr, 0);
    probe_pin = config.probe_pin;
    if (probe_pin >= 0) xTaskCreatePinnedToCore(probe_task, "probes", 4096, nullptr, 3, nullptr, 0);
}

void sensors::read(Inputs& in) {
    in.temperature = temperature.get();
    in.humidity = humidity.get();
    in.probe_count = probe_count;
    for (int i = 0; i < in.probe_count; i++) in.probes[i] = {probes[i].rom, probes[i].value.get()};
}
#endif
