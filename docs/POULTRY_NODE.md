# Poultry node: wiring and commissioning

One ESP32 controls the exhaust fan, the heat lamp and the lights of one coop. Build, login and the status LED are in [NODE_FIRMWARE.md](NODE_FIRMWARE.md).

> **Danger: mains voltage and fire.** A qualified electrician does and checks this wiring (C-08). Hang the heat lamp on a chain with a guard, away from litter, and never only on its cable. The app and maintenance mode do not isolate power: use the manual isolator.

> **This is not the only protection.** A node, a relay or a fan can fail. Keep a thermostat or a person as a second protection for the birds, and fit a thermal cut-out to the heat lamp: a relay that is stuck ON cannot be switched OFF by any software.

## 1. Parts

| Part | Requirement |
| --- | --- |
| Controller | ESP32 board with 4 MB flash, such as ESP32-DevKitC with a WROOM-32 module, in an IP65 box (IF-HW-04) |
| Air sensor | SHT31 or BME280 on I2C. The node finds the type by itself. A BMP280 looks the same but has no humidity, so it is refused. |
| Brooder and water probe | Two DS18B20, waterproof, on one cable |
| Outputs | Relay modules or contactors rated for the load, with an RC snubber or varistor at the fan (IF-HW-05) |

## 2. Wiring

| GPIO | Signal | Connect |
| --- | --- | --- |
| 21, 22 | SDA, SCL of the air sensor | 3.3 V supply. These two pins are fixed. Keep the cable short, at most 1 to 2 m. |
| 4 | Data of both DS18B20 | 4.7 kΩ to 3.3 V |
| 23 | Exhaust fan | Relay input. **10 kΩ to GND.** |
| 25 | Heat lamp | Relay input. **10 kΩ to GND.** |
| 26 | Lights | Relay input. **10 kΩ to GND.** |

- The 10 kΩ resistors keep every output OFF while the ESP32 is off, starting or in reset (IF-HW-01). For relay boards that switch ON at 0 V, choose `SFMS_OUTPUT_ACTIVE_LOW` and fit the resistors to 3.3 V.
- Pins can be changed on the Devices page, except 21 and 22. Both DS18B20 must have the same pin. The node checks and stores the new pins, then restarts.
- Put the air sensor at the height of the birds, not in the sun and not in the air of the fan or the lamp.

## 3. Commissioning

| # | Check | Expected |
| --- | --- | --- |
| 1 | Watchdog test on the bare board ([NODE_FIRMWARE.md](NODE_FIRMWARE.md), section 5) | Outputs OFF within 10 s |
| 2 | Before loads are connected, switch the power ON and OFF 20 times and measure each output | No ON pulse longer than 10 ms |
| 3 | **Choose the brooder probe and the water probe** in the coop settings. Warm one in your hand to see which is which. | The right value moves. Do not leave the choice on automatic. |
| 4 | Compare the probes at 25 °C and 35 °C, and the air sensor, with a good thermometer | Within 1 °C, and 5 % humidity |
| 5 | Set the fan limit just below the air temperature | The fan starts within 10 s |
| 6 | Unplug the air sensor | The fan starts within 70 s; critical alert |
| 7 | Connect the heat lamp. Warm the brooder probe above the target, then cool it | OFF at target + 1 °C, ON at target - 1 °C |
| 8 | Unplug the brooder probe while the lamp is ON | The lamp goes OFF within 10 s; the fan rule goes on |
| 9 | Switch the Pi OFF, then remove the power of the node for a moment | The fan rule works within 30 s. The lights wait for the clock and the LED blinks fast. |
| 10 | Watch the lights for a day | They switch at the set times |
| 11 | Restore the real limits and watch the first day and night | |

## 4. What the node does in trouble

| Situation | Behaviour |
| --- | --- |
| No Wi-Fi, Pi or broker | Fan, heat lamp and lights go on. The last 200 records are kept and sent later. |
| Air sensor lost for 60 s | Fan ON (can be changed in the settings); the heat lamp and the lights go on |
| Brooder probe lost, or above 38 °C, or the coop is too hot | Heat lamp OFF. A manual ON is refused and does not come back afterwards. |
| Broken brooder probe replaced | The heat lamp stays OFF until an admin chooses the new probe. The node never lets the water probe take over this job by itself. |
| Restart or power cut | The fan and lamp rules start again after about 5 s with the stored limits. Manual overrides end. |
| Clock not set after a restart | Lights OFF and fast blinking until the time arrives. The brooding programme keeps its last temperature. |
| Settings cannot be read | Default limits: fan 32/30 °C, lamp 32 °C |
| Control program hangs | The watchdog restarts the chip after 5 s, with every output OFF until the rules run again |
