# Traceability: requirement to code and test

SRS version 1.9, phases 1 to 5 built. The cameras (phase 5) are checked with a simulated camera, not yet with a real one; the irrigation node (phase 4) passes the whole-firmware emulator test and has not yet run on a real node. 223 requirements. Code paths are inside `backend/app`, `frontend-web/src` or the repository root; tests are in `backend/tests`, and `test_firmware`, `test_farm_firmware`, `test_updates`, `qemu_hydro`, `qemu_farm` and `qemu_update` in `firmware/host`.

| State | Meaning | All | `Must` |
| --- | --- | ---: | ---: |
| Done | Built and checked by a test or in the running system | 110 | 99 |
| Built, not fully verified | Built, but a check named in the note is still open | 26 | 19 |
| Bench tested | Server and firmware built. The firmware code is checked on a PC and in the ESP32 emulator; the check on the real node is open | 68 | 60 |
| Partly | Part of the requirement is built | 2 | 1 |
| Deferred | Not built; the reason is in the note | 17 | 13 |

## FR-AUTH

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-AUTH-01 | Must | Done | `api/auth.py` | `test_auth` |  |
| FR-AUTH-02 | Must | Done | `api/auth.py` | `test_auth` |  |
| FR-AUTH-03 | Must | Done | `services/sessions.py` | `test_auth` |  |
| FR-AUTH-04 | Must | Done | `core/rbac.py`, `core/deps.py` | `test_auth` | Also checked live: 14 read addresses and 3 actions with 3 roles |
| FR-AUTH-05 | Must | Done | `services/sessions.py` | `test_auth` |  |
| FR-AUTH-06 | Must | Done | `services/sessions.py` | `test_auth` |  |
| FR-AUTH-07 | Must | Done | `core/security.py` | `test_auth` |  |
| FR-AUTH-08 | Must | Done | `services/seed.py` | `test_auth` |  |
| FR-AUTH-09 | Must | Done | `api/admin.py` | `test_auth` |  |
| FR-AUTH-10 | Could | Done | `core/totp.py`, `api/auth.py`, `app/[locale]/profile/page.tsx` | `test_totp` | Admins only. Each code works once; another admin's password reset turns it off |

## FR-HOUSE

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-HOUSE-01 | Must | Bench tested | `api/farm.py`, `simulator/farm.py`, `firmware/house-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | Also switched live in Docker: 89 ms median, 108 ms longest of 20 commands |
| FR-HOUSE-02 | Must | Done | `api/common.py`, `components/outputs.tsx` | `test_farm_api` |  |
| FR-HOUSE-03 | Must | Done | `services/commands.py` | `test_farm_api` | After an error the page loads the reported state again |
| FR-HOUSE-04 | Must | Done | `services/commands.py` | `test_farm_api` |  |
| FR-HOUSE-05 | Must | Deferred |  |  | The air conditioner models are not known yet (OI-07) |
| FR-HOUSE-06 | Must | Deferred |  |  | With FR-HOUSE-05 |
| FR-HOUSE-07 | Could | Deferred |  |  | With FR-HOUSE-05 |
| FR-HOUSE-08 | Must | Done | `api/farm.py`, `components/outputs.tsx` | `test_farm_api` | The page asks for the token when the person presses the button in the question, so reading it has no time limit |
| FR-HOUSE-09 | Must | Bench tested | `simulator/farm.py`, `api/admin.py`, `firmware/house-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | A run with a chosen shorter duration ends without an alert; only the maximum runtime counts as a cut-off |
| FR-HOUSE-10 | Must | Bench tested | `simulator/farm.py`, `firmware/house-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-HOUSE-11 | Must | Done | `components/outputs.tsx` | `test_farm_api` | Seen in the browser |
| FR-HOUSE-12 | Should | Bench tested | `simulator/farm.py`, `firmware/house-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | Debounced on the node. The real button is open |
| FR-HOUSE-13 | Should | Done | `api/farm.py`, `components/farm.tsx` | `test_farm_api` |  |

