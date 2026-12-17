// Raw values of the two air sensors (FR-POULTRY-01), without the I2C driver
#pragma once

#include <cstdint>

namespace poultry {

struct AirValue {
    bool ok = false;
    double temperature = 0, humidity = 0;
};

// Six bytes: temperature, CRC, humidity, CRC
AirValue sht31_value(const uint8_t raw[6]);

class Bme280 {
public:
    // Registers 0x88 to 0xA1 and 0xE1 to 0xE7. Returns false when they are empty.
    bool calibrate(const uint8_t low[26], const uint8_t high[7]);
    AirValue value(const uint8_t raw[8]) const;  // registers 0xF7 to 0xFE

private:
    uint16_t t1_ = 0;
    int16_t t2_ = 0, t3_ = 0, h2_ = 0, h4_ = 0, h5_ = 0;
    uint8_t h1_ = 0, h3_ = 0;
    int8_t h6_ = 0;
};

}  // namespace poultry
