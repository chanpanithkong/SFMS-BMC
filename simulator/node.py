"""Decision logic of one hydroponic node (SRS section 3.4), plus a simple model of its reservoir.

The class has no network or real-time code: call `tick(seconds)` and read `outbox`. The tests drive it
directly, and the same rules are the reference for the ESP32 firmware.
"""
import copy
import random
import uuid
from collections import deque
from datetime import datetime, timedelta, timezone
from math import ceil
from typing import Any, Deque, Dict, List, Optional, Tuple

DEFAULTS: Dict[str, Any] = {
    "programme_mode": "continuous", "day_on_min": 15, "day_off_min": 15, "night_on_min": None, "night_off_min": None,
    "day_start": "06:00", "night_start": "18:00", "ph_min": 5.5, "ph_max": 6.5, "ec_min": 1.2, "ec_max": 1.8,
    "auto_ph": False, "auto_ec": False, "pulse_sec": 2, "lockout_min": 10, "ab_wait_sec": 5, "daily_limit_sec": 60,
    "battery_low_v": 12.0, "ph_reset": 0, "ec_reset": 0, "auto_topup": False, "topup_start_pct": 60, "topup_reset": 0,
}
DOSE_CHANNELS = ("ph_up", "ph_down", "nutrient_a", "nutrient_b")
PLAUSIBLE = {"ph": (3.0, 10.0), "ec": (0.0, 5.0), "solution_temp": (0.0, 50.0), "level": (0.0, 100.0)}
MAX_PULSE_MS = 10_000
WATER_STEADY_SEC = 60
FLOW_FAULT_SEC = 30
SAMPLE_SEC = 30
TOPUP_MAX_SEC, TOPUP_GAP_SEC, TOPUP_FULL_PCT, HIGH_LEVEL_PCT = 600, 3600, 98.0, 95.0  # fixed in firmware (FR-HYDRO-11)
MIN_EFFECT = {"ph": 0.1, "ec": 0.05}
FAULTS = ("tank_low", "pump", "flow_sensor", "ph_sensor", "ec_sensor", "temp_sensor", "level_sensor", "mains_loss", "battery_low",
          "battery_disconnected", "dose_no_effect", "same_buffer", "no_ack", "offline", "ph_high", "ph_low", "ec_high", "ec_low", "temp_high",
          "topup_valve", "high_switch", "high_switch_cut")


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class HydroNode:
    def __init__(self, uid: str, nvs: Optional[Dict[str, Any]] = None, start: Optional[datetime] = None, seed: Optional[int] = None, time_valid: bool = True):
        self.uid = uid
        self.random = random.Random(seed)
        self.nvs: Dict[str, Any] = nvs if nvs is not None else {}
        self.nvs.setdefault("version", 0)
        self.nvs.setdefault("hydro", dict(DEFAULTS))
        self.nvs.setdefault("used_ms", {c: 0 for c in DOSE_CHANNELS})
        self.nvs.setdefault("window_sec", 0.0)  # node operating time inside the current 24 h dosing window
        self.nvs.setdefault("no_effect", {"ph": 0, "ec": 0})
        self.nvs.setdefault("calibration", {})
        self.nvs.setdefault("events", [])
        self.nvs.setdefault("topup_fault", False)
        self.nvs.setdefault("topup_parts", {"topup_valve": True, "high_level": True})  # the firmware takes them from the configuration
        self.faults: set[str] = set()
        self.outbox: Deque[Tuple[str, Dict[str, Any]]] = deque()
        self.start = start or datetime.now(timezone.utc)
        self.time_valid = time_valid
        self.boot_id, self.seq = uuid.uuid4().hex[:8], 0
        self.uptime = 0.0

        # Inputs and outputs. Everything is OFF at boot (NFR-REL-01).
        self.pump = False
        self.reason = "starting"
        self.water_blocked = False
        self.water_steady = 0.0
        self.flow = False
        self.no_flow_sec = 0.0
        self.flow_fault = False
        self.override: Optional[Tuple[str, float]] = None  # ("run" or "pause", seconds left)
        self.maintenance = 0.0
        self.phase_sec = 0.0
        self.phase_on = True

        # Dosing: a full lockout starts at every boot (FR-HYDRO-18)
        self.lockout = self.cfg["lockout_min"] * 60.0
        self.pulse: Optional[Dict[str, Any]] = None
        self.ab_wait: Optional[Dict[str, Any]] = None
        self.out_count = {"ph": 0, "ec": 0}
        self.watching: Dict[str, Optional[Tuple[float, int]]] = {"ph": None, "ec": None}  # reading before a dose, wanted direction
        self.refused: set[str] = set()

        # Top-up valve: one fill per hour, counted from boot too (FR-HYDRO-11)
        self.topup_on = False
        self.topup_sec = 0.0
        self.topup_wait = float(TOPUP_GAP_SEC)

        self.water = {"ph": 6.0, "ec": 1.5, "solution_temp": 24.0, "level": 82.0}
        self.battery_v = 13.4
        self.readings: Dict[str, Dict[str, Any]] = {}
        self.sample_in = 2.0
        self.state_in = 0.0
        self.heartbeat_in = 0.0
        self.last_key: Any = None
        self.seen_commands: Deque[str] = deque(maxlen=50)
        self._event("boot", {"reason": "power_on"})

    # ---- helpers ----
    @property
    def cfg(self) -> Dict[str, Any]:
        return self.nvs["hydro"]

    @property
    def now(self) -> datetime:
        return self.start + timedelta(seconds=self.uptime)

    @property
    def tank_ok(self) -> bool:
        return "tank_low" not in self.faults

    def _send(self, topic: str, body: Dict[str, Any]) -> None:
        self.outbox.append((topic, {"v": 1, "ts": iso(self.now), **body}))

    def _event(self, kind: str, data: Dict[str, Any]) -> None:
        """Records stay in NVS until the transport confirms them, at most 500 (FR-HYDRO-22)."""
        self.seq += 1
        self.nvs["events"].append({"v": 1, "ts": iso(self.now), "event_id": f"{self.boot_id}-{self.seq}", "type": kind, "data": data})
        del self.nvs["events"][:-500]

    def restart(self) -> "HydroNode":
        """The same node after a power cut: only NVS survives."""
        node = HydroNode(self.uid, copy.deepcopy(self.nvs), self.now, time_valid=self.time_valid)
        node.faults, node.water = set(self.faults), dict(self.water)
        return node

    # ---- main loop ----
    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        self.nvs["window_sec"] += dt
        if self.nvs["window_sec"] >= 86400:
            self.nvs["window_sec"] -= 86400
            self.nvs["used_ms"] = {c: 0 for c in DOSE_CHANNELS}
            self.refused.clear()
        self._model(dt)
        self._circulation(dt)
        self._flow(dt)
        self._dosing(dt)
        self.sample_in -= dt
        if self.sample_in <= 0:
            self.sample_in = SAMPLE_SEC
            self._sample()
        self._topup(dt)
        if self.topup_on:
            self._fill(dt)
        self._report(dt)

    def _model(self, dt: float) -> None:
        """Slow drift of the solution, so the charts and automatic dosing have something to show."""
        hours = dt / 3600
        self.water["ph"] += (0.06 + self.random.uniform(-0.3, 0.3)) * hours
        self.water["ec"] += (-0.03 + self.random.uniform(-0.1, 0.1)) * hours
        warm = 26.0 if 9 <= (self.now.hour + 7) % 24 < 18 else 23.5
        self.water["solution_temp"] += (warm - self.water["solution_temp"]) * min(1.0, hours * 0.3)
        self.water["level"] = max(5.0, self.water["level"] - 0.15 * hours)
        target = 11.4 if "battery_low" in self.faults else 12.6 if "mains_loss" in self.faults else 13.4
        self.battery_v += (target - self.battery_v) * min(1.0, dt / 10)

    @property
    def room(self) -> bool:
        """High-level contact closed: below the high level. `high_switch` keeps it closed; a cut cable reads full."""
        if "high_switch_cut" in self.faults:
            return False
        return "high_switch" in self.faults or self.water["level"] < HIGH_LEVEL_PCT

    def _fill(self, dt: float) -> None:
        if "topup_valve" not in self.faults:
            self.water["level"] = min(100.0, self.water["level"] + 0.1 * dt)

    def _programme_on(self, dt: float) -> bool:
        c = self.cfg
        if c["programme_mode"] == "continuous":
            self.phase_on, self.phase_sec = True, 0.0
            return True
        night = False
        if self.time_valid and c.get("night_on_min"):  # without valid time the day values apply (FR-HYDRO-01)
            local = (self.now + timedelta(hours=7)).strftime("%H:%M")
            day, dark = c["day_start"], c["night_start"]
            night = not (day <= local < dark) if day < dark else dark <= local < day
        on, off = (c["night_on_min"], c["night_off_min"]) if night else (c["day_on_min"], c["day_off_min"])
        self.phase_sec += dt
        if self.phase_sec >= (on if self.phase_on else off) * 60:
            self.phase_on, self.phase_sec = not self.phase_on, 0.0
        return self.phase_on

    def _circulation(self, dt: float) -> None:
        planned = self._programme_on(dt)
        if self.maintenance > 0:
            self.maintenance = max(0.0, self.maintenance - dt)
            if self.maintenance == 0:
                self._event("maintenance", {"result": "ended"})
        if self.override:
            kind, left = self.override
            self.override = (kind, left - dt) if left - dt > 0 else None
        # The float must report water for 60 s without a break before the pump may start again (FR-HYDRO-05)
        if not self.tank_ok:
            self.water_blocked, self.water_steady = True, 0.0
        elif self.water_blocked:
            self.water_steady += dt
            if self.water_steady >= WATER_STEADY_SEC:
                self.water_blocked = False
        if self.water_blocked:
            on, reason = False, "tank_low"
        elif self.maintenance > 0:
            on, reason = False, "maintenance"
        elif self.override and self.override[0] == "pause":
            on, reason = False, "paused"
        elif self.override:
            on, reason = True, "manual_run"
        else:
            on, reason = planned, "running" if planned else "off_interval"
        if (on, reason) != (self.pump, self.reason):
            if reason != "off_interval" and self.reason != "off_interval":
                self._event("circulation", {"result": "started" if on else "stopped", "reason": reason})
            self.pump, self.reason = on, reason

    def _flow(self, dt: float) -> None:
        self.flow = self.pump and not self.faults & {"pump", "flow_sensor"}
        if self.pump and not self.flow:
            self.no_flow_sec += dt
            if self.no_flow_sec >= FLOW_FAULT_SEC and not self.flow_fault:
                self.flow_fault = True  # the pump output stays ON (FR-HYDRO-07)
                self._event("fault", {"reason": "flow"})
        else:
            self.no_flow_sec = 0.0
            if self.flow:
                self.flow_fault = False

    # ---- top-up valve (FR-HYDRO-11) ----
    def _topup_fitted(self) -> bool:
        return all(self.nvs["topup_parts"].values())

    def _topup(self, dt: float) -> None:
        c = self.cfg
        self.topup_wait = max(0.0, self.topup_wait - dt)
        level = self.readings.get("level", {})
        value = level.get("value") if level.get("quality") == "good" else None
        if self.topup_on:
            self.topup_sec += dt
            if not self.room or (value is not None and value >= TOPUP_FULL_PCT):
                self._end_topup("full")
            elif self.topup_sec >= TOPUP_MAX_SEC:
                self._end_topup("timeout")
            elif not c["auto_topup"] or not self._topup_fitted() or self.maintenance > 0:
                self._end_topup("stopped")
            return
        if (not c["auto_topup"] or not self._topup_fitted() or self.nvs["topup_fault"] or self.maintenance > 0 or self.topup_wait > 0
                or not self.room or value is None or value >= c["topup_start_pct"]):
            return
        self.topup_on, self.topup_sec, self.topup_wait = True, 0.0, float(TOPUP_GAP_SEC)
        self._event("topup", {"result": "started", "level": round(value, 1)})

    def _end_topup(self, result: str) -> None:
        self.topup_on = False
        if result == "timeout":
            self.nvs["topup_fault"] = True
        level = self.readings.get("level", {})
        self._event("topup", {"result": result, "duration_sec": ceil(self.topup_sec),
                              "level": round(level["value"], 1) if level.get("quality") == "good" else None})

    def topup_state(self) -> str:
        if not self.cfg["auto_topup"] or not self._topup_fitted():
            return "off"
        if self.nvs["topup_fault"]:
            return "fault"
        if self.topup_on:
            return "filling"
        return "waiting" if self.topup_wait > 0 else "ready"

    # ---- measurement ----
    def _measure(self, metric: str) -> Tuple[Optional[float], str]:
        broken = {"ph": "ph_sensor", "ec": "ec_sensor", "solution_temp": "temp_sensor", "level": "level_sensor"}[metric]
        if broken in self.faults:
            return None, "fault"
        noise = {"ph": 0.02, "ec": 0.01, "solution_temp": 0.05, "level": 0.2}[metric]
        samples = sorted(self.water[metric] + self.random.gauss(0, noise) for _ in range(5))
        value = samples[2]
        forced = {"ph": {"ph_high": 7.2, "ph_low": 4.8}, "ec": {"ec_high": 2.4, "ec_low": 0.8}, "solution_temp": {"temp_high": 33.0}}.get(metric, {})
        for fault, fixed in forced.items():
            if fault in self.faults:
                value = fixed
        low, high = PLAUSIBLE[metric]
        return (round(value, 2), "good") if low <= value <= high else (None, "fault")

    def _sample(self) -> None:
        for metric in PLAUSIBLE:
            value, quality = self._measure(metric)
            self.readings[metric] = {"metric": metric, "value": value, "quality": quality}
        self._send("telemetry", {"readings": list(self.readings.values())})
        self._count_out_of_range()

    def _count_out_of_range(self) -> None:
        c = self.cfg
        for loop in ("ph", "ec"):
            reading = self.readings[loop]
            if reading["quality"] != "good":
                self.out_count[loop] = 0
                continue
            value = reading["value"]
            # High EC is never corrected by dosing (FR-HYDRO-17)
            out = value < c["ec_min"] if loop == "ec" else not c["ph_min"] <= value <= c["ph_max"]
            self.out_count[loop] = self.out_count[loop] + 1 if out else 0

    # ---- dosing ----
    def block_reason(self, loop: Optional[str]) -> Optional[str]:
        """Why no dosing output may be ON now (FR-HYDRO-19)."""
        if self.maintenance > 0:
            return "maintenance_active"
        if not self.tank_ok or self.water_blocked:
            return "tank_low"
        if not self.pump or not self.flow:
            return "dosing_blocked"
        if loop and (f"{loop}_sensor" in self.faults or self.readings.get(loop, {}).get("quality") != "good"):
            return "sensor_fault"
        return None

    @staticmethod
    def loop_of(channel: str) -> str:
        return "ph" if channel.startswith("ph") else "ec"

    def _over_limit(self, channel: str, ms: int) -> bool:
        return self.nvs["used_ms"][channel] + ms > self.cfg["daily_limit_sec"] * 1000

    def _start_pulse(self, channel: str, ms: int, trigger: str, then: Optional[str] = None) -> None:
        self.pulse = {"channel": channel, "ms": ms, "left": float(ms), "trigger": trigger, "then": then, "done": 0.0,
                      "ph": self.readings.get("ph", {}).get("value"), "ec": self.readings.get("ec", {}).get("value")}

    def _end_pulse(self, result: str) -> None:
        p, self.pulse = self.pulse, None
        assert p is not None
        if result == "done" and p["then"]:
            self.ab_wait = {"left": float(self.cfg["ab_wait_sec"]), "channel": p["then"], "ms": p["ms"], "trigger": p["trigger"]}
        else:
            self.ab_wait = None
            self.lockout = self.cfg["lockout_min"] * 60.0
        self.out_count = {"ph": 0, "ec": 0}
        self._event("dose", {"channel": p["channel"], "duration_ms": round(p["done"]), "trigger": p["trigger"], "result": result,
                             "ph": p["ph"], "ec": p["ec"], "lockout_sec": ceil(self.lockout)})

    def _dosing(self, dt: float) -> None:
        if self.pulse:
            reason = self.block_reason(self.loop_of(self.pulse["channel"]))
            if reason:
                return self._end_pulse("interrupted")
            step = min(self.pulse["left"], dt * 1000)
            self.pulse["left"] -= step
            self.pulse["done"] += step
            self.nvs["used_ms"][self.pulse["channel"]] += round(step)
            self._effect(self.pulse["channel"], step / 1000)
            if self.pulse["left"] <= 0:
                self._end_pulse("done")
            return None
        if self.ab_wait:
            if self.block_reason("ec"):
                self.ab_wait, self.lockout = None, self.cfg["lockout_min"] * 60.0
                self._event("dosing_blocked", {"channel": "nutrient_b", "reason": "dosing_blocked"})
                return None
            self.ab_wait["left"] -= dt
            if self.ab_wait["left"] <= 0:
                wait, self.ab_wait = self.ab_wait, None
                self._start_pulse(wait["channel"], wait["ms"], wait["trigger"])
            return None
        if self.lockout > 0:
            self.lockout = max(0.0, self.lockout - dt)
            return None
        self._judge_effect()
        return self._automatic()

    def _judge_effect(self) -> None:
        """Five doses in a row without a clear change stop this kind of dosing (FR-HYDRO-20)."""
        for loop, before in self.watching.items():
            reading = self.readings.get(loop, {})
            if before is None or reading.get("quality") != "good":
                continue
            value, direction = before
            moved = (reading["value"] - value) * direction
            self.watching[loop] = None
            self.nvs["no_effect"][loop] = 0 if moved >= MIN_EFFECT[loop] else self.nvs["no_effect"][loop] + 1
            if self.nvs["no_effect"][loop] >= 5:
                self._event("fault", {"reason": f"{loop}_dosing_no_effect"})

    def _automatic(self) -> None:
        c, ms = self.cfg, min(self.cfg["pulse_sec"] * 1000, MAX_PULSE_MS)
        for loop in ("ph", "ec"):  # pH first, then nutrients
            if not c[f"auto_{loop}"] or self.nvs["no_effect"][loop] >= 5 or self.out_count[loop] < 3 or self.block_reason(loop):
                continue
            value = self.readings[loop]["value"]
            if loop == "ph":
                channels = ["ph_down"] if value > c["ph_max"] else ["ph_up"]
            else:
                channels = ["nutrient_a", "nutrient_b"]
            over = [ch for ch in channels if self._over_limit(ch, ms)]
            if over:
                for channel in set(over) - self.refused:
                    self._event("dosing_blocked", {"channel": channel, "reason": "daily_limit"})
                self.refused.update(over)
                continue
            self.watching[loop] = (value, -1 if channels[0] == "ph_down" else 1)
            self._start_pulse(channels[0], ms, "auto", channels[1] if len(channels) > 1 else None)
            return

    def _effect(self, channel: str, seconds: float) -> None:
        if "dose_no_effect" in self.faults:
            return
        metric, change = {"ph_up": ("ph", 0.09), "ph_down": ("ph", -0.09), "nutrient_a": ("ec", 0.03), "nutrient_b": ("ec", 0.03)}[channel]
        self.water[metric] += change * seconds

    # ---- reports ----
    def limited(self) -> List[str]:
        limit = self.cfg["daily_limit_sec"] * 1000
        return [c for c in DOSE_CHANNELS if self.nvs["used_ms"][c] >= limit or c in self.refused]

    def _loop_state(self, loop: str) -> Dict[str, Any]:
        auto = bool(self.cfg[f"auto_{loop}"])
        reason = self.block_reason(loop)
        if self.nvs["no_effect"][loop] >= 5:
            state, reason = "no_effect", None
        elif not auto:
            state, reason = "off", None
        elif reason:
            state = "blocked"
        else:
            state = "lockout" if self.lockout > 0 else "ready"
        return {"auto": auto, "state": state, "reason": reason}

    def state(self) -> Dict[str, Any]:
        remaining = self.override[1] if self.override else self.maintenance or (WATER_STEADY_SEC - self.water_steady if self.water_blocked and self.tank_ok else None)
        battery = "disconnected" if "battery_disconnected" in self.faults else "low" if self.battery_v < self.cfg["battery_low_v"] else "ok"
        return {
            "config_version": self.nvs["version"],
            "maintenance_sec": ceil(self.maintenance),
            "circulation": {"on": self.pump, "state": self.reason, "remaining_sec": ceil(remaining) if remaining else None},
            "flow": self.flow,
            "flow_fault": self.flow_fault,
            "tank": "ok" if self.tank_ok else "low",
            "supply": {"mains": "mains_loss" not in self.faults, "battery": battery, "battery_v": None if battery == "disconnected" else round(self.battery_v, 1)},
            "dosing": {"ph": self._loop_state("ph"), "ec": self._loop_state("ec"), "active": self.pulse["channel"] if self.pulse else None,
                       "lockout_sec": ceil(self.lockout), "used_ms": dict(self.nvs["used_ms"]), "limited": self.limited()},
            "topup": {"state": self.topup_state(), "fill_sec": ceil(self.topup_sec) if self.topup_on else None,
                      "wait_sec": ceil(self.topup_wait) if not self.topup_on and self.topup_wait > 0 else None},
        }

    def _report(self, dt: float) -> None:
        self.state_in -= dt
        state = self.state()
        key = (state["config_version"], state["maintenance_sec"] > 0, state["circulation"]["on"], state["circulation"]["state"], state["flow"],
               state["flow_fault"], state["tank"], state["supply"]["mains"], state["supply"]["battery"], str(state["dosing"]["ph"]),
               str(state["dosing"]["ec"]), state["dosing"]["active"], state["dosing"]["lockout_sec"] > 0, tuple(state["dosing"]["limited"]),
               state["topup"]["state"])
        if key != self.last_key or self.state_in <= 0:
            self.last_key, self.state_in = key, 30.0
            self._send("state", state)
        self.heartbeat_in -= dt
        if self.heartbeat_in <= 0:
            self.heartbeat_in = 30.0
            self._send("heartbeat", {"rssi": self.random.randint(-72, -55), "uptime_sec": int(self.uptime), "free_heap": 182000,
                                     "firmware": "sim-1.0.0", "restart_reason": "power_on"})

    # ---- messages from the server ----
    def on_config(self, body: Dict[str, Any]) -> None:
        if body.get("v") != 1 or not isinstance(body.get("hydro"), dict) or body.get("version") == self.nvs["version"]:
            return
        old, new = self.cfg, {**self.cfg, **body["hydro"]}
        if new["ph_min"] >= new["ph_max"] or new["ec_min"] >= new["ec_max"]:
            return
        for loop in ("ph", "ec"):
            if new[f"{loop}_reset"] != old[f"{loop}_reset"]:  # an admin re-enabled dosing
                self.nvs["no_effect"][loop], self.watching[loop] = 0, None
        if new["daily_limit_sec"] != old["daily_limit_sec"]:
            self.refused.clear()
        if new["topup_reset"] != old["topup_reset"]:  # an admin checked the valve and enabled top-up again
            self.nvs["topup_fault"] = False
        if isinstance(body.get("channels"), dict):
            self.nvs["topup_parts"] = {name: name in body["channels"] for name in self.nvs["topup_parts"]}
        self.nvs["hydro"], self.nvs["version"] = new, body["version"]
        self._report(0)

    def on_command(self, body: Dict[str, Any], retained: bool = False) -> None:
        """Expired, retained and repeated commands are ignored (IF-MQTT-02)."""
        cmd_id = body.get("cmd_id")
        try:
            expires = datetime.fromisoformat(str(body["expires_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            return
        if retained or body.get("v") != 1 or not cmd_id or cmd_id in self.seen_commands or expires < self.now:
            return
        self.seen_commands.append(cmd_id)
        reason, data = self._execute(body.get("channel"), body.get("action"), body.get("params") or {})
        if "no_ack" not in self.faults:
            self._send("ack", {"cmd_id": cmd_id, "result": "rejected" if reason else "ok", "reason": reason, "data": data})
        self._circulation(0)
        self._report(0)

    def _execute(self, channel: Any, action: Any, params: Dict[str, Any]) -> Tuple[Optional[str], Dict[str, Any]]:
        seconds = params.get("duration_sec")
        valid = isinstance(seconds, (int, float)) and not isinstance(seconds, bool)
        if (channel, action) == ("circulation", "resume"):
            self.override = None
            return None, {}
        if channel == "circulation" and action in ("run", "pause"):
            if not valid or not 60 <= seconds <= (3600 if action == "run" else 1800):
                return "duration_out_of_range", {}
            if self.maintenance > 0:
                return "maintenance_active", {}
            if action == "run" and (self.water_blocked or not self.tank_ok):
                return "tank_low", {}
            self.override = (action, float(seconds))
            return None, {}
        if (channel, action) == ("node", "maintenance"):
            if not valid or not (seconds == 0 or 300 <= seconds <= 7200):
                return "duration_out_of_range", {}
            if seconds or self.maintenance:
                self._event("maintenance", {"result": "started" if seconds else "ended", "duration_sec": seconds})
            self.maintenance, self.override = float(seconds), None
            return None, {}
        if channel in DOSE_CHANNELS and action == "dose":
            if not valid or not 1 <= seconds <= MAX_PULSE_MS / 1000:
                return "duration_out_of_range", {}
            reason = self.block_reason(self.loop_of(channel))
            if reason:
                return reason, {}
            if self.lockout > 0 or self.pulse or self.ab_wait:
                return "dosing_lockout", {}
            if self._over_limit(channel, round(seconds * 1000)):
                return "daily_limit", {}
            self._start_pulse(channel, round(seconds * 1000), "manual")
            return None, {}
        if channel in ("ph", "ec") and action == "calibrate":
            return self._calibrate(channel, params.get("point"))
        return "rejected", {}

    def _calibrate(self, probe: str, point: Any) -> Tuple[Optional[str], Dict[str, Any]]:
        if f"{probe}_sensor" in self.faults:
            return "sensor_fault", {}
        points = {"ph": ("ph7", "ph4"), "ec": ("dry", "standard")}[probe]
        if point not in points:
            return "rejected", {}
        ideal = {"ph7": 1500.0, "ph4": 2030.0, "dry": 2.0, "standard": 820.0}
        raw = round((ideal[points[0]] if "same_buffer" in self.faults else ideal[point]) + self.random.uniform(-3, 3), 1)
        store = self.nvs["calibration"].setdefault(probe, {})
        # The probe is in a test liquid now; its value must not start a dose
        if self.pulse:
            return "dosing_lockout", {}
        self.ab_wait, self.lockout, self.out_count[probe] = None, self.cfg["lockout_min"] * 60.0, 0
        if point == points[0]:
            store["pending"] = raw
            return None, {"point": point, "raw_mv": raw, "complete": False}
        if "pending" not in store:
            return "calibration_order", {}
        if abs(raw - store["pending"]) < 100:
            return "calibration_points_too_close", {}
        result = {f"{points[0]}_mv": store.pop("pending"), f"{points[1]}_mv": raw}
        store.update(result)
        self._event("calibration", {"result": "ok", "probe": probe, **result})
        return None, {"point": point, "raw_mv": raw, "complete": True, "calibration": result}
