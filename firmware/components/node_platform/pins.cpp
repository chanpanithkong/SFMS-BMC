#include "pins.h"

#include "driver/gpio.h"
#include "esp_err.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "sdkconfig.h"
#include "soc/gpio_reg.h"
#include "soc/timer_group_reg.h"

namespace {
#if CONFIG_SFMS_OUTPUT_ACTIVE_LOW
constexpr int ON = 0;
#else
constexpr int ON = 1;
#endif
uint64_t outputs = 0, levels = 0;  // started pins, and the level each one should have
}  // namespace

void pins::start_output(int pin) {
    const gpio_num_t number = static_cast<gpio_num_t>(pin);
    gpio_set_level(number, !ON);  // the level comes before the direction, so there is no ON pulse
    gpio_config_t config = {};
    config.pin_bit_mask = 1ULL << pin;
    config.mode = GPIO_MODE_OUTPUT;
    ESP_ERROR_CHECK(gpio_config(&config));
    outputs |= 1ULL << pin;
    set(pin, false);
}

void pins::set(int pin, bool on) {
    if (pin < 0) return;
    const bool high = on == (ON == 1);
    gpio_set_level(static_cast<gpio_num_t>(pin), high);
    levels = high ? levels | 1ULL << pin : levels & ~(1ULL << pin);
}

bool pins::outputs_work() {
#if CONFIG_SFMS_BENCH
    return true;  // the emulator has no pins
#else
    const uint64_t enabled = REG_READ(GPIO_ENABLE_REG) | static_cast<uint64_t>(REG_READ(GPIO_ENABLE1_REG)) << 32;
    const uint64_t level = REG_READ(GPIO_OUT_REG) | static_cast<uint64_t>(REG_READ(GPIO_OUT1_REG)) << 32;
    return (enabled & outputs) == outputs && ((level ^ levels) & outputs) == 0;
#endif
}

void pins::release(int pin) {
    set(pin, false);
    outputs &= ~(1ULL << pin);
    gpio_set_direction(static_cast<gpio_num_t>(pin), GPIO_MODE_INPUT);
}

void pins::start_input(int pin) {
    gpio_config_t config = {};
    config.pin_bit_mask = 1ULL << pin;
    config.mode = GPIO_MODE_INPUT;
    config.pull_up_en = pin < 34 ? GPIO_PULLUP_ENABLE : GPIO_PULLUP_DISABLE;
    ESP_ERROR_CHECK(gpio_config(&config));
    if (pin >= 34) ESP_LOGW("pins", "GPIO%d has no internal pull-up: fit 10 kOhm to 3.3 V", pin);
}

bool pins::closed(int pin) { return gpio_get_level(static_cast<gpio_num_t>(pin)) == 0; }

#if CONFIG_SFMS_STATUS_LED >= 0
void pins::status_led(bool on) {
    static bool started = false;
    const gpio_num_t pin = static_cast<gpio_num_t>(CONFIG_SFMS_STATUS_LED);
    if (!started) gpio_set_direction(pin, GPIO_MODE_OUTPUT);
    started = true;
    gpio_set_level(pin, on);
}
#else
void pins::status_led(bool) {}
#endif

void IRAM_ATTR pins::release_outputs() {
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
    pins::release_outputs();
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

