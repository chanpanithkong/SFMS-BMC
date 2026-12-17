"""The firmware logic (hydro_core, compiled for the PC) behind the interface of simulator.node.HydroNode.

The water model and the faults come from the simulator; every decision comes from the C++ code.
"""
import ctypes as c
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from simulator.node import DOSE_CHANNELS, HydroNode

P, S, I = c.c_void_p, c.c_char_p, c.c_int


class Inputs(c.Structure):
    _fields_ = [("water", c.c_int32), ("flow", c.c_int32), ("mains", c.c_int32), ("ok", c.c_int32 * 5), ("value", c.c_double * 5)]


def load() -> c.CDLL:
    lib = c.CDLL(os.environ["SFMS_FIRMWARE_LIB"])
    for name, result, *args in (
        ("flash_new", P), ("flash_free", None, P), ("flash_fail", None, P, I, I), ("flash_saves", I, P), ("flash_get", S, P, I, S), ("flash_set", None, P, I, S, S),
        ("node_new", P, P, S), ("node_free", None, P), ("node_tick", None, P, c.c_uint32, c.POINTER(Inputs)), ("node_command", None, P, S, I, I),
        ("node_config", None, P, S, I), ("node_time", None, P, c.c_int64), ("node_connected", None, P, I), ("node_outputs", I, P), ("node_dose_left", I, P),
        ("node_pin", I, P, I), ("node_state", S, P), ("node_config_json", S, P), ("node_message", S, P), ("node_event", S, P, c.POINTER(c.c_uint32)),
        ("node_load_events", I, P, I), ("node_confirm", None, P, c.c_uint32), ("node_stored", I, P), ("time_parse", c.c_int64, S), ("distance_parse", c.c_double, S, I),
    ):
        getattr(lib, name).restype, getattr(lib, name).argtypes = result, args
    return lib


lib = load() if os.environ.get("SFMS_FIRMWARE_LIB") else None
CALIBRATION = {"cal_ph": b"1500.0 2030.0", "cal_ec": b"2.0 820.0 25.00"}  # the ideal values of the simulator


