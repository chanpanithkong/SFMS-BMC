// Helpers for JSON values, used by the *_core components only
#pragma once

#include <cstdint>
#include <string>

#include "cJSON.h"

namespace sfms {

constexpr int32_t SECOND = 1000, MINUTE = 60 * SECOND;

inline int seconds(int32_t ms) { return (ms + 999) / 1000; }  // rounded up: 0 only when the time is over
inline int32_t sub(int32_t value, uint32_t dt) { return value > static_cast<int32_t>(dt) ? value - static_cast<int32_t>(dt) : 0; }
double rounded(double value, double scale);

void add_number(cJSON* object, const char* key, double value);      // null when not a number
void add_text(cJSON* object, const char* key, const char* value);   // null when missing
std::string take(cJSON* object);                                    // prints and deletes the object
const char* text_of(const cJSON* object, const char* key);          // "" when it is not a text

// Pins that are free, stay OFF at boot and are not used by the flash or the serial port (IF-HW-01, C-06).
// OUTPUT is also for data lines that the node drives itself, such as 1-Wire.
enum class Pin { ANALOG, INPUT, OUTPUT };
// Accepts only `gpioN`. Expander (`expN`) and external ADC (`adcN`) channels are not supported. `used` collects the
// pins; a second use is refused.
bool parse_pin(const cJSON* item, Pin kind, uint64_t& used, int8_t& pin);
std::string pin_name(int pin);

int64_t days_from_civil(int year, int month, int day);

// Each reader leaves the value alone when the key is missing and clears `good` when it is wrong.
struct Reader {
    const cJSON* object;
    bool good = true;

    void number(const char* key, double& value, double low, double high);
    void integer(const char* key, int& value, int low, int high);
    void optional_integer(const char* key, int& value, int low, int high);  // null is 0
    void boolean(const char* key, bool& value);
    void clock(const char* key, int& minutes);  // "HH:MM"
};
std::string clock_text(int minutes);

}  // namespace sfms
