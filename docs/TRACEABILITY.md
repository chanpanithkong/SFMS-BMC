# Traceability: requirement to code and test

SRS version 1.6, phases 1 and 3 in part. 176 requirements. Code paths are inside `backend/app`, `frontend-web/src` or the repository root; tests are in `backend/tests`, and `test_firmware` and `qemu_test` in `firmware/hydro-node/host`.

| State | Meaning | All | `Must` |
| --- | --- | ---: | ---: |
| Done | Built and checked by a test or in the running system | 61 | 58 |
| Built, not fully verified | Built, but a check named in the note is still open | 19 | 19 |
| Bench tested | Server and firmware built. The firmware code is checked on a PC and in the ESP32 emulator; the check on the real node is open | 27 | 26 |
| Partly | Part of the requirement is built | 6 | 3 |
| Deferred | Not built; the reason is in the note | 63 | 46 |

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
| FR-AUTH-10 | Could | Deferred |  |  | Could: two-factor sign-in |

## FR-HOUSE

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-HOUSE-01 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-02 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-03 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-04 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-05 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-06 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-07 | Could | Deferred |  |  | Phase 2 |
| FR-HOUSE-08 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-09 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-10 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-11 | Must | Deferred |  |  | Phase 2 |
| FR-HOUSE-12 | Should | Deferred |  |  | Phase 2 |
| FR-HOUSE-13 | Should | Deferred |  |  | Phase 2 |

## FR-POULTRY

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-POULTRY-01 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-02 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-03 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-04 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-05 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-06 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-07 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-08 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-09 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-10 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-11 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-12 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-13 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-14 | Should | Deferred |  |  | Phase 2 |
| FR-POULTRY-15 | Must | Deferred |  |  | Phase 2 |
| FR-POULTRY-16 | Must | Deferred |  |  | Phase 2 |

## FR-HYDRO

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-HYDRO-01 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-02 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | 20 power cuts in the emulator: circulation ran again after 11 s at most. After a watchdog restart with the network up: 26 s at most in 6 tries |
| FR-HYDRO-03 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-04 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `docs/HYDRO_NODE.md` | `test_firmware` | An open contact reads as low water. The wiring itself is open |
| FR-HYDRO-05 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-06 | Must | Done | `services/runtime.py` | `test_hydro_alerts` |  |
| FR-HYDRO-07 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server side done. The pulse counter input has not run yet |
| FR-HYDRO-08 | Must | Bench tested | `api/live.py`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server and screens done, checked live |
| FR-HYDRO-25 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server side done. The battery input has not run yet |
| FR-HYDRO-09 | Must | Bench tested | `services/rules.py`, `firmware/hydro-node/components/hydro_core` | `test_hydro_alerts`, `test_firmware`, `qemu_test` | Alerts done. The DS18B20 driver compiles but has not run with a sensor |
| FR-HYDRO-10 | Should | Bench tested | `services/hydro.py`, `hydroponics/[id]/page.tsx`, `firmware/hydro-node/components/hydro_core` | `test_hydro_alerts`, `test_firmware`, `qemu_test` | Percent and litres shown. The serial level sensor driver compiles but has not run with a sensor |
| FR-HYDRO-11 | Could | Deferred |  |  | Could: automatic top-up valve |
| FR-HYDRO-12 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Accuracy needs the real probes and test liquids |
| FR-HYDRO-13 | Must | Bench tested | `api/live.py`, `components/hydro-dialogs.tsx`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server and guided screen done |
| FR-HYDRO-14 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-15 | Must | Done | `services/rules.py`, `services/alerts.py` | `test_hydro_alerts` |  |
| FR-HYDRO-16 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-17 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-18 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-19 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` |  |
| FR-HYDRO-20 | Must | Bench tested | `firmware/hydro-node/components/hydro_core`, `services/runtime.py` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server side done |
| FR-HYDRO-21 | Must | Bench tested | `api/live.py`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_hydro_alerts`, `test_firmware`, `qemu_test` | Server and screens done, checked live |
| FR-HYDRO-22 | Must | Done | `services/runtime.py` | `test_node_logic`, `test_hydro_alerts` | The 100-record buffer runs in the simulator |
| FR-HYDRO-23 | Must | Done | `hydroponics/[id]/page.tsx`, `components/charts.tsx` |  | Checked in the browser. The 30-day chart was not viewed with 30 days of data |
| FR-HYDRO-24 | Must | Done | `api/live.py`, `services/commands.py` | `test_node_logic`, `test_hydro_alerts` | Storage in NVS is phase 3 |
| FR-HYDRO-26 | Must | Done | `services/runtime.py`, `hydroponics/page.tsx` | `test_hydro_alerts` | 4 simulated zones ran together |

