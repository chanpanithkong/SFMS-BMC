// A value that its own task writes and the control loop reads
#pragma once

#include <atomic>
#include <cstdint>

#include "esp_timer.h"
#include "node_core.h"

class SlowValue {
public:
    explicit SlowValue(int64_t lost_after_us) : lost_after_us_(lost_after_us) {}
    void set(float value) {
        value_ = value;
        read_at_ = esp_timer_get_time();
    }
    // Without a new value for some seconds the sensor counts as not answering
    sfms::Sample get() const { return {esp_timer_get_time() - read_at_ < lost_after_us_, value_}; }

private:
    const int64_t lost_after_us_;
    std::atomic<float> value_{0};
    std::atomic<int64_t> read_at_{INT64_MIN / 2};
};