## FR-POULTRY

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-POULTRY-01 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_firmware`, `qemu_farm` | The SHT31 and BME280 drivers compile, and their formulas are tested with the data sheets, but they have not run with a sensor |
| FR-POULTRY-02 | Must | Bench tested | `simulator/farm.py`, `components/poultry-settings.tsx`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | An admin chooses which address is the brooder probe, and can name both. The DS18B20 driver compiles but has not run with a probe |
| FR-POULTRY-03 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-04 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-05 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_firmware`, `qemu_farm` | In the emulator the fan ran 13 s after power on without server and clock |
| FR-POULTRY-06 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | The page shows the reason in both languages |
| FR-POULTRY-07 | Must | Bench tested | `simulator/farm.py`, `services/rules.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | 63 s in the emulator. The driver adds up to 5 s before it gives up a sensor |
| FR-POULTRY-08 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-09 | Must | Bench tested | `simulator/farm.py`, `services/rules.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | When no safety rule is active, the heat lamp accepts a manual command with an end time, like the fan and the lights. The node stores which probe is the brooder probe, so the water probe cannot take over after a fault |
| FR-POULTRY-10 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-11 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` | After a restart without a clock the lights wait; the status LED code has not run on a board |
| FR-POULTRY-12 | Must | Done | `poultry/[id]/page.tsx`, `components/charts.tsx` | `test_farm_api` | Red dots mark the highest value of each interval above the limit |
| FR-POULTRY-13 | Must | Bench tested | `api/farm.py`, `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-14 | Should | Bench tested | `services/farm.py`, `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-15 | Must | Bench tested | `api/farm.py`, `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |
| FR-POULTRY-16 | Must | Bench tested | `simulator/farm.py`, `firmware/poultry-node` | `test_farm_logic`, `test_farm_api`, `test_farm_firmware`, `qemu_farm` |  |

## FR-HYDRO

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-HYDRO-01 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-02 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` | 20 power cuts in the emulator: circulation ran again after 11 s at most. After a watchdog restart with the network up: 26 s at most in 6 tries |
| FR-HYDRO-03 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-04 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `docs/HYDRO_NODE.md` | `test_firmware` | An open contact reads as low water. The wiring itself is open |
| FR-HYDRO-05 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-06 | Must | Done | `services/runtime.py` | `test_hydro_alerts` |  |
| FR-HYDRO-07 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server side done. The pulse counter input has not run yet |
| FR-HYDRO-08 | Must | Bench tested | `api/live.py`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server and screens done, checked live |
| FR-HYDRO-25 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server side done. The battery input has not run yet |
| FR-HYDRO-09 | Must | Bench tested | `services/rules.py`, `firmware/hydro-node/components/hydro_core` | `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Alerts done. The DS18B20 driver compiles but has not run with a sensor |
| FR-HYDRO-10 | Should | Bench tested | `services/hydro.py`, `hydroponics/[id]/page.tsx`, `firmware/hydro-node/components/hydro_core` | `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Percent and litres shown. The serial level sensor driver compiles but has not run with a sensor |
| FR-HYDRO-11 | Could | Bench tested | `services/hydro.py`, `simulator/node.py`, `firmware/hydro-node` | `test_node_logic`, `test_hydro_alerts` | Valve and high-level switch are disabled until an admin enables both. The 2 s close without power depends on the normally-closed valve |
| FR-HYDRO-12 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` | Accuracy needs the real probes and test liquids |
| FR-HYDRO-13 | Must | Bench tested | `api/live.py`, `components/hydro-dialogs.tsx`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server and guided screen done |
| FR-HYDRO-14 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-15 | Must | Done | `services/rules.py`, `services/alerts.py` | `test_hydro_alerts` |  |
| FR-HYDRO-16 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-17 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-18 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-19 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_hydro` |  |
| FR-HYDRO-20 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server side done |
| FR-HYDRO-21 | Must | Bench tested | `api/live.py`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_hydro` | Server and screens done, checked live |
| FR-HYDRO-22 | Must | Done | `services/runtime.py` | `test_node_logic`, `test_hydro_alerts` | The 100-record buffer runs in the simulator |
| FR-HYDRO-23 | Must | Done | `hydroponics/[id]/page.tsx`, `components/charts.tsx` |  | Checked in the browser. The 30-day chart was not viewed with 30 days of data |
| FR-HYDRO-24 | Must | Done | `api/live.py`, `services/commands.py` | `test_node_logic`, `test_hydro_alerts` | Storage in NVS is phase 3 |
| FR-HYDRO-26 | Must | Done | `services/runtime.py`, `hydroponics/page.tsx` | `test_hydro_alerts` | 4 simulated zones ran together |

