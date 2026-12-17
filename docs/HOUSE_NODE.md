# House node: wiring and commissioning

One ESP32 switches up to 14 lamps, fans and strong appliances. Build, login and the status LED are in [NODE_FIRMWARE.md](NODE_FIRMWARE.md). Air conditioners are not supported yet (OI-07 in the [SRS](SRS.md)).

> **Danger: mains voltage.** A qualified electrician does and checks this wiring (C-08). The app and maintenance mode do not isolate power: use the manual isolator before you touch a load.

## 1. Parts

| Part | Requirement |
| --- | --- |
| Controller | ESP32 board with 4 MB flash, such as ESP32-DevKitC with a WROOM-32 module |
| Lamps and fans | Relay modules rated for the load, with an RC snubber or varistor at motors (IF-HW-05) |
| Strong appliance | Contactor of at least 20 A, AC-1, on its own circuit with MCB and 30 mA RCD. The relay module drives only the contactor coil (IF-HW-02). |
| Push-button | Contact to GND, for a lamp or fan. A strong appliance never has one: it starts only after a confirmation in the app. |

## 2. Wiring

| Use | GPIO | Connect |
| --- | --- | --- |
| Outputs | 4, 13, 14, 16 to 19, 21 to 23, 25 to 27, 32, 33 | Relay input, **with 10 kΩ to GND each** |
| Push-buttons | A free one of these, or 34, 35, 36, 39 | Button to GND. Pins 34 to 39 also need 10 kΩ to 3.3 V. |

- The 10 kΩ resistors keep every output OFF while the ESP32 is off, starting or in reset (IF-HW-01). For relay boards that switch ON at 0 V, choose `SFMS_OUTPUT_ACTIVE_LOW` and fit the resistors to 3.3 V.
- WROVER modules use GPIO 16 and 17 themselves.
- Give each output its pin, its button and its maximum runtime on the Devices page. The node applies them without a restart. A moved output starts OFF.
- The node accepts only `gpioN`. Expander outputs (`expN`) are refused, and the Devices page then keeps showing the old applied version.

## 3. Commissioning

| # | Check | Expected |
| --- | --- | --- |
| 1 | Watchdog test on the bare board ([NODE_FIRMWARE.md](NODE_FIRMWARE.md), section 4) | Outputs OFF within 10 s |
| 2 | Before loads are connected, switch the power ON and OFF 20 times and measure each output | No ON pulse longer than 10 ms |
| 3 | Switch each lamp and fan from the app | The right load, and the app shows its state |
| 4 | Press each push-button, also with the router OFF | The load changes; the app shows it within 2 s |
| 5 | Set an appliance to 1 minute, start it **without its load**, then switch the router OFF | The contactor opens after 60 s (± 5 s) |
| 6 | Start it again and remove the power | It stays OFF when the power returns |
| 7 | Remove the power while a lamp with "return to the last state" is ON | Only this lamp comes back |
| 8 | Set the real maximum runtime and connect the load | |

## 4. What the node does in trouble

| Situation | Behaviour |
| --- | --- |
| No Wi-Fi, Pi or broker | Push-buttons, timers and the maximum runtime go on. The last 200 records are sent later. |
| Restart or power cut | Everything is OFF, except lamps and fans that are set to return. A lamp that ran on a timer stays OFF. |
| Control program hangs | The watchdog restarts the chip after 5 s, with every output OFF |
| Push-button hangs | It counts once. A button that is already closed at the start does nothing until it opens. |
| Settings cannot be read | No outputs at all, until the server sends them again |
