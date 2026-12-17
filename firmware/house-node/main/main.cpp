// ESP32 firmware of the house node: its relays and push-buttons. The rules are in components/house_core.
#include <atomic>
#include <cstdio>
#include <cstdlib>

#include "app.h"
#include "esp_log.h"
#include "house_core.h"
#include "pins.h"

namespace {

#if CONFIG_SFMS_BENCH
std::atomic<uint32_t> bench_low{0}, bench_high{0};  // contacts closed from the console, GPIO 0 to 31 and 32 to 39
#endif

class HouseBoard : public Board {
public:
    const char* name() const override { return "house"; }

    sfms::BaseNode& make(const sfms::Start& start) override {
        static house::HouseNode made(start);
        node_ = &made;
        return made;
    }

    void start() override {
#if CONFIG_SFMS_BENCH
        ESP_LOGW("house", "TEST BUILD: the push-buttons are not real. Do not connect an appliance.");
#endif
        use_pins();
    }

    void step(uint32_t dt_ms) override {
        uint64_t closed = 0;
#if CONFIG_SFMS_BENCH
        closed = static_cast<uint64_t>(bench_high) << 32 | bench_low;
#else
        for (int pin = 0; pin < 40; pin++)
            if (inputs_ >> pin & 1 && pins::closed(pin)) closed |= 1ULL << pin;
#endif
        node_->tick(dt_ms, closed);
    }

    void write() override {
        use_pins();  // a new configuration can add, move and remove outputs without a restart
        const uint64_t on = node_->on_pins();
        for (int pin = 0; pin < 40; pin++)
            if (outputs_ >> pin & 1) pins::set(pin, on >> pin & 1);
        if (on == last_on_) return;
        ESP_LOGI("house", "outputs ON: %02x%08x", static_cast<unsigned>(on >> 32), static_cast<unsigned>(on));
        last_on_ = on;
    }

    void all_off() override {
        for (int pin = 0; pin < 40; pin++)
            if (outputs_ >> pin & 1) pins::set(pin, false);
    }

#if CONFIG_SFMS_BENCH
    const char* input_help() const override { return "input gpioN 0|1, where 1 is a pressed push-button"; }
    bool input(const char* name, const char* value) override {
        int pin = -1;
        if (sscanf(name, "gpio%2d", &pin) != 1 || pin < 0 || pin > 39) return false;
        std::atomic<uint32_t>& word = pin < 32 ? bench_low : bench_high;
        const uint32_t bit = 1u << pin % 32;
        if (atoi(value)) word |= bit;
        else word &= ~bit;
        return true;
    }
#endif

private:
    void use_pins() {
        uint64_t outputs = 0, inputs = 0;
        for (const house::OutputSpec& spec : node_->config().outputs) {
            outputs |= 1ULL << spec.pin;
            if (spec.button >= 0) inputs |= 1ULL << spec.button;
        }
        if (outputs == outputs_ && inputs == inputs_) return;
        for (int pin = 0; pin < 40; pin++)
            if ((outputs_ & ~outputs) >> pin & 1) pins::release(pin);
        for (int pin = 0; pin < 40; pin++) {
            if ((inputs & ~inputs_) >> pin & 1) pins::start_input(pin);
            if ((outputs & ~outputs_) >> pin & 1) pins::start_output(pin);
        }
        outputs_ = outputs;
        inputs_ = inputs;
    }

    house::HouseNode* node_ = nullptr;
    uint64_t outputs_ = 0, inputs_ = 0, last_on_ = 0;
};

}  // namespace

extern "C" void app_main() {
    static HouseBoard board;
    run_node(board);
}
