# Build plan

Based on SRS version 1.6. The state of each requirement is in [TRACEABILITY.md](TRACEABILITY.md).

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

## Phase 2: house, poultry and schedules

- [ ] Device control with confirmation and runtime limits for strong appliances (FR-HOUSE)
- [ ] Air conditioners by infrared, after the models are known (OI-07)
- [ ] Coop climate, fan, heat lamp and lighting programme (FR-POULTRY)
- [ ] Schedules in the worker (FR-SCHED)
- [ ] House and poultry nodes in the simulator

The database already has the zone and node types for these. The `schedules` table is not made yet.

## Phase 3: firmware and commissioning

- [x] ESP32 firmware for the hydroponic node, tested on a PC and in the ESP32 emulator
- [ ] Commissioning of the first hydroponic node with the steps in [HYDRO_NODE.md](HYDRO_NODE.md)
- [ ] Time service for the local network on the Pi (NFR-REL-06); nodes ignore commands without it
- [ ] Firmware for house and poultry nodes
- [ ] Signed updates over the local network (FR-ADMIN-13)
- [ ] Wiring, backup supply test of 4 hours, commissioning (IF-HW)

## Later, when wanted

Two-factor sign-in, quiet hours, automatic top-up valve, MQTT over TLS, monitoring tools, off-site backup copy and off-site monitor.