## FR-SCHED

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-SCHED-01 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-02 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-03 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-04 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-05 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-06 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-07 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-08 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-09 | Must | Deferred |  |  | Phase 2 |
| FR-SCHED-10 | Should | Deferred |  |  | Phase 2 |
| FR-SCHED-11 | Should | Deferred |  |  | Phase 2 |
| FR-SCHED-12 | Must | Deferred |  |  | Phase 2 |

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
| FR-ALERT-13 | Must | Partly | `services/rules.py` | `test_hydro_alerts` | Hydroponic and server rules done. Poultry, `high_power` and schedule rules come with phase 2 |
| FR-ALERT-14 | Should | Done | `services/alerts.py` | `test_hydro_alerts` |  |
| FR-ALERT-15 | Could | Deferred |  |  | Could: quiet hours |

## FR-I18N

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| FR-I18N-01 | Must | Done | `middleware.ts`, `i18n/` |  | Checked in the browser |
| FR-I18N-02 | Must | Built, not fully verified | `components/app-shell.tsx` |  | The switch exists on every page; keeping the page was not tested step by step |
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
| FR-ADMIN-03 | Must | Partly | `admin/devices/page.tsx` | `test_admin_worker` | Names, channel and on/off. Other output types and safety classes come with phase 2 |
| FR-ADMIN-04 | Must | Done | `admin/zones/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-05 | Must | Done | `admin/alert-rules/page.tsx` | `test_hydro_alerts`, `test_admin_worker` |  |
| FR-ADMIN-06 | Must | Done | `admin/users/page.tsx` | `test_auth` |  |
| FR-ADMIN-07 | Must | Done | `admin/audit-log/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-08 | Should | Done | `admin/audit-log/page.tsx` | `test_admin_worker` |  |
| FR-ADMIN-09 | Must | Done | `services/health.py`, `admin/system/page.tsx` | `test_admin_worker` | CPU temperature can only be read on the Pi |
| FR-ADMIN-10 | Must | Done | `services/health.py`, `admin/system/page.tsx` | `test_admin_worker` | CPU temperature can only be read on the Pi |
| FR-ADMIN-11 | Must | Done | `services/health.py` | `test_admin_worker` |  |
| FR-ADMIN-12 | Should | Done | `admin/devices/page.tsx` |  |  |
| FR-ADMIN-13 | Should | Deferred |  |  | Should, phase 3: firmware update |
| FR-ADMIN-14 | Must | Bench tested | `components/hydro-dialogs.tsx`, `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Server and screen done, with the isolator warning |

## IF-UI

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| IF-UI-01 | Must | Built, not fully verified | `components/` |  | Checked at 360 px in Khmer and at 1024 and 1280 px. 768 and 1920 px not checked |
| IF-UI-02 | Must | Built, not fully verified | `app/manifest.ts`, `components/live.tsx` |  | Banner and disabled controls within 5 s checked. Installing on a phone not tested |
| IF-UI-03 | Must | Built, not fully verified | `components/ui.tsx` |  | 44 px controls and keyboard dialogs built. No accessibility scan was run |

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

## NFR-PERF

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-PERF-01 | Must | Built, not fully verified |  |  | Command to ACK: 94 ms (p95) on a development PC with a simulated node. Not measured on the Pi or through Tailscale |
| NFR-PERF-02 | Must | Built, not fully verified | `services/hub.py` | `test_hydro_alerts` | Not measured |
| NFR-PERF-03 | Must | Built, not fully verified | `api/live.py` |  | 10 ms current state, 33 ms chart (p95) on a development PC with about 9 days of data |
| NFR-PERF-04 | Must | Built, not fully verified | `services/runtime.py` | `test_hydro_alerts` | A short burst is tested. The 10-minute test was not run |
| NFR-PERF-05 | Should | Deferred |  |  | Measure on a phone with the Pi |
| NFR-PERF-06 | Must | Built, not fully verified | `docker-compose.yml` |  | About 0.3 GB in use with 4 nodes; limits set for each container |

## NFR-REL

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-REL-01 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Dosing only. 20 power cuts in the emulator, no dosing output ON after any |
| NFR-REL-02 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Hydroponic part only |
| NFR-REL-03 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Hydroponic part only |
| NFR-REL-04 | Must | Built, not fully verified | `docker-compose.yml` |  | Containers restart by themselves. Not tested with a Pi power cycle |
| NFR-REL-05 | Must | Bench tested | `firmware/hydro-node/main/network.cpp` | `test_firmware`, `qemu_test` | Hydroponic node only. Wi-Fi itself cannot run in the emulator |
| NFR-REL-06 | Must | Deferred |  |  | Schedules are phase 2. Time service on the Pi is described in the README |
| NFR-REL-07 | Must | Done | `docker-compose.yml` |  | All services report healthy |
| NFR-REL-08 | Should | Deferred |  |  | Measure in operation |
| NFR-REL-09 | Should | Deferred |  |  | Should: off-site monitor |
| NFR-REL-10 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Hydroponic part only |
| NFR-REL-11 | Must | Bench tested | `firmware/hydro-node/components/hydro_core` | `test_node_logic`, `test_firmware`, `qemu_test` | Hydroponic node only |
| NFR-REL-12 | Must | Bench tested | `firmware/hydro-node/main/app_main.cpp`, `firmware/hydro-node/sdkconfig.defaults` | `qemu_test` | Hydroponic node only. The chip restarts 5 to 7 s after the stop, 6 of 6 times with the network up. The emulator has no output pins, so the OFF level during the reset must be measured on a real board |

## NFR-SEC

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-SEC-01 | Must | Done | `mosquitto/`, `services/mqtt.py` |  | Checked live: anonymous access and topics of other nodes are refused |
| NFR-SEC-02 | Must | Done | `mosquitto/`, `services/mqtt.py` |  | Checked live: anonymous access and topics of other nodes are refused |
| NFR-SEC-03 | Should | Deferred |  |  | Should: MQTT over TLS |
| NFR-SEC-04 | Must | Done | `core/security.py` | `test_auth` |  |
| NFR-SEC-05 | Must | Done | `docker-compose.yml` |  |  |
| NFR-SEC-06 | Must | Deferred |  |  | Monitoring tools are not included yet |
| NFR-SEC-07 | Must | Partly | `docker-compose.yml` |  | Backend, database, Redis and web app have no way out. nginx and Mosquitto need a network for their ports, which Docker also lets out; block this in the Pi firewall |
| NFR-SEC-08 | Must | Done | `nginx/nginx.conf` |  | Checked live. Each phone must trust the local certificate |
| NFR-SEC-09 | Must | Done | `nginx/nginx.conf` |  | Checked live. Each phone must trust the local certificate |
| NFR-SEC-10 | Must | Done | `core/config.py` | `test_auth` |  |
| NFR-SEC-11 | Must | Done | `services/audit.py` | `test_auth`, `test_admin_worker` |  |
| NFR-SEC-12 | Must | Done | `alembic/versions/0001_phase_1.py` |  | Checked live: update and delete are refused |
| NFR-SEC-13 | Must | Done | `core/config.py` | `test_auth` |  |
| NFR-SEC-14 | Must | Deferred |  |  | Set up Tailscale on the Pi |
| NFR-SEC-15 | Should | Partly | `docker-compose.yml`, `Dockerfile` |  | Versions pinned and own images run without root. No image or dependency scan was run |

## NFR-OPS

| ID | Priority | State | Code | Tests | Note |
| --- | --- | --- | --- | --- | --- |
| NFR-OPS-01 | Must | Done | `docker-compose.yml` |  |  |
| NFR-OPS-02 | Must | Done | `alembic/` |  | `alembic check` reports no difference |
| NFR-OPS-03 | Must | Built, not fully verified | `postgres/backup.sh` |  | A backup was made. The rotation was not run over time |
| NFR-OPS-04 | Must | Built, not fully verified | `README.md` |  | Restored on the development PC with equal row counts. Not timed on a clean Pi |
| NFR-OPS-05 | Should | Deferred |  |  | Should: copy to a second device |
| NFR-OPS-06 | Must | Done | `worker.py` | `test_admin_worker` |  |
| NFR-OPS-07 | Must | Built, not fully verified | `services/runtime.py` | `test_hydro_alerts` | Once per minute in batches. The 24-hour write test was not run |
| NFR-OPS-08 | Should | Deferred |  |  | Monitoring tools are not included yet |
| NFR-OPS-09 | Must | Built, not fully verified | `README.md` |  | Not tried by another person on a Pi |
| NFR-OPS-10 | Should | Partly | `backend/tests/`, `firmware/hydro-node/host/` | `all` | 85 % of backend code with branches. Node logic: all lines, and 98 % of branches in both directions; the rest are checks for states that the tests cannot produce |
| NFR-OPS-11 | Must | Done | `core/logs.py` |  |  |
| NFR-OPS-12 | Should | Partly | `simulator/` | `test_node_logic` | Hydroponic nodes with 19 faults. House and poultry nodes come with phase 2. Run with 4 nodes, not 30 |