## FR-SCHED

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-SCHED-01 | Must | Done | `api/schedules.py`, `schedules/page.tsx` | `test_schedules` |  |
| FR-SCHED-02 | Must | Done | `api/schedules.py` | `test_schedules` | `params` must be empty until air conditioners are added |
| FR-SCHED-03 | Must | Done | `api/schedules.py` | `test_schedules` | The duration is needed for ON. OFF has none |
| FR-SCHED-04 | Must | Done | `services/schedules.py` | `test_schedules` | 100 occurrences in the test. Live in Docker: the result was logged 0.95 s after the set time. The worker finds due schedules and the backend, which holds the MQTT link, sends them |
| FR-SCHED-05 | Must | Done | `services/schedules.py` | `test_schedules` | Protected twice: a lock in Redis and a unique record in the event log |
| FR-SCHED-06 | Must | Done | `services/schedules.py` | `test_schedules` |  |
| FR-SCHED-07 | Must | Done | `services/schedules.py` | `test_schedules` | `skipped` means that the device was disabled or its node was in maintenance mode |
| FR-SCHED-08 | Must | Bench tested | `simulator/farm.py`, `firmware/house-node`, `firmware/poultry-node` | `test_schedules`, `test_farm_firmware`, `qemu_farm` | Also seen live with the simulated node |
| FR-SCHED-09 | Must | Done | `services/rules.py` | `test_schedules` | The alert ends when somebody acknowledges it or the next command succeeds |
| FR-SCHED-10 | Should | Done | `api/schedules.py`, `schedules/page.tsx` | `test_schedules` | Seen in the browser |
| FR-SCHED-11 | Should | Done | `api/schedules.py` | `test_schedules` |  |
| FR-SCHED-12 | Must | Done | `api/schedules.py` | `test_schedules` |  |

## FR-ALERT

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-ALERT-01 | Must | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-02 | Must | Done | `components/common.tsx` |  | Text, icon and colour |
| FR-ALERT-03 | Must | Done | `services/runtime.py` | `test_hydro_alerts` |  |
| FR-ALERT-04 | Must | Done | `services/runtime.py` | `test_hydro_alerts` |  |
| FR-ALERT-05 | Must | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-06 | Must | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-07 | Must | Built, not fully verified | `services/telegram.py`, `worker.py` | `test_admin_worker`, `test_hydro_alerts` | Tested with a replaced Telegram service. No message was sent with a real bot |
| FR-ALERT-08 | Must | Built, not fully verified | `services/telegram.py`, `worker.py` | `test_admin_worker`, `test_hydro_alerts` | Tested with a replaced Telegram service. No message was sent with a real bot |
| FR-ALERT-09 | Must | Built, not fully verified | `worker.py` | `test_admin_worker` | Tested with a replaced Telegram service. No message was sent with a real bot |
| FR-ALERT-10 | Must | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-11 | Must | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-12 | Must | Built, not fully verified | `worker.py` | `test_admin_worker` | Tested with a replaced Telegram service. No message was sent with a real bot |
| FR-ALERT-13 | Must | Done | `services/rules.py` | `test_hydro_alerts`, `test_farm_api`, `test_schedules` |  |
| FR-ALERT-14 | Should | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-15 | Could | Built, not fully verified | `services/telegram.py`, `worker.py`, `api/auth.py` | `test_admin_worker` | Tested with a replaced Telegram service. No message was sent with a real bot |

