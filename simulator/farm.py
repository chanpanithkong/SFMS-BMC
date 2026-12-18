"""Decision logic of the house node and the poultry node (SRS sections 3.2 and 3.3).

Like `node.py`, these classes have no network or real-time code and are the reference for the ESP32 firmware.
"""
import copy
import random
import uuid
from collections import deque
from datetime import date, datetime, timedelta, timezone
from math import ceil
from typing import Any, Deque, Dict, List, Optional, Tuple

from simulator.node import iso

LOCAL = timedelta(hours=7)
MAX_HIGH_POWER_SEC = 7200  # fixed in firmware (FR-HOUSE-09)
MAX_TIMER_SEC = 86400
Answer = Tuple[Optional[str], Dict[str, Any]]


def number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class BaseNode:
    """Messages, records and maintenance mode: the same for both node types."""

    section = ""  # name of the settings in the configuration message
    defaults: Dict[str, Any] = {}

    def __init__(self, uid: str, nvs: Optional[Dict[str, Any]] = None, start: Optional[datetime] = None, seed: Optional[int] = None, time_valid: bool = True):
        self.uid, self.random = uid, random.Random(seed)
        self.nvs: Dict[str, Any] = nvs if nvs is not None else {}
        for key, value in (("version", 0), (self.section, copy.deepcopy(self.defaults)), ("channels", {}), ("events", [])):
            self.nvs.setdefault(key, value)
        self.start, self.uptime, self.time_valid = start or datetime.now(timezone.utc), 0.0, time_valid
        self.boot_id, self.seq = uuid.uuid4().hex[:8], 0
        self.faults: set[str] = set()
        self.outbox: Deque[Tuple[str, Dict[str, Any]]] = deque()
        self.maintenance = self.state_in = self.heartbeat_in = 0.0
        self.last_key: Any = None
        self.seen_commands: Deque[str] = deque(maxlen=50)
        self._event("boot", {"reason": "power_on"})

    @property
    def cfg(self) -> Dict[str, Any]:
        return self.nvs[self.section]

    @property
    def now(self) -> datetime:
        return self.start + timedelta(seconds=self.uptime)

    def restart(self, time_valid: Optional[bool] = None) -> "BaseNode":
        """The same node after a power cut: only NVS survives."""
        node = type(self)(self.uid, copy.deepcopy(self.nvs), self.now, time_valid=self.time_valid if time_valid is None else time_valid)
        node.faults = set(self.faults)
        return node

    def _send(self, topic: str, body: Dict[str, Any]) -> None:
        self.outbox.append((topic, {"v": 1, "ts": iso(self.now), **body}))

    def _event(self, kind: str, data: Dict[str, Any]) -> None:
        self.seq += 1
        self.nvs["events"].append({"v": 1, "ts": iso(self.now), "event_id": f"{self.boot_id}-{self.seq}", "type": kind, "data": data})
        del self.nvs["events"][:-500]

    # ---- main loop ----
    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        if self.maintenance > 0:
            self.maintenance = max(0.0, self.maintenance - dt)
            if self.maintenance == 0:
                self._event("maintenance", {"result": "ended"})
        self._control(dt)
        self._report(dt)

    def _control(self, dt: float) -> None:
        raise NotImplementedError

    def _state(self) -> Dict[str, Any]:
        raise NotImplementedError

    def report_key(self) -> Any:
        """More of the state whose change is reported at once."""
        return None

    def state(self) -> Dict[str, Any]:
        return {"config_version": self.nvs["version"], "maintenance_sec": ceil(self.maintenance), "time_valid": self.time_valid, **self._state()}

    def _report(self, dt: float) -> None:
        self.state_in -= dt
        state = self.state()
        # A change is reported at once. Running timers alone are no change: they go out every 30 s.
        key = repr([state["config_version"], self.maintenance > 0, self.time_valid, state.get("failsafes"), state.get("probes"), state.get("setpoint"),
                    {k: {**v, "remaining_sec": v["remaining_sec"] is not None} for k, v in state["outputs"].items()}, self.report_key()])
        if key != self.last_key or self.state_in <= 0:
            self.last_key, self.state_in = key, 30.0
            self._send("state", state)
        self.heartbeat_in -= dt
        if self.heartbeat_in <= 0:
            self.heartbeat_in = 30.0
            self._send("heartbeat", {"rssi": self.random.randint(-72, -55), "uptime_sec": int(self.uptime), "free_heap": 190000,
                                     "firmware": "sim-1.0.0", "restart_reason": "power_on"})

    # ---- messages from the server ----
    def on_config(self, body: Dict[str, Any]) -> None:
        new = body.get(self.section)
        if body.get("v") != 1 or not isinstance(new, dict) or body.get("version") == self.nvs["version"]:
            return
        new = {**self.cfg, **new}
        if not self._valid(new):
            return
        self.nvs.update({self.section: new, "channels": body.get("channels") or {}, "version": body["version"]})
        self._apply()
        self._control(0)
        self._report(0)

    def _valid(self, settings: Dict[str, Any]) -> bool:
        raise NotImplementedError

    def _apply(self) -> None:
        pass

    def on_command(self, body: Dict[str, Any], retained: bool = False) -> None:
        """Expired, retained and repeated commands are ignored (IF-MQTT-02)."""
        cmd_id = body.get("cmd_id")
        try:
            expires = datetime.fromisoformat(str(body["expires_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            return
        if retained or body.get("v") != 1 or not cmd_id or cmd_id in self.seen_commands or expires < self.now or not self.time_valid:
            return
        self.seen_commands.append(cmd_id)
        channel, action, params = body.get("channel"), body.get("action"), body.get("params") or {}
        data: Dict[str, Any] = {}
        if (channel, action) == ("node", "maintenance"):
            reason = self._maintenance(params.get("duration_sec"))
        elif self.maintenance > 0 and action != "off":
            reason = "maintenance_active"
        else:
            reason, data = self._execute(channel, action, params)
        self._control(0)
        if "no_ack" not in self.faults:
            self._send("ack", {"cmd_id": cmd_id, "result": "rejected" if reason else "ok", "reason": reason, "data": data})
        self._report(0)

    def _maintenance(self, seconds: Any) -> Optional[str]:
        if not number(seconds) or not (seconds == 0 or 300 <= seconds <= 7200):
            return "duration_out_of_range"
        if seconds or self.maintenance:
            self._event("maintenance", {"result": "started" if seconds else "ended", "duration_sec": seconds})
        self.maintenance = float(seconds)
        if seconds:
            self._maintenance_started()
        return None

    def _maintenance_started(self) -> None:
        pass

    def _execute(self, channel: Any, action: Any, params: Dict[str, Any]) -> Answer:
        raise NotImplementedError


# ---------------------------------------------------------------- house
KINDS = ("lamp", "fan", "appliance")


class HouseNode(BaseNode):
    """Lamps, fans and high-power appliances. Air conditioners wait for their models (OI-07).

    Configuration: {"outputs": {key: {"kind", "max_runtime_sec", "restore"}}}. A push-button toggles its lamp or fan.
    """

    section, defaults = "house", {"outputs": {}}
    FAULTS = ("no_ack", "offline")

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.nvs.setdefault("last", {})  # last state of the outputs, for "restore last state"
        self.outputs: Dict[str, Dict[str, Any]] = {}
        self._apply()

    def _valid(self, settings: Dict[str, Any]) -> bool:
        outputs = settings.get("outputs")
        return isinstance(outputs, dict) and all(
            o.get("kind") in KINDS and (o["kind"] != "appliance" or (number(o.get("max_runtime_sec")) and 60 <= o["max_runtime_sec"] <= MAX_HIGH_POWER_SEC))
            for o in outputs.values())

    def _apply(self) -> None:
        wanted = self.cfg["outputs"]
        for key in [k for k, o in self.outputs.items() if k not in wanted or o["kind"] != wanted[k]["kind"]]:
            del self.outputs[key]
        for key, spec in wanted.items():
            if key not in self.outputs:
                # Everything starts OFF. Only a lamp or fan may come back to its last state (NFR-REL-01, NFR-REL-02)
                on = spec["kind"] in ("lamp", "fan") and bool(spec.get("restore")) and bool(self.nvs["last"].get(key))
                self.outputs[key] = {"kind": spec["kind"], "on": on, "left": None, "source": "restored" if on else "boot", "cutoff": False, "full": False}
            elif spec["kind"] == "appliance" and self.outputs[key]["on"]:
                self.outputs[key]["left"] = min(self.outputs[key]["left"], spec["max_runtime_sec"])  # a lower limit applies at once

    def _set(self, key: str, on: bool, source: str, seconds: Optional[float] = None) -> None:
        self.outputs[key].update(on=on, source=source, left=float(seconds) if on and seconds else None, cutoff=False, full=False)
        self.nvs["last"][key] = on and not seconds  # a timed run is not restored: the end of its timer would be lost

    def press(self, key: str) -> None:
        """Local push-button (FR-HOUSE-12)."""
        if self.outputs.get(key, {}).get("kind") in ("lamp", "fan") and self.maintenance <= 0:
            self._set(key, not self.outputs[key]["on"], "button")
            self._event("output", {"channel": key, "result": "on" if self.outputs[key]["on"] else "off", "source": "button"})
            self._report(0)

    def _maintenance_started(self) -> None:
        for key, output in self.outputs.items():
            if output["on"]:
                self._set(key, False, "maintenance")

    def _control(self, dt: float) -> None:
        for key, output in self.outputs.items():
            if output["on"] and output["left"] is not None:
                output["left"] -= dt
                if output["left"] <= 0:
                    full = output["full"]
                    self._set(key, False, "timer")
                    if full:
                        output["cutoff"] = True
                        self._event("cutoff", {"channel": key, "result": "off", "duration_sec": self.cfg["outputs"][key]["max_runtime_sec"]})

    def _execute(self, channel: Any, action: Any, params: Dict[str, Any]) -> Answer:
        output = self.outputs.get(channel) if isinstance(channel, str) else None
        if output is None or action not in ("on", "off"):
            return "rejected", {}
        kind, seconds = output["kind"], params.get("duration_sec")
        if action == "off":
            self._set(channel, False, "command")
            return None, {}
        limit = self.cfg["outputs"][channel]["max_runtime_sec"] if kind == "appliance" else MAX_TIMER_SEC
        if seconds is not None and (not number(seconds) or not 1 <= seconds <= limit):
            return "duration_out_of_range", {}
        if kind == "appliance":
            if output["on"]:
                return None, {"already_on": True, "remaining_sec": ceil(output["left"])}  # never extends a run (FR-HOUSE-10)
            self._set(channel, True, "command", seconds or limit)
            output["full"] = seconds is None  # a chosen duration is a planned end, not a cut-off
            return None, {"remaining_sec": ceil(output["left"])}
        self._set(channel, True, "command", seconds)
        return None, {}

    def _state(self) -> Dict[str, Any]:
        return {"outputs": {key: {"on": o["on"], "source": o["source"], "remaining_sec": ceil(o["left"]) if o["left"] else None,
                                  **({"cutoff": o["cutoff"]} if o["kind"] == "appliance" else {})}
                            for key, o in self.outputs.items()}}


# ---------------------------------------------------------------- poultry
CUT_OFF = 38.0  # fixed in firmware (FR-POULTRY-09)
SENSOR_FAULT_SEC = 60
SAMPLE_SEC = 5
PUBLISH_SEC = 30
PLAUSIBLE = {"temperature": (-10.0, 60.0), "humidity": (0.0, 100.0), "brooder_temp": (-10.0, 80.0), "water_temp": (-10.0, 80.0)}


class PoultryNode(BaseNode):
    """Coop climate, heat lamp and lighting programme."""

    section = "poultry"
    defaults = {"fan_on": 32.0, "fan_off": 30.0, "fan_on_fault": True, "lamp_setpoint": 32.0, "lights_on": "05:00", "light_hours": 16,
                "brooder_probe": None, "water_probe": None, "brooding_enabled": False, "brooding_start": None, "brooding_steps": []}
    FAULTS = ("ambient_sensor", "brooder_probe", "water_probe", "brooder_85", "hot", "cool", "brooder_hot", "no_time", "no_ack", "offline")

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.nvs.setdefault("probes", {"brooder": None, "water": None})
        self.nvs.setdefault("setpoint", None)  # last value of the brooding programme, for a start without valid time
        self.air = {"temperature": 29.0, "humidity": 70.0}
        self.probes: Dict[str, float] = {"28ff64a1b2c30401": 31.5, "28ff64a1b2c30402": 27.0}  # ROM address -> temperature
        self.readings: Dict[str, Optional[float]] = {m: None for m in PLAUSIBLE}
        self.bad_for = 0.0
        self.fan_rule = self.lamp_rule = False
        self.overrides: Dict[str, Optional[Tuple[bool, float]]] = {"fan": None, "heat_lamp": None, "lights": None}
        self.on = {k: False for k in self.overrides}
        self.source = {k: "auto" for k in self.overrides}
        self.failsafes: List[str] = []
        self.model = True  # the simulated coop changes by itself; the rule tests switch this off
        self.sample_in, self.publish_in = 0.0, 2.0

    def restart(self, time_valid: Optional[bool] = None) -> "PoultryNode":
        node = super().restart(time_valid)
        node.air, node.probes, node.model = dict(self.air), dict(self.probes), self.model
        return node

    def _valid(self, s: Dict[str, Any]) -> bool:
        return (all(number(s[k]) for k in ("fan_on", "fan_off", "lamp_setpoint", "light_hours")) and s["fan_off"] <= s["fan_on"] - 0.5
                and 20 <= s["lamp_setpoint"] <= 35 and 0 <= s["light_hours"] <= 24)

    # ---- inputs ----
    def _roms(self) -> Dict[str, Optional[str]]:
        """Which probe has which job. Without a choice, the first probe is the brooder probe.

        The node stores this choice. If it chose again after a restart with a broken brooder probe, the heat lamp
        would follow the water temperature and could overheat the chicks.
        """
        found, stored = sorted(self.probes), self.nvs["probes"]
        if not self.cfg["brooder_probe"] and stored["brooder"] in (None, self.cfg["water_probe"]):
            stored["brooder"] = next((r for r in found if r != self.cfg["water_probe"]), None)
        brooder = self.cfg["brooder_probe"] or stored["brooder"]
        if not self.cfg["water_probe"] and (stored["water"] == brooder or stored["water"] not in found):
            other = next((r for r in found if r != brooder), None)
            stored["water"] = other if other or stored["water"] == brooder else stored["water"]
        water = self.cfg["water_probe"] or stored["water"]
        return {"brooder_temp": brooder, "water_temp": water if water != brooder else None}

    def _simulate(self, dt: float) -> None:
        share, hour = min(1.0, dt / 600), (self.now + LOCAL).hour
        outside = 36.5 if "hot" in self.faults else 20.0 if "cool" in self.faults else 31.0 if 10 <= hour < 17 else 26.5
        self.air["temperature"] += (outside - (1.5 if self.on["fan"] else 0) - self.air["temperature"]) * share + self.random.uniform(-0.02, 0.02)
        self.air["humidity"] = min(95.0, max(40.0, self.air["humidity"] + self.random.uniform(-0.1, 0.1)))
        roms = self._roms()
        targets = {"brooder_temp": 40.0 if "brooder_hot" in self.faults else self.air["temperature"] + (8 if self.on["heat_lamp"] else 0),
                   "water_temp": self.air["temperature"] - 2}
        for metric, target in targets.items():
            if roms[metric] in self.probes:
                self.probes[roms[metric]] += (target - self.probes[roms[metric]]) * share

    def _sample(self) -> None:
        roms = self._roms()
        raw: Dict[str, Optional[float]] = {m: None if "ambient_sensor" in self.faults else v for m, v in self.air.items()}
        for metric, fault in (("brooder_temp", "brooder_probe"), ("water_temp", "water_probe")):
            raw[metric] = None if fault in self.faults else self.probes.get(roms[metric] or "")
        if "brooder_85" in self.faults:
            raw["brooder_temp"] = 85.0
        for metric, value in raw.items():
            low, high = PLAUSIBLE[metric]
            self.readings[metric] = value if value is not None and low <= value <= high else None  # -127 and 85 are outside (FR-POULTRY-03)

    # ---- rules ----
    def setpoint(self) -> float:
        """Heat-lamp setpoint for the age of the flock (FR-POULTRY-14). The first day has the number 1."""
        c = self.cfg
        if not c["brooding_enabled"] or not c["brooding_start"] or not c["brooding_steps"]:
            return c["lamp_setpoint"]
        if not self.time_valid:
            return self.nvs["setpoint"] or c["lamp_setpoint"]
        day = ((self.now + LOCAL).date() - date.fromisoformat(c["brooding_start"])).days + 1
        steps = sorted(c["brooding_steps"], key=lambda s: s["day"])
        value = next((s["setpoint"] for s in reversed(steps) if s["day"] <= day), steps[0]["setpoint"])
        if value != self.nvs["setpoint"]:
            self._event("setpoint", {"result": "changed", "from": self.nvs["setpoint"], "to": value, "day": day})
            self.nvs["setpoint"] = value
        return value

    def lights_planned(self) -> bool:
        """Without valid time the lights stay OFF (FR-POULTRY-11)."""
        if not self.time_valid:
            return False
        local, (hour, minute) = self.now + LOCAL, map(int, self.cfg["lights_on"].split(":"))
        since = (local.hour * 3600 + local.minute * 60 + local.second - hour * 3600 - minute * 60) % 86400
        return since < self.cfg["light_hours"] * 3600

    def _control(self, dt: float) -> None:
        if "no_time" in self.faults:
            self.time_valid = False
        if self.model and dt:
            self._simulate(dt)
        self.sample_in -= dt
        if self.sample_in <= 0:
            self.sample_in = SAMPLE_SEC
            self._sample()
        for key, override in self.overrides.items():
            if override:
                self.overrides[key] = (override[0], override[1] - dt) if override[1] - dt > 0 else None

        c, air, brooder, setpoint = self.cfg, self.readings["temperature"], self.readings["brooder_temp"], self.setpoint()
        failsafes = []
        if air is None:
            self.bad_for += dt  # a short gap keeps the last decision
        else:
            self.bad_for = 0.0
            self.fan_rule = air > c["fan_on"] or (self.fan_rule and air >= c["fan_off"])
        lost = self.bad_for >= SENSOR_FAULT_SEC
        if lost:
            self.fan_rule = False
            failsafes.append("air_sensor")
        if self.fan_rule:
            failsafes.append("fan_hot")
        self._drive("fan", self.fan_forced(lost), "hot" if self.fan_rule else "air_sensor" if self.fan_forced(lost) else "auto")

        if brooder is not None:
            self.lamp_rule = brooder <= setpoint - 1 or (self.lamp_rule and brooder < setpoint + 1)
        blocked = "brooder_probe" if brooder is None else "brooder_hot" if brooder > CUT_OFF else "air_hot" if self.fan_rule else None
        if blocked:
            self.lamp_rule, self.overrides["heat_lamp"] = False, None  # a manual ON does not come back afterwards
            failsafes.append(blocked)
        self._drive("heat_lamp", self.lamp_rule, blocked or "auto")
        self._drive("lights", self.lights_planned(), "auto" if self.time_valid else "no_time")

        for name in sorted(set(failsafes) ^ set(self.failsafes)):
            self._event("failsafe", {"channel": name, "result": "started" if name in failsafes else "ended"})
        self.failsafes = failsafes
        self.publish_in -= dt
        if self.publish_in <= 0:
            self.publish_in = PUBLISH_SEC
            water = self._roms()["water_temp"]
            self._send("telemetry", {"readings": [
                {"metric": m, "value": round(v, 2) if v is not None else None, "quality": "good" if v is not None else "fault"}
                for m, v in self.readings.items() if m != "water_temp" or water]})

    def fan_forced(self, lost: Optional[bool] = None) -> bool:
        lost = "air_sensor" in self.failsafes if lost is None else lost
        return self.fan_rule or (lost and bool(self.cfg["fan_on_fault"]))

    def _drive(self, key: str, automatic: bool, source: str) -> None:
        """The fan rule beats a manual OFF; otherwise a running override beats the automatic value (FR-POULTRY-06, -15)."""
        override = self.overrides[key]
        if self.nvs["version"] and key not in self.nvs["channels"]:
            self.on[key], self.source[key] = False, "disabled"
        elif override and not (key == "fan" and automatic):
            self.on[key], self.source[key] = override[0], "override"
        else:
            self.on[key], self.source[key] = automatic, source

    # ---- commands ----
    def _maintenance_started(self) -> None:
        self.overrides = {k: None for k in self.overrides}

    def _execute(self, channel: Any, action: Any, params: Dict[str, Any]) -> Answer:
        if channel not in self.overrides or action not in ("on", "off", "auto") or (self.nvs["version"] and channel not in self.nvs["channels"]):
            return "rejected", {}
        if action == "auto":
            self.overrides[channel] = None
            return None, {}
        seconds = params.get("duration_sec")
        if not number(seconds) or not 60 <= seconds <= 43200:
            return "duration_out_of_range", {}
        if channel == "fan" and action == "off" and self.fan_forced():
            return "failsafe_active", {}
        if channel == "heat_lamp" and action == "on" and set(self.failsafes) & {"brooder_probe", "brooder_hot", "air_hot"}:
            return "failsafe_active", {}
        self.overrides[channel] = (action == "on", float(seconds))
        return None, {}

    def _state(self) -> Dict[str, Any]:
        return {"outputs": {k: {"on": self.on[k], "source": self.source[k], "remaining_sec": ceil(o[1]) if o else None} for k, o in self.overrides.items()},
                "failsafes": list(self.failsafes), "setpoint": self.setpoint(), "probes": sorted(self.probes)}
