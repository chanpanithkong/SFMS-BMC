# MQTT contract, version 1

This document is for the node firmware. It describes what the backend accepts, and what the firmware in `firmware/` and the simulated nodes in `simulator/` do. House and poultry nodes have their own messages under [House and poultry nodes](#house-and-poultry-nodes). The rules come from section 4.3 of the [SRS](SRS.md); the models are in `backend/app/services/runtime.py`.

## Connection

| Item | Value |
| --- | --- |
| Address | Port 1883 of the Pi, or 8883 with TLS when `MQTT_LAN_PORT=8883` (NFR-SEC-03). With TLS the node checks the broker's certificate against `nginx/certs/ca.crt`, so the address it uses must be a name or IP address in that certificate. |
| Username and client ID | The device ID, for example `hydro-1` |
| Password | Shown once when an admin registers the device |
| Session | Clean, keep-alive 30 s |
| Last will | Topic `status`, `{"v":1,"status":"offline"}`, QoS 1, retained |
| Reconnect | Random wait of 1 s to 60 s |

A node may publish only its own `status`, `heartbeat`, `telemetry`, `state`, `event` and `ack` topics, and read only its own `cmd` and `config`. Every topic starts with `shf/v1/{uid}/`.

All messages are UTF-8 JSON of at most 4 KB with `"v": 1`. All except `status` have `"ts"` in UTC, for example `2026-12-17T01:30:00Z`. Messages that do not match are dropped and counted on the Devices page.

## Node to server

### `status` (QoS 1, retained)

```json
{"v": 1, "status": "online"}
```

### `heartbeat` (QoS 0, every 30 s)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "rssi": -61, "uptime_sec": 3600, "free_heap": 182000, "firmware": "1.0.0", "restart_reason": "power_on"}
```

`restart_reason` is `power_on`, `restart`, `watchdog`, `crash`, `low_voltage` or `unknown`.

### `telemetry` (QoS 0, every 30 s)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "readings": [
  {"metric": "ph", "value": 5.92, "quality": "good"},
  {"metric": "ec", "value": 1.48, "quality": "good"},
  {"metric": "solution_temp", "value": 24.1, "quality": "good"},
  {"metric": "level", "value": null, "quality": "fault"}
]}
```

| Metric | Unit | Plausible range |
| --- | --- | --- |
| `ph` | pH | 3.0 to 10.0 |
| `ec` | mS/cm at 25 °C | 0.0 to 5.0 |
| `solution_temp` | °C | 0 to 50 |
| `level` | % | 0 to 100 |

Outside this range, or when the sensor does not answer, send `"value": null, "quality": "fault"`. The firmware does the same for a pH or EC probe that was never calibrated, and for EC when there is no valid temperature. Parts that are disabled are left out.

### `state` (QoS 1, retained, at every change and at least once a minute)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "config_version": 4, "maintenance_sec": 0,
 "circulation": {"on": true, "state": "running", "remaining_sec": null},
 "flow": true, "flow_fault": false, "tank": "ok",
 "supply": {"mains": true, "battery": "ok", "battery_v": 13.4},
 "dosing": {
   "ph": {"auto": true, "state": "lockout", "reason": null},
   "ec": {"auto": false, "state": "off", "reason": null},
   "active": null, "lockout_sec": 540,
   "used_ms": {"ph_up": 0, "ph_down": 2000, "nutrient_a": 0, "nutrient_b": 0},
   "limited": []},
 "topup": {"state": "waiting", "fill_sec": null, "wait_sec": 1800}}
```

| Field | Values |
| --- | --- |
| `config_version` | The `version` of the configuration that the node has saved and applied |
| `circulation.state` | `running`, `off_interval`, `manual_run`, `paused`, `tank_low`, `maintenance`, `starting` |
| `tank` | `ok`, `low` |
| `supply.battery` | `ok`, `low`, `disconnected` |
| `dosing.*.state` | `off`, `ready`, `lockout`, `blocked`, `no_effect` |
| `dosing.*.reason` | With `blocked`: `maintenance_active`, `tank_low`, `dosing_blocked`, `sensor_fault`, or `storage` when the node cannot save the dosing total |
| `dosing.active` | The channel that is ON now, or `null` |
| `dosing.limited` | Channels that have reached their daily limit |
| `topup.state` | `off` (not enabled, or the valve or high-level switch is not fitted), `ready`, `waiting` (one fill per hour, also after a restart), `filling`, `fault` (a fill reached 600 s; stays until an admin enables top-up again). `fill_sec` while filling, `wait_sec` while waiting (FR-HYDRO-11). |

### `event` (QoS 1)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "event_id": "a3f0-118", "type": "dose",
 "data": {"channel": "ph_down", "duration_ms": 2000, "trigger": "auto", "result": "done", "ph": 6.71, "ec": 1.48, "lockout_sec": 600}}
```

