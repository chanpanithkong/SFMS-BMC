# Irrigation node: wiring and commissioning

One ESP32 waters the beds of one garden: up to 12 bed valves, a main valve, a pump with its tank float switch, up to 6 soil-moisture probes, a flow sensor and a rain sensor. Which parts are fitted, and on which pins, is set on the Devices page. Build, login and the status LED are in [NODE_FIRMWARE.md](NODE_FIRMWARE.md). Build it with `bash build.sh irrigation`.

> **Danger: mains voltage and water.** A qualified electrician does and checks the wiring of the pump (C-08). The pump needs a manual isolator next to it (IF-HW-03). The app and maintenance mode do not isolate power.

> **This is not the only protection.** A stuck relay can keep a valve open. Close the hand valve of the supply when you leave the garden for a long time, and fit a pressure switch or dry-run protection to the pump if it has none.

## 1. Parts

| Part | Requirement |
| --- | --- |
| Controller | ESP32 board with 4 MB flash, such as ESP32-DevKitC with a WROOM-32 module, in an IP65 box (IF-HW-04) |
| Bed valves and main valve | Normally-closed solenoid valves, 12 V or 24 V DC, or 24 V AC through a relay (IF-HW-09). Each on its own MOSFET or relay. A flyback diode on DC coils, an RC snubber on AC coils |
| Pump | Switched as a motor load through a contactor or a relay rated for its start current, with a manual isolator |
| Tank float switch | Closes to GND while there is water. Needed when the water comes from the pump |
| Soil-moisture probes | Capacitive, powered at 3.3 V, with an analogue output. Not the bare two-fork type, which corrodes in weeks |
| Flow sensor (optional) | Hall pulse sensor (for example YF-S201) at 5 V with its signal divided to 3.3 V, or a flow switch that closes to GND (choose `SFMS_FLOW_SWITCH` in menuconfig) |
| Rain sensor (optional) | A contact that closes to GND while it rains |

## 2. Wiring

There are no fixed pins: each part gets its pin when an admin adds it under **Devices → Sensors and outputs**. The node checks the pins and refuses a pin that is used twice or cannot do the job.

| Part | Pins that may be used | Connect |
| --- | --- | --- |
| Valves, pump | 4, 13, 14, 16 to 19, 21 to 23, 25 to 27, 32, 33 | Driver input. **10 kΩ to GND**, so the output stays OFF while the ESP32 starts or is in reset (IF-HW-01) |
| Moisture probes | 32 to 36, 39 (ADC1 only; Wi-Fi blocks ADC2, C-06) | Probe output to the pin, **100 kΩ from the pin to GND**. With this resistor a cut cable reads 0 and shows as a probe fault, never as dry soil (FR-IRR-36) |
| Float, flow, rain | The output pins and 34 to 36, 39 | Contact between the pin and GND. Pins 34 to 39 have no internal pull-up: fit **10 kΩ to 3.3 V** there |

- Every contact reads as "no water", "no flow" or "no rain" when its cable is cut, so a broken float cable stops the pump.
- Fit the flow sensor on the supply pipe **before** the main valve and the bed valves. It then also finds leaks (FR-IRR-46): flow while every valve is closed. A tap that people use after the sensor raises the same alert, and a drip below the smallest flow of the sensor is not found.
- For relay boards that switch ON at 0 V, choose `SFMS_OUTPUT_ACTIVE_LOW` and fit the 10 kΩ resistors to 3.3 V instead.
- When a pin changes on the Devices page, the node stores the new pins and restarts with every output OFF.
- Bury the probes at the depth of the roots, upright, with the electronics above the soil and out of the rain.

## 3. Settings

1. **Admin → Zones**: add a zone of type *Irrigation*.
2. **Admin → Devices**: register the node in this zone, then under *Sensors and outputs* add the parts in this order: pump, main valve, float switch, flow and rain sensors, probes, beds.
3. **Irrigation → the garden → Water source**: choose *A pump from a tank or well* or *Mains or a high tank*. A pump zone is refused until it has a pump and a float switch.
4. For each bed, the gear button opens its settings: way of watering, probe, start times, moisture levels, limits, and cycle and soak.

## 4. Commissioning

| # | Check | Expected |
| --- | --- | --- |
| 1 | Watchdog test on the bare board ([NODE_FIRMWARE.md](NODE_FIRMWARE.md), section 5) | Outputs OFF within 10 s |
| 2 | Before the valves and pump are connected, switch the power ON and OFF 20 times and measure each output | No ON pulse longer than 10 ms |
| 3 | Take the power off the node while a valve is open | The valve closes (normally-closed) |
| 4 | **Calibrate each probe** from its bed: dry in the air, then in a glass of water | Both steps are accepted. Probes too close together are refused |
| 5 | Pull one probe connector | The bed shows *Probe fault* within a minute, and a moisture bed does not start |
| 6 | Water a bed for 2 minutes with *Water now* | Main and bed valve open, the pump starts 2 s later; at the end the pump stops first and the valves close 2 s later |
| 7 | Lift the float switch out of the water during a run | The pump stops within 1 s, the run ends with *tank water low* and an alert is raised |
| 8 | With a flow sensor, close the hand valve of the supply during a run | The run stops within 40 s with *no water flow* and a critical alert |
| 9 | With a flow sensor, every valve closed and no maintenance mode, let water run through the sensor, for example from a tap after it | A critical *water leak* alert within 75 s. It clears within 75 s after the tap is closed |
| 10 | Run a bed past its daily limit | The node stops it at the limit and records it |
| 11 | Wet the rain sensor | Timed and moisture starts are skipped; *Water now* still works |

## 5. Try it without hardware

```bash
python -m simulator setup --zones 0 --houses 0 --coops 0 --gardens 1
python -m simulator fault garden-1 tank_low     # the float switch reads low
python -m simulator fault garden-1 no_flow      # water stops flowing during a run
python -m simulator fault garden-1 leak         # water flows with every valve closed
python -m simulator fault garden-1 rain
python -m simulator fault garden-1 probe_fault  # every probe reads as cut
python -m simulator fault garden-1 blocked      # watering does not raise the moisture
```
