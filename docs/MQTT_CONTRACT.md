# MQTT contract, version 1

This document is for the node firmware. It describes what the backend accepts, and what `firmware/hydro-node` and `simulator/node.py` do. The rules come from section 4.3 of the [SRS](SRS.md); the models are in `backend/app/services/runtime.py`.

## Connection

| Item | Value |
| --- | --- |
| Address | Port 1883 of the Pi |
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
   "limited": []}}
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

### `ack` (QoS 1, within 5 s of a command)

```json
{"v": 1, "ts": "2026-12-17T01:30:00Z", "cmd_id": "b7c1", "result": "rejected", "reason": "tank_low", "data": {}}
```

`result` is `ok` or `rejected`. Reasons that the app can translate: `tank_low`, `maintenance_active`, `duration_out_of_range`, `dosing_lockout`, `daily_limit`, `dosing_blocked`, `sensor_fault`, `calibration_order`, `calibration_points_too_close`. Any other reason is shown as a general refusal.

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