`event_id` must be unique for the node and stay the same when the record is sent again; the server stores it once. `ts` is the time of the event, not of sending. Keep at least 100 records while offline.

| `type` | `data` |
| --- | --- |
| `dose` | `channel`, `duration_ms`, `trigger` (`manual`, `auto`), `result` (`done`, `interrupted`), `ph`, `ec`, `lockout_sec` |
| `dosing_blocked` | `channel`, `reason` |
| `circulation` | `result` (`started`, `stopped`), `reason` (a `circulation.state` value) |
| `calibration` | `probe` (`ph`, `ec`), `result`, and the two measured values: `ph7_mv` and `ph4_mv`, or `dry_mv` and `standard_mv` |
| `maintenance` | `result` (`started`, `ended`), `duration_sec` |
| `fault` | `reason`: `flow`, `ph_dosing_no_effect`, `ec_dosing_no_effect` |
| `boot` | `reason` |
| `topup` | `result` (`started`, `full`, `timeout`, `stopped`), `level`, and at the end `duration_sec` |

### `ack` (QoS 1, within 5 s of a command)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "cmd_id": "b7c1", "result": "rejected", "reason": "tank_low", "data": {}}
```

`result` is `ok` or `rejected`. Reasons that the app can translate: `tank_low`, `maintenance_active`, `duration_out_of_range`, `dosing_lockout`, `daily_limit`, `dosing_blocked`, `sensor_fault`, `calibration_order`, `calibration_points_too_close`, `failsafe_active`. Any other reason is shown as a general refusal.

## Server to node

### `cmd` (QoS 1, not retained)

```json
{"v": 1, "cmd_id": "b7c1", "issued_at": "2026-12-17T01:30:00Z", "expires_at": "2026-12-17T01:30:10Z",
 "channel": "circulation", "action": "run", "params": {"duration_sec": 600}}
```

Ignore a command that is retained, expired, or has a `cmd_id` that was already used. A node without a valid clock ignores every command.

| `channel` | `action` | `params` |
| --- | --- | --- |
| `circulation` | `run` | `duration_sec` 60 to 3600 |
| `circulation` | `pause` | `duration_sec` 60 to 1800 |
| `circulation` | `resume` | none |
| `ph_up`, `ph_down`, `nutrient_a`, `nutrient_b` | `dose` | `duration_sec` 1 to 10 |
| `ph` | `calibrate` | `point`: `ph7`, then `ph4` |
| `ec` | `calibrate` | `point`: `dry`, then `standard` |
| `node` | `maintenance` | `duration_sec` 300 to 7200, or 0 to end it |

Every accepted `calibrate` starts the mixing lockout again, because the probe is in a test liquid. The answer carries `data`: `point`, `raw_mv`, `complete`, and after the second point `calibration` with both values.

### `config` (QoS 1, retained)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "version": 4, "type": "hydroponic_node",
 "channels": {"circulation": "gpio23", "ph": "gpio34"},
 "hydro": {"programme_mode": "continuous", "ph_min": 5.5, "ph_max": 6.5, "auto_ph": false, "ph_reset": 0, "ec_reset": 0}}
```

The example is shortened. `channels` holds every enabled sensor and output, and `hydro` every zone setting; `HydroSettings` in `backend/app/services/hydro.py` lists the names, limits and defaults.

1. Check all values. Keep the old configuration when one is outside its limits.
2. Save the new configuration in NVS.
3. Only then report its `version` as `config_version` in `state`.
4. `channels` must hold `float` and `circulation`. The firmware accepts only `gpioN` channels; it refuses `expN` and `adcN`. After a change of channels it restarts.
5. A higher `ph_reset` or `ec_reset` than the saved one means that an admin has enabled dosing again after `no_effect`.

## House and poultry nodes

Connection, `status`, `heartbeat`, `ack`, the rules for `cmd` and the steps for `config` are the same as above.

### `state`

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "config_version": 3, "maintenance_sec": 0, "time_valid": true,
 "outputs": {
   "fan": {"on": true, "source": "hot", "remaining_sec": null},
   "heat_lamp": {"on": false, "source": "air_hot", "remaining_sec": null},
   "lights": {"on": false, "source": "override", "remaining_sec": 3540}},
 "failsafes": ["fan_hot", "air_hot"], "setpoint": 32.0, "probes": ["28ff641e0c160301", "28ff641e0c160302"]}
