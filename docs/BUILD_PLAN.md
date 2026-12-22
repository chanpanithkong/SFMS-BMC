# Build plan

Based on SRS version 1.9. The state of each requirement is in [TRACEABILITY.md](TRACEABILITY.md).

## Phase 1: hydroponics (built)

- [x] Sign-in, roles, sessions, first admin
- [x] Zones, devices, MQTT logins and permissions
- [x] Live values, history, settings, commands, dosing, calibration
- [x] Alerts with Telegram, acknowledgement, own rules
- [x] Administration: overview, devices, zones, alert rules, users, audit log, system health
- [x] English and Khmer web app, installable
- [x] Docker Compose, HTTPS, nightly backup
- [x] Simulated hydroponic nodes

Open checks before daily use:

- [ ] A fluent Khmer speaker reviews the texts (FR-I18N-09)
- [ ] Send and link with a real Telegram bot
- [ ] Install on the Raspberry Pi: time it, cut the power once, measure speed and SSD writes
- [ ] Accessibility scan, and a scan of images and dependencies
- [ ] A grower confirms the pH, EC and temperature limits (OI-14)

## Phase 2: house, poultry and schedules (built, with simulated nodes)

- [x] Device control with confirmation and runtime limits for strong appliances (FR-HOUSE)
- [x] Coop climate, fan, heat lamp and lighting programme (FR-POULTRY)
- [x] Schedules (FR-SCHED): the worker finds them, the backend sends them
- [x] House and poultry nodes in the simulator
- [ ] Air conditioners by infrared, after the models are known (OI-07)

The rules that keep the birds and the house safe run in the node. `simulator/farm.py` is the model for the firmware, and the same tests check both. Do not connect a real heat lamp or a strong appliance before the steps in the node guide are done.

## Phase 3: firmware and commissioning

- [x] ESP32 firmware for the hydroponic node, tested on a PC and in the ESP32 emulator
- [ ] Commissioning of the first hydroponic node with the steps in [HYDRO_NODE.md](HYDRO_NODE.md)
- [x] Script for the time service on the Pi (`scripts/setup-time.sh`, NFR-REL-06), tested in a Debian container
- [ ] Run it on the Pi; nodes ignore commands without it
- [x] ESP32 firmware for the house and poultry nodes, tested in the same two ways
- [ ] Commissioning of the first house node ([HOUSE_NODE.md](HOUSE_NODE.md)) and the first poultry node ([POULTRY_NODE.md](POULTRY_NODE.md))
- [x] Signed updates over the local network with return to the old version (FR-ADMIN-13), tested in the emulator
- [ ] Wiring, backup supply test of 4 hours, commissioning (IF-HW)

## Optional parts (built)

- [x] Two-factor sign-in for admins (FR-AUTH-10)
- [x] Quiet hours for Telegram (FR-ALERT-15)
- [x] Automatic top-up valve (FR-HYDRO-11), firmware tested on a PC; check on a real node open
- [x] MQTT over TLS on port 8883 (NFR-SEC-03); check with a real node open
- [x] Uptime Kuma and Dozzle under the `monitoring` profile (NFR-SEC-06, NFR-OPS-08); check on the Pi with Tailscale open
- [x] Encrypted off-site backup copy (NFR-OPS-05) and off-site heartbeat (NFR-REL-09); each needs a second device or an outside account

## Phase 4: soil irrigation (SRS 1.8)

- [x] Irrigation node firmware (FR-IRR-21 to FR-IRR-46), tested on a PC with the same 44 tests as the simulator; and the whole firmware passes the emulator test against the running server (`qemu_irrigation.py`, 38 checks)
- [x] Server: irrigation zone type (migration 0005), parts, settings, run and stop, calibration, records, alerts and bed schedules
- [x] App: Irrigation page, bed and water-source settings, probe calibration, parts on the Devices page, beds in schedules, Khmer texts. Checked in the running app in English and Khmer (screenshots in the handover guides)
- [x] Simulator support (`--gardens`, faults) and tests
- [x] Wiring guide and commissioning (IF-HW-09): [IRRIGATION_NODE.md](IRRIGATION_NODE.md)
- [ ] Test on a real node: the commissioning list in IRRIGATION_NODE.md

## Phase 5: cameras (SRS 1.9)

- [x] Video service (go2rtc) that reaches private addresses only, and a simulated camera
- [x] Server: cameras (migration 0007), connection test, photos with alerts, Telegram photos, offline alert, live video behind the sign-in
- [x] App: Cameras page, cameras on the zone pages, administration, photos in the alert list, Khmer texts. Checked live in desktop Chrome
- [ ] A real camera (OI-21): connection, picture at night, mounting (IF-HW-10)
- [ ] Live video on an iPhone, an Android phone and Edge, and through Tailscale (FR-CAM-05)
- [ ] Alert photos with a real Telegram bot (FR-CAM-10)
- [ ] 8 live views on the Raspberry Pi: start time, delay, memory and command speed (NFR-PERF-07)
- [ ] A fluent Khmer speaker reviews the camera texts (FR-I18N-09)