## FR-I18N

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-I18N-01 | Must | Done | `middleware.ts`, `i18n/` |  | Checked in the browser |
| FR-I18N-02 | Must | Done | `components/app-shell.tsx` |  | Checked in a browser on 4 pages: one tap, the path is kept, no new sign-in |
| FR-I18N-03 | Must | Done | `middleware.ts`, `i18n/` |  | Checked in the browser |
| FR-I18N-04 | Must | Done | `api/admin.py`, `components/auth-provider.tsx` | `test_admin_worker` |  |
| FR-I18N-05 | Must | Done | `messages/km.json`, `scripts/check-i18n.mjs`, `core/errors.py` | `test_hydro_alerts` | The build fails when a text has no Khmer |
| FR-I18N-06 | Must | Done | `app/globals.css`, `app/fonts/` |  | Checked in the browser at 360 px |
| FR-I18N-07 | Must | Done | `app/globals.css`, `app/fonts/` |  | Checked in the browser at 360 px |
| FR-I18N-08 | Must | Done | `lib/use-format.ts` |  |  |
| FR-I18N-09 | Should | Deferred |  |  | Needs a fluent Khmer speaker. The Khmer texts were written by the AI that built the app |

## FR-ADMIN

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-ADMIN-01 | Must | Done | `api/admin.py`, `services/mqtt.py` | `test_admin_worker` | Registration checked live with the broker; password rotation was not checked live |
| FR-ADMIN-02 | Must | Done | `api/admin.py`, `services/mqtt.py` | `test_admin_worker` | Registration checked live with the broker; password rotation was not checked live |
| FR-ADMIN-03 | Must | Done | `api/admin.py`, `components/node-parts.tsx` | `test_admin_worker`, `test_farm_api` | The kind of output sets its safety class, so an appliance is always `high_power`. Pins of hydroponic and poultry nodes are added at registration |
| FR-ADMIN-04 | Must | Done | `admin/zones/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-05 | Must | Done | `admin/alert-rules/page.tsx` | `test_hydro_alerts`, `test_admin_worker` |  |
| FR-ADMIN-06 | Must | Done | `admin/users/page.tsx` | `test_auth` |  |
| FR-ADMIN-07 | Must | Done | `admin/audit-log/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-08 | Should | Done | `admin/audit-log/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-09 | Must | Done | `services/health.py`, `admin/system/page.tsx` | `test_admin_worker` | CPU temperature can only be read on the Pi |
| FR-ADMIN-10 | Must | Done | `services/health.py`, `admin/system/page.tsx` | `test_admin_worker` | CPU temperature can only be read on the Pi |
| FR-ADMIN-11 | Must | Done | `services/health.py` | `test_admin_worker` |  |
| FR-ADMIN-12 | Should | Done | `admin/devices/page.tsx` |  |  |
| FR-ADMIN-13 | Should | Bench tested | `api/firmware.py`, `components/firmware.tsx`, `firmware/components/node_platform/ota.cpp`, `firmware/components/node_core` | `test_firmware_api`, `test_updates`, `qemu_update` | In the emulator 7 kinds of wrong files were refused, and the node went back to the old version without a server and after a crash |
| FR-ADMIN-14 | Must | Bench tested | `components/hydro-dialogs.tsx`, `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | Server and screen done, with the isolator warning |

