// ESP32 firmware of the poultry node: its relays. The rules are in components/poultry_core, the sensors in sensors.cpp.
#include "app.h"
#include "esp_log.h"
#include "pins.h"
#include "poultry_core.h"
#include "sensors.h"

using namespace poultry;

namespace {

class PoultryBoard : public Board {
public:
    const char* name() const override { return "poultry"; }

    sfms::BaseNode& make(const sfms::Start& start) override {
        static PoultryNode made(start);
        node_ = &made;
        return made;
    }

    void start() override {
        used_ = node_->config();
        for (int8_t pin : used_.pin)
            if (pin >= 0) pins::start_output(pin);
        sensors::start(used_);
    }

    void step(uint32_t dt_ms) override {
        static Inputs inputs;
        sensors::read(inputs);
        node_->tick(dt_ms, inputs);
    }

    void write() override {
        int on = 0;
        for (int o = 0; o < OUTPUT_COUNT; o++) {
            const bool state = node_->on(static_cast<Output>(o));
            pins::set(used_.pin[o], state);
            on |= state << o;
        }
        if (on == last_on_) return;
        ESP_LOGI("poultry", "fan %s, heat lamp %s, lights %s", on & 1 ? "ON" : "OFF", on & 2 ? "ON" : "OFF", on & 4 ? "ON" : "OFF");
        last_on_ = on;
    }

    void all_off() override {
        for (int8_t pin : used_.pin) pins::set(pin, false);
    }

    bool pins_moved() const override { return !node_->config().same_pins(used_); }

#if CONFIG_SFMS_BENCH
    const char* input_help() const override { return "input air|humidity|brooder|water <number>|none"; }
    bool input(const char* name, const char* value) override { return sensors::bench_input(name, value); }
#endif

private:
    PoultryNode* node_ = nullptr;
    Config used_;  // the configuration at the start: its pins are in use
    int last_on_ = 0;
};

}  // namespace

extern "C" void app_main() {
    static PoultryBoard board;
    run_node(board);
}