```

| Field | Values |
| --- | --- |
| `outputs` | One entry for each enabled output. The key is its channel in commands |
| `outputs.*.source`, house | `boot`, `restored`, `command`, `button`, `timer`, `maintenance` |
| `outputs.*.source`, poultry | `auto`, `override`, `hot`, `air_sensor`, `brooder_probe`, `brooder_hot`, `air_hot`, `no_time`, `disabled`, `maintenance` |
| `outputs.*.remaining_sec` | Time until the node switches or returns to automatic control, or `null` |
| `outputs.*.cutoff` | Only for an appliance: `true` after a stop at its maximum runtime, until the next ON |
| `failsafes` | Poultry: `fan_hot`, `air_sensor`, `brooder_probe`, `brooder_hot`, `air_hot` |
| `setpoint` | Poultry: the heat lamp target of today, with the brooding programme |
| `probes` | Poultry: ROM addresses of the DS18B20 probes that the node has found since its start, 16 small hexadecimal digits |

### `telemetry` of a poultry node

| Metric | Unit | Plausible range |
| --- | --- | --- |
| `temperature` | °C | -10 to 60 |
| `humidity` | % | 0 to 100 |
| `brooder_temp`, `water_temp` | °C | -10 to 80. The power-on value of 85 °C and -127 °C are faults |

### Extra `event` types

| `type` | `data` |
| --- | --- |
| `output` | `channel`, `result` (`on`, `off`), `source` (`button`) |
| `cutoff` | `channel`, `result` (`off`), `duration_sec`. Raises an alert |
| `failsafe` | `channel` (a name from `failsafes`), `result` (`started`, `ended`) |
| `setpoint` | `day`, `from`, `to`: the brooding programme changed the heat lamp target |

### `cmd`

| Node | `channel` | `action` | `params` |
| --- | --- | --- | --- |
| House | `lamp_N`, `fan_N` | `on` | `duration_sec` is optional |
| House | `appliance_N` | `on` | `duration_sec` is optional, at most `max_runtime_sec`. A second ON never extends a run |
| House | any output | `off` | none |
| Poultry | `fan`, `heat_lamp`, `lights` | `on`, `off` | `duration_sec` 60 to 43200, always |
| Poultry | `fan`, `heat_lamp`, `lights` | `auto` | none |
| Both | `node` | `maintenance` | `duration_sec` 300 to 7200, or 0 to end it |

A poultry node refuses with `failsafe_active`: fan OFF while the coop is too hot, and heat lamp ON while `brooder_probe`, `brooder_hot` or `air_hot` is active.

### `config`

A house node gets `"type": "house_node"` and its outputs. `kind` is `lamp`, `fan` or `appliance`; `restore` and `button` are left out when they are not used:

```json
{"channels": {"lamp_1": "gpio23", "appliance_2": "gpio27"},
 "house": {"outputs": {"lamp_1": {"kind": "lamp", "restore": true, "button": "gpio32"},
                       "appliance_2": {"kind": "appliance", "max_runtime_sec": 3600}}}}
```

A poultry node gets `"type": "poultry_node"` and all values of `PoultrySettings` in `backend/app/services/farm.py` under `poultry`. `lights_on` and the days of the brooding programme are in Phnom Penh time.

What the firmware does with them:

- A house node applies new outputs and pins without a restart. It refuses the configuration when an output has no `gpioN` channel, when a pin is used twice, or when an appliance has no `max_runtime_sec` from 60 to 7200.
- A poultry node restarts when a pin changes. `temperature` and `humidity` must be `i2c`, `brooder_temp` and `water_temp` must have the same pin, and `temperature` and `fan` cannot be missing.
- When `brooder_probe` is `null`, the node takes the first probe and stores this choice. If that probe breaks, the heat lamp stays OFF until an admin chooses another one. The water probe never takes over this job by itself.

## Irrigation nodes

Connection, `status`, `heartbeat`, `ack`, maintenance mode and the steps for `config` are the same as above. Bed valves are numbered `bed_1` to `bed_12` and probes `moisture_1` to `moisture_6`. A number is never used twice on one node, so old records stay clear.

### `state`

```json
{"v": 1, "ts": "2026-12-18T23:10:00Z", "config_version": 4, "maintenance_sec": 0, "time_valid": true,
 "outputs": {
   "pump": {"on": true, "source": "irrigation", "remaining_sec": null},
   "main_valve": {"on": true, "source": "irrigation", "remaining_sec": null},
   "bed_1": {"on": true, "source": "irrigation", "remaining_sec": 540}},
 "irrigation": {"source": "pump", "tank": "ok", "flow": true, "leak": false, "rain": false, "rain_hold_sec": 0,
   "beds": {"bed_1": {"state": "watering", "trigger": "manual", "remaining_sec": 540, "used_sec": 60, "moisture": 31.5},
            "bed_2": {"state": "queued", "trigger": "timer", "remaining_sec": 900, "used_sec": 0, "moisture": null}}}}