## FR-IRR

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-IRR-21 | Must | Done | `api/admin.py`, `alembic/versions/0005_irrigation.py` | `test_irrigation_api` |  |
| FR-IRR-22 | Must | Bench tested | `api/admin.py`, `services/irrigation.py`, `components/node-parts.tsx` | `test_irrigation_api` | Server tested; checked in the running app on 18 Dec 2026: every part type added on the Devices page and the configuration applied by the simulated node and by the firmware in the emulator; the real node is open |
| FR-IRR-23 | Must | Done | `api/irrigation.py`, `components/irrigation.tsx`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic` | Changing the source stops running beds; a pump zone keeps its pump and float switch |
| FR-IRR-24 | Must | Bench tested | `services/irrigation.py`, `components/irrigation.tsx`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-25 | Must | Bench tested | `api/irrigation.py`, `services/commands.py`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-26 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-27 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-28 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-29 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-30 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node`, `components/irrigation.tsx` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-31 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-32 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-33 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-34 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-35 | Should | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-36 | Must | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-37 | Must | Bench tested | `api/irrigation.py`, `components/irrigation.tsx`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-38 | Should | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-39 | Should | Built, not fully verified | `services/runtime.py`, `services/rules.py` | `test_irrigation_api` | Counted by the server from the moisture before and after each full run |
| FR-IRR-40 | Must | Bench tested | `api/irrigation.py`, `components/irrigation.tsx`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic` | Server tested; run, stop and stop all checked in the running app; the end of a run by the node's own timer without Wi-Fi checked in the emulator (`qemu_irrigation.py`); the real node is open |
| FR-IRR-41 | Should | Built, not fully verified | `services/schedules.py`, `services/farm.py`, `app/[locale]/schedules/page.tsx` | `test_irrigation_api`, `test_irrigation_logic` | Server tested; the screen is not yet checked in the running app |
| FR-IRR-42 | Must | Bench tested | `services/runtime.py`, `api/irrigation.py`, `simulator/irrigation.py`, `firmware/irrigation-node` | `test_irrigation_api`, `test_irrigation_logic`, `qemu_irrigation` | Logic tested on the simulator and on the firmware code on a PC. Whole firmware checked in the emulator against the running server (`qemu_irrigation.py`, 38 of 38 checks); the check on a real node is open |
| FR-IRR-43 | Must | Done | `api/irrigation.py`, `components/irrigation.tsx`, `app/[locale]/irrigation` | `test_irrigation_api`, `live-data.test.mjs` | Checked in the running app on 19 Dec 2026 in English and Khmer: every item, with the last calibration date, the waterings on the charts, and a probe fault that appears on an open page |
| FR-IRR-44 | Must | Done | `services/runtime.py` | `test_irrigation_api` | Tested with 4 simulated zones |
| FR-IRR-45 | Must | Done | `services/rules.py`, `services/runtime.py` | `test_irrigation_api` | Tank low, sensor fault and node time reuse the existing rules |
| FR-IRR-46 | Should | Bench tested | `simulator/irrigation.py`, `firmware/irrigation-node`, `services/rules.py`, `components/irrigation.tsx` | `test_irrigation_logic`, `test_irrigation_api`, `qemu_irrigation` | Water leak. Checked in both apps on the simulated garden, and with the whole firmware in the emulator (`qemu_irrigation.py`, 38 of 38 checks). The emulated node restarted in 2 earlier runs, with the interrupt watchdog, while the computer was busy; the cause is not proven, so watch the restart reason on the first real node |

## FR-CAM

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-CAM-01 | Must | Done | `api/cameras.py`, `admin/cameras/page.tsx` | `test_cameras` | Checked live: first picture 1.4 s after saving, the 17th camera is refused, switching off ends 7 views in 0.1 s |
| FR-CAM-02 | Must | Done | `services/cameras.py`, `admin/cameras/page.tsx` | `test_cameras` | Checked live with the simulated camera: not reachable 5.5 s, sign-in refused 0.2 s, H.265 3.5 s, wrong path 0.1 s |
| FR-CAM-03 | Should | Done | `components/live-video.tsx`, `components/cameras.tsx` | `test_cameras` | Seen in the browser: 640 pixels in the list, 1280 in full screen |
| FR-CAM-04 | Must | Done | `app/[locale]/cameras/page.tsx`, `components/cameras.tsx` | `test_cameras` | Oldest photo 51 s with 16 cameras. The viewer app on port 8443 has no camera pages |
| FR-CAM-05 | Must | Built, not fully verified | `components/live-video.tsx` |  | Plays in desktop Chrome. Edge, Android Chrome, iOS Safari and Tailscale are not checked |
| FR-CAM-06 | Must | Done | `services/cameras.py`, `components/live-video.tsx` | `test_cameras` | Checked live: ended by itself after 600 s, 0.1 s after sign-out, and at once when the page was hidden |
| FR-CAM-07 | Must | Done | `components/live-video.tsx` | `test_cameras` | A paused camera is called "Not live" after 11 s |
| FR-CAM-08 | Must | Done | `services/cameras.py` | `test_cameras` | The simulated camera sends sound; the browser receives none |
| FR-CAM-09 | Must | Done | `services/cameras.py`, `components/cameras.tsx` | `test_cameras` | Also seen live with one camera |
| FR-CAM-10 | Must | Built, not fully verified | `worker.py`, `services/telegram.py` | `test_cameras` | Tested with a replaced Telegram service only. In quiet hours the photos follow the summary |
| FR-CAM-11 | Must | Done | `services/cameras.py`, `components/cameras.tsx` | `test_cameras` |  |
| FR-CAM-12 | Must | Done | `services/cameras.py`, `services/rules.py` | `test_cameras` | Checked live: one alert 303 s after the camera stopped, cleared 45 s after it returned |
| FR-CAM-13 | Must | Done | `api/cameras.py` | `test_cameras` | Changing between the small and the large picture counts as one view |
| FR-CAM-14 | Must | Built, not fully verified | `services/cameras.py`, `docker-compose.yml` | `test_cameras` | On a development PC, 40 commands each: p95 105 ms without views, 97 ms with 8 views, 91 ms with the camera service stopped. Not measured on the Pi |

## IF-UI

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-UI-01 | Must | Done | `components/` |  | All pages at 360, 768, 1280 and 1920 px in EN and KM, 136 combinations |
| IF-UI-02 | Must | Built, not fully verified | `app/manifest.ts`, `components/live.tsx` |  | Banner and disabled controls within 5 s checked. Installing on a phone not tested |
| IF-UI-03 | Must | Done | `components/ui.tsx`, `components/app-shell.tsx` |  | axe scan with WCAG 2.2 AA rules: no issue on 32 pages in both languages. Keyboard only in a browser: sign in, switch an output, create a schedule with the drop-down lists |

## IF-HW

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-HW-01 | Must | Deferred |  |  | Pins and resistors are described in `docs/HYDRO_NODE.md`; the measurement needs the hardware |
| IF-HW-02 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-03 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-04 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-05 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-06 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-07 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-08 | Must | Deferred |  |  | Phase 3: hardware |
| IF-HW-09 | Must | Deferred | `docs/IRRIGATION_NODE.md` |  | Parts, pins and resistors are described in the wiring guide; the inspection and the cut-cable check need the hardware |
| IF-HW-10 | Must | Deferred | `docs/HARDWARE_CHECKLIST.md` |  | No camera has been bought yet (OI-21); rating, mounting and a night photo need the hardware |

## IF-API

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-API-01 | Must | Done | `main.py`, `core/errors.py` | `test_auth` |  |

## IF-WS

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-WS-01 | Must | Done | `main.py`, `services/hub.py` | `test_auth` | Checked live through nginx |

## IF-MQTT

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-MQTT-01 | Must | Done | `services/runtime.py`, `services/commands.py` | `test_hydro_alerts`, `test_node_logic` | See `docs/MQTT_CONTRACT.md` |
| IF-MQTT-02 | Must | Done | `services/runtime.py`, `services/commands.py` | `test_hydro_alerts`, `test_node_logic` | See `docs/MQTT_CONTRACT.md` |

## IF-TG

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-TG-01 | Must | Built, not fully verified | `worker.py` | `test_admin_worker` | Tested with a replaced Telegram service. No message was sent with a real bot |

## IF-CAM

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-CAM-01 | Must | Built, not fully verified | `docker-compose.yml`, `cameras/` | `test_cameras` | With 8 views the camera service used 3 % of one core of a development PC, and no extra port is open. Not measured on the Pi or with a real camera |

## NFR-PERF

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-PERF-01 | Must | Built, not fully verified |  |  | 247 ms (p95) for 200 switches on a development PC with 30 simulated nodes, 10 browsers' live connections and 90 days of data. Not measured on the Pi or through Tailscale. With the server limited to 30 % of one core it was 1.3 s, so measure this on the Pi |
| NFR-PERF-02 | Must | Done | `services/hub.py` | `test_hydro_alerts`, `simulator/load.py` | 77 ms (p95) over 30,000 messages on a development PC with 30 simulated nodes, 10 browsers' live connections and 90 days of data. Pages put the values in place without a new request (`lib/live-data.ts`) |
| NFR-PERF-03 | Must | Done | `api/live.py` | `simulator/load.py` | 106 ms current state, 151 ms 30-day chart (p95), 10 users at the same time, on a development PC with 30 simulated nodes, 10 browsers' live connections and 90 days of data. Repeat on the Pi |
| NFR-PERF-04 | Must | Done | `services/runtime.py` | `test_hydro_alerts`, `simulator/load.py` | 50 messages per second for 10 minutes besides 30 simulated nodes: 30,000 of 30,000 processed, none rejected |
| NFR-PERF-05 | Should | Deferred |  |  | Measure on a phone with the Pi |
| NFR-PERF-06 | Must | Built, not fully verified | `docker-compose.yml` |  | About 0.8 GB in use with 30 nodes under load; limits set for each container. The 24-hour test on the Pi was not run |
| NFR-PERF-07 | Must | Built, not fully verified | `services/cameras.py`, `components/live-video.tsx` | `test_cameras` | On a development PC: 8 views at the same time, the 9th refused, start in 2.0 s, less than 1 s of video waiting in the browser, at most 48 MB with 16 cameras. The 20 starts on the Pi were not run |

## NFR-REL

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-REL-01 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | 20 power cuts in the emulator for each: no dosing output was ON after any, and no strong appliance |
| NFR-REL-02 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types. 20 power cuts of the house node: only the lamp with "restore last state" came back |
| NFR-REL-03 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types |
| NFR-REL-04 | Must | Built, not fully verified | `docker-compose.yml` |  | Containers restart by themselves. Not tested with a Pi power cycle |
| NFR-REL-05 | Must | Bench tested | `firmware/components/node_platform/network.cpp` | `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types. Wi-Fi itself cannot run in the emulator |
| NFR-REL-06 | Must | Built, not fully verified | `services/schedules.py`, `scripts/setup-time.sh` | `test_schedules` | The script was tested in a Debian container, not on a Pi. The clock error on the Pi and the nodes is not measured. `CLOCK_TRUSTED=true` is for a server with an RTC |
| NFR-REL-07 | Must | Done | `docker-compose.yml` |  | All services report healthy |
| NFR-REL-08 | Should | Deferred |  |  | Measure in operation |
| NFR-REL-09 | Should | Built, not fully verified | `worker.py` | `test_monitoring` | Needs an account with an outside check service; not tried with one |
| NFR-REL-10 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types |
| NFR-REL-11 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `firmware/house-node`, `firmware/poultry-node` | `test_node_logic`, `test_firmware`, `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types |
| NFR-REL-12 | Must | Bench tested | `firmware/components/node_platform`, `firmware/sdkconfig.defaults` | `qemu_hydro`, `test_farm_firmware`, `qemu_farm` | All three node types. The chip restarts 5 to 7 s after the stop, 6 of 6 times with the network up. The emulator has no output pins, so the OFF level during the reset must be measured on a real board |

## NFR-SEC

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-SEC-01 | Must | Done | `mosquitto/`, `services/mqtt.py` |  | Checked live: anonymous access and topics of other nodes are refused |
| NFR-SEC-02 | Must | Done | `mosquitto/`, `services/mqtt.py` |  | Checked live: anonymous access and topics of other nodes are refused |
| NFR-SEC-03 | Should | Built, not fully verified | `mosquitto/start.sh`, `firmware/components/node_platform/network.cpp` | | Broker checked live: it accepts the right CA and name and refuses another CA and another name. The TLS firmware is built but has not connected to the broker on a real node |
| NFR-SEC-04 | Must | Done | `core/security.py` | `test_auth` |  |
| NFR-SEC-05 | Must | Done | `docker-compose.yml` |  |  |
| NFR-SEC-06 | Must | Built, not fully verified | `docker-compose.yml`, `scripts/setup-monitoring.sh` | | Checked in Docker: neither starts without the profile, and Dozzle refuses access without sign-in. Binding to the Tailscale address is not checked on the Pi. Uptime Kuma's account must be made at once after start |
| NFR-SEC-07 | Must | Partly | `docker-compose.yml`, `cameras/start.sh` |  | Backend, database, Redis and web app have no way out. The camera service has routes to private addresses only; two Internet addresses were refused. nginx and Mosquitto need a network for their ports, which Docker also lets out; block this in the Pi firewall |
| NFR-SEC-08 | Must | Done | `nginx/nginx.conf` |  | Checked live. One HTTP address stays for nodes: signed firmware behind a random link (FR-ADMIN-13). Each phone must trust the local certificate |
| NFR-SEC-09 | Must | Done | `nginx/nginx.conf` |  | Checked live. Each phone must trust the local certificate |
| NFR-SEC-10 | Must | Done | `core/config.py` | `test_auth` |  |
| NFR-SEC-11 | Must | Done | `services/audit.py` | `test_auth`, `test_admin_worker` |  |
| NFR-SEC-12 | Must | Done | `alembic/versions/0001_phase_1.py` |  | Checked live: update and delete are refused |
| NFR-SEC-13 | Must | Done | `core/config.py` | `test_auth` |  |
| NFR-SEC-14 | Must | Deferred |  |  | Set up Tailscale on the Pi |
| NFR-SEC-15 | Should | Done | `docker-compose.yml`, `Dockerfile` |  | Versions pinned and own images run without root. Scanned against osv.dev on 2026-12-17: no critical vulnerability with a fix applies. Some high ones remain, mostly OpenSSL, until the next official images. Scan again before each release |
| NFR-SEC-16 | Must | Done | `services/cameras.py`, `main.py` | `test_cameras` | Checked live: no password in the API, the audit log or the service logs; 401 without sign-in; the camera service cannot be reached from a browser |
| NFR-SEC-17 | Must | Built, not fully verified | `services/cameras.py` | `test_cameras` | Also refuses 172.17 to 172.31, which Docker uses. The installation record for the factory passwords is open |

## NFR-OPS

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-OPS-01 | Must | Done | `docker-compose.yml` |  |  |
| NFR-OPS-02 | Must | Done | `alembic/` |  | `alembic check` reports no difference |
| NFR-OPS-03 | Must | Done | `postgres/backup.sh` | rotation test | 70 nights simulated with `postgres/backup.sh`: 14 daily and 8 weekly copies stay, and a failed night removes nothing |
| NFR-OPS-04 | Must | Done | `README.md` | restore test | Restored with the steps in `README.md` on a development PC: 13.8 million readings, equal row counts, app ready after 2 minutes. Repeat on the Pi |
| NFR-OPS-05 | Should | Built, not fully verified | `offsite/offsite.sh`, `scripts/setup-offsite.sh`, `services/health.py` | `test_monitoring` | Refuses a remote without encryption. Not run against a real second device |
| NFR-OPS-06 | Must | Done | `worker.py` | `test_admin_worker` |  |
| NFR-OPS-07 | Must | Built, not fully verified | `services/runtime.py` | `test_hydro_alerts` | Once per minute in batches. The 24-hour write test was not run |
| NFR-OPS-08 | Should | Built, not fully verified | `docker-compose.yml`, `main.py`, `scripts/setup-monitoring.sh` | `test_monitoring` | Both started in Docker, and all five check addresses answer from inside Uptime Kuma. The 2-minute state change is not measured |
| NFR-OPS-09 | Must | Built, not fully verified | `README.md` |  | Not tried by another person on a Pi |
| NFR-OPS-10 | Should | Partly | `backend/tests/`, `firmware/host/` | `all` | 88 % of backend code with branches. Node logic of the hydroponic, house and poultry nodes: all lines, and 98 % of branches in both directions; the rest are checks for states that the tests cannot produce. Irrigation node: 95 % of lines and 80 % of branches in both directions; irrigation server code 90 % to 98 % |
| NFR-OPS-11 | Must | Done | `core/logs.py` |  |  |
| NFR-OPS-12 | Should | Done | `simulator/` | `test_node_logic`, `test_farm_logic`, `simulator/load.py` | All three node types, with faults. Run with 30 nodes |
| NFR-OPS-13 | Should | Done | `cameras/simulator.yaml`, `docker-compose.yml` |  | Profile `camera-simulator`. All live checks of FR-CAM used it |
