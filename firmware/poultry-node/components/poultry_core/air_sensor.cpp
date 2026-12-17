#include "air_sensor.h"

#include <algorithm>

namespace poultry {

namespace {

// CRC-8 with polynomial 0x31 and start value 0xFF
bool checked(const uint8_t* word) {
    uint8_t crc = 0xFF;
    for (int i = 0; i < 2; i++) {
        crc ^= word[i];
        for (int bit = 0; bit < 8; bit++) crc = static_cast<uint8_t>(crc & 0x80 ? crc << 1 ^ 0x31 : crc << 1);
    }
    return crc == word[2];
}

}  // namespace

AirValue sht31_value(const uint8_t raw[6]) {
    if (!checked(raw) || !checked(raw + 3)) return {};
    return {true, -45 + 175 * (raw[0] << 8 | raw[1]) / 65535.0, 100 * (raw[3] << 8 | raw[4]) / 65535.0};
}

bool Bme280::calibrate(const uint8_t low[26], const uint8_t high[7]) {
    t1_ = static_cast<uint16_t>(low[1] << 8 | low[0]);
    t2_ = static_cast<int16_t>(low[3] << 8 | low[2]);
    t3_ = static_cast<int16_t>(low[5] << 8 | low[4]);
    h1_ = low[25];
    h2_ = static_cast<int16_t>(high[1] << 8 | high[0]);
    h3_ = high[2];
    // Two values of 12 bits with a sign share the middle byte
    h4_ = static_cast<int16_t>(static_cast<int8_t>(high[3]) * 16 | (high[4] & 0x0F));
    h5_ = static_cast<int16_t>(static_cast<int8_t>(high[5]) * 16 | high[4] >> 4);
    h6_ = static_cast<int8_t>(high[6]);
    return t1_ != 0 && t1_ != 0xFFFF && h2_ != 0 && h2_ != -1;
}

// Formulas of the BME280 data sheet, section 8.1
AirValue Bme280::value(const uint8_t raw[8]) const {
    const int32_t t = raw[3] << 12 | raw[4] << 4 | raw[5] >> 4, h = raw[6] << 8 | raw[7];
    if (t == 0x80000 || h == 0x8000) return {};  // not measured since the sensor started
    const double a = (t / 16384.0 - t1_ / 1024.0) * t2_, b = t / 131072.0 - t1_ / 8192.0, fine = a + b * b * t3_;
    const double x = fine - 76800;
    double humidity = (h - (h4_ * 64.0 + h5_ / 16384.0 * x)) * (h2_ / 65536.0 * (1 + h6_ / 67108864.0 * x * (1 + h3_ / 67108864.0 * x)));
    humidity *= 1 - h1_ * humidity / 524288.0;
    return {true, fine / 5120, std::min(100.0, std::max(0.0, humidity))};
}

}  // namespace poultry