```

| Field | Values |
| --- | --- |
| `irrigation.source` | `pump` or `mains`, from the configuration |
| `irrigation.tank` | `ok`, `low`, or `null` without a float switch. With `low` the pump is OFF and no bed starts; water must read for 60 s before runs are allowed again |
| `irrigation.flow`, `rain` | `true`, `false`, or `null` when the sensor is not fitted |
| `irrigation.leak` | `true` after 60 s of flow while every bed valve is closed, `false` again after 60 s without it, or `null` without a flow sensor. Maintenance mode does not count |
| `irrigation.rain_hold_sec` | Time left in which timed and moisture starts are skipped after rain |
| `beds.*.state` | `idle`, `queued`, `opening`, `watering`, `closing`, `soaking` (the pause of cycle and soak) |
| `beds.*.trigger` | `timer`, `moisture`, `manual`, `schedule` |
| `beds.*.used_sec` | Watering time today, against the daily limit. Pauses do not count |

### `telemetry`

`moisture_N` in %, from the probe's calibration (default dry 2800, wet 1200 raw). A reading below −10 % or above 110 %, which is also what a cut cable gives, has `quality` `fault`.

### Extra `event` types

| `type` | `data` |
| --- | --- |
| `irrigation` | `channel`, `trigger`, `result` (`done`, `stopped`, `run_limit`, `daily_limit`, `tank_low`, `no_flow`, `interrupted`, `skipped`, `skipped_rain`), `minutes`, `planned_min`, `moisture_before`, `moisture_after`, and `reason` when there is one |
| `calibration` | `channel` (`moisture_N`), `result` `dry` with the `raw` reading, then `complete` with the raw `dry` and `wet` values. The `ack` of the wet step carries `complete` and `calibration` {`dry`, `wet`}, which the server stores on the probe |

### `cmd`

| `channel` | `action` | `params` |
| --- | --- | --- |
| `bed_N` | `run` (or `on`) | `duration_sec` 60 to 3600, always; `trigger` `schedule` from a schedule. The node ends the run at the bed's run limit and daily limit |
| `bed_N` | `stop` (or `off`) | none |
| `irrigation` | `stop_all` | none |
| `moisture_N` | `calibrate` | `point` `dry` (in air), then `wet` (in water) |

Refusals: `duration_out_of_range`, `already_running`, `tank_low`, `daily_limit`, `rain_hold` (a schedule while it rains), `maintenance_active`, `updating`, `sensor_fault` (calibration of a probe that does not answer), `calibration_order` (wet before dry), `calibration_points_too_close` (dry and wet less than 410 raw apart).

### `config`

`"type": "irrigation_node"`, the channels of every fitted part, and under `irrigation` the zone settings and one entry for each enabled bed (the bed settings of `backend/app/services/irrigation.py`, start times in Phnom Penh time):

```json
{"channels": {"pump": "gpio23", "main_valve": "gpio22", "float": "gpio33", "moisture_1": "gpio34", "bed_1": "gpio16"},
 "irrigation": {"source": "pump", "beds_at_once": 1, "rain_hold_h": 6,
   "beds": {"bed_1": {"mode": "moisture_timer", "probe": "moisture_1", "run_limit_min": 30, "daily_limit_min": 60,
                      "times": [{"at": "06:00", "days": [1, 2, 3, 4, 5, 6, 7], "minutes": 15}],
                      "start_pct": 35, "stop_pct": 55, "rest_min": 120, "from": "05:00", "to": "19:00",
                      "cycle_on_min": 0, "cycle_off_min": 10}}}}
```

The node refuses a configuration with a pump source but no pump or float switch, more than one bed at a time on a pump, a moisture mode without a probe, a probe used by two beds, or a value outside the ranges of SRS Appendix B. A new water source stops every run first. A pin change makes the node restart with every output OFF.

## New firmware

The command goes to `channel` `node` with the `action` `update` (FR-ADMIN-13):

```json
{"version": "1.3.0", "size": 983040, "port": 80, "path": "/api/node-firmware/<random>"}
```

1. The node refuses it with `older_version`, `updating` or `rejected`, or answers `ok` and loads `http://<address of the Pi>:<port><path>`. The link works for 10 minutes.
2. The node itself checks the signature, the project name and the version in the image. Plain HTTP is enough, because only a signed image is used.
3. It restarts. The new firmware has 100 s to connect to the broker and to read every sensor that worked before. Otherwise the old firmware starts again.

During all of this, `state.update` is `downloading` or `checking`, dosing is blocked with the reason `updating`, and a strong appliance is OFF and refuses ON. At other times the field is missing.

The `event` type `update` has `result`, `version` and, after a problem, `reason`:

| `result` | `reason` |
| --- | --- |
| `started`, `installed` | |
| `failed`: nothing was installed | `download`, `signature`, `not_firmware`, `wrong_device_type`, `older_version`, `other_version`, `storage` |
| `rolled_back`: the old firmware runs again | `start_failed` (crash or power cut), `no_server`, `self_check` |

The simulated nodes refuse this command.
