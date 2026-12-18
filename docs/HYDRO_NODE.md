# Hydroponic node: wiring and commissioning

This guide is for one ESP32 node. Each reservoir has its own node (A-02 in the [SRS](SRS.md)). The firmware is in `firmware/hydro-node/`; its messages are described in [MQTT_CONTRACT.md](MQTT_CONTRACT.md).

> **Safety.** Mains wiring is done and checked by a qualified electrician (C-08). Maintenance mode in the app does not isolate power: use the manual isolator before you touch a pump.

## 1. Parts

| Part | Requirement |
| --- | --- |
| Controller | ESP32 board with 4 MB flash, such as ESP32-DevKitC with a WROOM-32 module. WROVER modules use GPIO 16 and 17 themselves, so move the two pH pumps to other pins. |
| Float switch | Contact **closed while there is water** |
| Flow sensor | Pulse type (Hall sensor), or a flow switch |
| Temperature | DS18B20, waterproof, only one on the cable |
| Level | Ultrasonic sensor with serial output, A02YYUW type |
| pH and EC | Probe with amplifier board, output at most 3.0 V. The two boards need isolated supplies (IF-HW-06). |
| Dosing | Four peristaltic pumps, 12 V DC, with MOSFET drivers and flyback diodes |
| Circulation | 12 V or 24 V DC pump with relay or MOSFET, on the backup supply (IF-HW-08) |
| Top-up (optional, FR-HYDRO-11) | 12 V DC **normally-closed** valve with MOSFET or relay and its own fused supply, and a high-level float switch whose contact is **closed while the water is below the high level** |

Relay boards or 74HC595 expanders (`expN`) and external ADCs (`adcN`) are not supported by this firmware. The node refuses a configuration that uses them, and the Devices page keeps showing the old applied version.

## 2. Wiring

| GPIO | Signal | Connect |
| --- | --- | --- |
| 23 | Circulation pump | Driver input. **10 kΩ to GND.** |
| 16, 17 | pH up, pH down | Driver input. **10 kΩ to GND each.** |
| 18, 19 | Nutrient A, nutrient B | Driver input. **10 kΩ to GND each.** |
| 33 | Float switch | Contact to GND |
| 25 | Mains present | Opto-isolator to GND while mains is present |
| 26 | Flow | Open-collector output to GND. Never 5 V. |
| 4 | DS18B20 data | 4.7 kΩ to 3.3 V |
| 27 | Level sensor TX | Directly if the signal is 3.3 V, otherwise through a divider |
| 34 | pH board output | 100 kΩ to GND, so that a cut cable reads 0 V |
| 35 | EC board output | 100 kΩ to GND |
| 32 | Battery voltage | 100 kΩ to the battery pole, 10 kΩ and 100 nF to GND. Fuse the lead. |
| 21 | Top-up valve (optional) | Driver input. **10 kΩ to GND.** |
| 22 | High-level switch (optional) | Contact to GND |

- The 10 kΩ resistors keep every output OFF while the ESP32 is off, starting or in reset (IF-HW-01). For a relay board that switches ON at 0 V, choose `SFMS_OUTPUT_ACTIVE_LOW` and fit the resistors to 3.3 V.
- The contacts and the cables are fail-safe: a cut float cable reads "no water" and stops the pump.
- Connect the battery lead to the battery itself, before its plug and fuse. Then an unplugged battery reads 0 V and raises the alert, even when the charger is ON.
- The top-up valve and the high-level switch are disabled on the Devices page until you enable both. A cut high-level cable reads "full", so the valve stays closed. Without power the valve closes by itself.
- Pins can be changed on the Devices page. The node checks and stores the new pins, then restarts.

## 3. Build, write and log in

See [NODE_FIRMWARE.md](NODE_FIRMWARE.md), with `hydro` as the node. The battery divider and the flow switch are in the menu **SFMS hydroponic node** of `idf.py menuconfig`.

## 4. Commissioning

**First, with a bare board and no pumps connected**, prove the watchdog ([NODE_FIRMWARE.md](NODE_FIRMWARE.md), section 5) on GPIO 23. The output must come back ON only with the line `circulation ON`.

Do these steps in this order. Leave automatic dosing OFF and the dosing hoses in an empty cup until step 8.

| # | Check | Expected |
| --- | --- | --- |
| 1 | Before pumps are connected, switch the power ON and OFF 20 times and measure each output | No ON pulse longer than 10 ms |
| 2 | Connect the pump and fill the tank | The pump starts by itself within 30 s |
| 3 | Lift the float, then unplug its cable | The pump stops within 1 s each time and starts again after 60 s of water |
| 4 | Unplug the flow sensor | Critical alert within 60 s; the pump keeps running. Adjust `SFMS_FLOW_MIN_PULSES` if flow is not seen in normal use. |
| 5 | Enter tank depth and sensor distance, compare the level at 25, 50 and 100 % | Within 5 points |
| 6 | Compare the temperature at about 20 °C and 30 °C | Within 1 °C |
| 7 | Calibrate pH (7.0, then 4.0) and EC (dry, then 1.413 mS/cm) from the tank page. Put the temperature probe in the EC standard too. | pH within 0.2 and EC within 0.1 mS/cm when you measure the liquids again |
| 8 | Give a manual dose of 10 s of each pump into a measuring cup | Same amount each time; nothing drips after the pulse |
| 9 | Dose small amounts into the tank and measure with a hand-held meter. Then set pulse, lockout and daily limit. | The change of one pulse is known |
| 10 | Switch a pump while you watch pH, and put the EC probe in and out | pH changes by at most 0.1 |
| 11 | Remove mains for 5 minutes, then unplug the battery | Warning for mains and critical for the battery; no restart |
| 12 | Run from the battery until the backup runtime is reached (4 hours) | Circulation never stops |
| 13 | Switch the Pi OFF for an hour | The pump keeps its programme; the records arrive later |
| 14 | Enable automatic dosing and watch the first day | Doses move pH and EC towards the target |
| 15 | Only with a top-up valve: enable both parts and **Top-up valve › Turn on**, lower the water below the start level and wait up to an hour | The valve opens and closes at the high-level switch. Remove power during a fill: the valve closes within 2 s. |
| 16 | Close the water supply, unplug the high-level switch's cable and hold it closed with a wire, then wait for a fill | The valve closes after 600 s (± 2 s), a critical alert arrives, and it stays closed until **Turn on** again |

Before every later calibration, switch automatic dosing OFF first. The node holds back doses only from the first **Measure now** on.

## 5. What the node does in trouble

| Situation | Behaviour |
| --- | --- |
| No Wi-Fi, Pi or broker | Programme, float, dosing limits and automatic dosing go on. The last 200 records are kept in flash and sent later. |
| Probe not calibrated, broken or unplugged | The value is a fault; no dose uses it. EC also needs a valid temperature. |
| Control program hangs | A dosing pulse ends by its own timer. The watchdog restarts the chip after 5 s; the crash handler first lets go of all output pins. |
| Restart or power cut | Circulation starts again; dosing waits for a full mixing time. A dose that was cut off counts completely for the daily limit. |
| Settings storage cannot be read | Default programme, automatic dosing OFF and no doses for 24 hours |
| Settings cannot be saved | The change is refused and dosing is blocked until saving works |