class FirmwareNode(HydroNode):
    def __init__(self, uid: str, flash: Any = None, start: Optional[datetime] = None, seed: Optional[int] = None, time_valid: bool = True, calibrated: bool = True, load_events: bool = True):
        self.c_node = None
        super().__init__(uid, None, start, seed, time_valid)
        self.flash = flash or lib.flash_new()
        if flash is None and calibrated:
            for key, value in CALIBRATION.items():
                lib.flash_set(self.flash, 0, key.encode(), value)
        self.inputs: Dict[str, Any] = {}  # tests may replace single input values
        self.events: List[Dict[str, Any]] = []
        self.keep_events = False
        self.c_node = lib.node_new(self.flash, uuid.uuid4().hex[:8].encode())
        if load_events:
            lib.node_load_events(self.c_node, 200)
        if time_valid:
            lib.node_time(self.c_node, self.epoch())
        lib.node_connected(self.c_node, 1)

    def epoch(self) -> int:
        return round(self.now.timestamp() * 1000)

    def _event(self, kind: str, data: Dict[str, Any]) -> None:
        pass  # the C++ code writes the records

    # ---- what the shared tests read ----
    @property
    def nvs(self) -> Dict[str, Any]:
        if not self.c_node:
            return self._start_nvs
        point = lambda key, names: dict(zip(names, map(float, raw.split()))) if (raw := lib.flash_get(self.flash, 0, key)) else {}  # noqa: E731
        return {"version": self.state()["config_version"], "events": self.events, "used_ms": self.state()["dosing"]["used_ms"],
                "calibration": {"ph": point(b"cal_ph", ("ph7_mv", "ph4_mv")), "ec": point(b"cal_ec", ("dry_mv", "standard_mv"))}}

    @nvs.setter
    def nvs(self, value: Dict[str, Any]) -> None:
        self._start_nvs = value

    @property
    def cfg(self) -> Dict[str, Any]:
        return json.loads(lib.node_config_json(self.c_node))["hydro"] if self.c_node else super().cfg

    def state(self) -> Dict[str, Any]:
        return json.loads(lib.node_state(self.c_node))

    def limited(self) -> List[str]:
        return self.state()["dosing"]["limited"]

    # ---- the same calls as the simulator ----
    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        self._model(dt)
        before = lib.node_outputs(self.c_node)
        lib.node_tick(self.c_node, round(dt * 1000), c.byref(self._inputs(before & 1)))
        if before >> 1:
            self._effect(DOSE_CHANNELS[(before >> 1) - 1], dt)
        self._collect()

    def _inputs(self, pump: int) -> Inputs:
        water, faults = dict(self.water), self.faults
        for fault, metric, value in (("ph_high", "ph", 7.2), ("ph_low", "ph", 4.8), ("ec_high", "ec", 2.4), ("ec_low", "ec", 0.8), ("temp_high", "solution_temp", 33.0)):
            if fault in faults:
                water[metric] = value
        cfg = self.cfg
        raw = {
            "water": "tank_low" not in faults, "flow": pump and not faults & {"pump", "flow_sensor"}, "mains": "mains_loss" not in faults,
            "battery_v": 0.1 if "battery_disconnected" in faults else self.battery_v,
            "ph_mv": None if "ph_sensor" in faults else 1500 + (7 - water["ph"]) * 530 / 3,
            "ec_mv": None if "ec_sensor" in faults else 2 + water["ec"] * 818 / 1.413 * (1 + 0.02 * (water["solution_temp"] - 25)),
            "temp_c": None if "temp_sensor" in faults else water["solution_temp"],
            "distance_cm": None if "level_sensor" in faults else cfg["sensor_gap_cm"] + cfg["tank_depth_cm"] * (1 - water["level"] / 100),
            **self.inputs,
        }
        values = [raw[k] for k in ("battery_v", "ph_mv", "ec_mv", "temp_c", "distance_cm")]
        return Inputs(raw["water"], raw["flow"], raw["mains"], (c.c_int32 * 5)(*[v is not None for v in values]), (c.c_double * 5)(*[v or 0 for v in values]))

    def _collect(self) -> None:
        outputs = lib.node_outputs(self.c_node)
        self.pump, self.pulse = bool(outputs & 1), {"channel": DOSE_CHANNELS[(outputs >> 1) - 1]} if outputs >> 1 else None
        state = self.state()
        self.reason, self.flow_fault = state["circulation"]["state"], state["flow_fault"]
        while message := lib.node_message(self.c_node):
            topic, self.qos, self.retain, payload = message.decode().split(" ", 3)
            body = json.loads(payload)
            self.outbox.append((topic, body))
            if topic == "telemetry":
                self.readings = {r["metric"]: r for r in body["readings"]}
        seq = c.c_uint32()
        while not self.keep_events and (record := lib.node_event(self.c_node, c.byref(seq))):
            self.events.append(json.loads(record))
            lib.node_confirm(self.c_node, seq)

    def on_config(self, body: Dict[str, Any]) -> None:
        raw = json.dumps(body).encode()
        lib.node_config(self.c_node, raw, len(raw))
        self._collect()

    def on_command(self, body: Any, retained: bool = False) -> None:
        if isinstance(body, dict) and body.get("action") == "calibrate" and f"{body['channel']}_mv" not in self.inputs:
            self._dip(body["channel"], body["params"].get("point"))
        raw = json.dumps(body).encode()
        lib.node_command(self.c_node, raw, len(raw), retained)
        self._collect()

    def _dip(self, probe: str, point: Any) -> None:
        """Hold the probe in the test liquid for one second."""
        ideal = {"ph7": 1500, "ph4": 2030, "dry": 2, "standard": 820}
        if f"{probe}_sensor" in self.faults or point not in ideal:
            return
        self.inputs[f"{probe}_mv"] = ideal["ph7" if probe == "ph" else "dry"] if "same_buffer" in self.faults else ideal[point]
        for _ in range(10):
            self.tick(0.1)
        del self.inputs[f"{probe}_mv"]

    def restart(self) -> "FirmwareNode":
        node = FirmwareNode(self.uid, self.flash, self.now, time_valid=self.time_valid)
        node.faults, node.water = set(self.faults), dict(self.water)
        return node

    def __del__(self) -> None:
        if getattr(self, "c_node", None) and lib:
            lib.node_free(self.c_node)
