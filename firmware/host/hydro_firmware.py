"""The firmware logic of the hydroponic node behind the interface of simulator.node.HydroNode.

The water model and the faults come from the simulator; every decision comes from the C++ code.
"""
import ctypes as c
from datetime import datetime
from typing import Any, Dict, List, Optional

from library import Firmware, HydroInputs, lib

from simulator.node import DOSE_CHANNELS, HydroNode

CALIBRATION = {"cal_ph": b"1500.0 2030.0", "cal_ec": b"2.0 820.0 25.00"}  # the ideal values of the simulator


class FirmwareNode(Firmware, HydroNode):
    prefix = "hydro"

    def __init__(self, uid: str, flash: Any = None, start: Optional[datetime] = None, seed: Optional[int] = None, time_valid: bool = True, calibrated: bool = True, load_events: bool = True):
        super().__init__(uid, None, start, seed, time_valid)
        self.inputs: Dict[str, Any] = {}  # tests may replace single input values
        if flash is None:
            flash = lib.flash_new()
            for key, value in CALIBRATION.items() if calibrated else ():
                lib.flash_set(flash, 0, key.encode(), value)
        self._power_on(flash, time_valid, load_events)

    # ---- what the shared tests read ----
    def _nvs(self) -> Dict[str, Any]:
        def point(key: str, *names: str) -> Dict[str, float]:
            return dict(zip(names, map(float, (self.saved(key) or b"").split())))

        return {**super()._nvs(), "used_ms": self.state()["dosing"]["used_ms"],
                "calibration": {"ph": point("cal_ph", "ph7_mv", "ph4_mv"), "ec": point("cal_ec", "dry_mv", "standard_mv")}}

    @property
    def cfg(self) -> Dict[str, Any]:
        return self.stored_config()["hydro"] if self.c_node else super().cfg

    def limited(self) -> List[str]:
        return self.state()["dosing"]["limited"]

    # ---- the same calls as the simulator ----
    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        self._model(dt)
        before = lib.hydro_outputs(self.c_node)
        lib.hydro_tick(self.c_node, round(dt * 1000), c.byref(self._inputs(before & 1)))
        if before >> 1 & 7:
            self._effect(DOSE_CHANNELS[(before >> 1 & 7) - 1], dt)
        if before >> 4 & 1:
            self._fill(dt)
        self._collect()

    def _inputs(self, pump: int) -> HydroInputs:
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
        return HydroInputs(raw["water"], raw["flow"], raw["mains"], (c.c_int32 * 5)(*[v is not None for v in values]), (c.c_double * 5)(*[v or 0 for v in values]),
                           raw.get("room", self.room))

    def _collect(self) -> None:
        outputs = lib.hydro_outputs(self.c_node)
        self.pump, self.pulse = bool(outputs & 1), {"channel": DOSE_CHANNELS[(outputs >> 1 & 7) - 1]} if outputs >> 1 & 7 else None
        self.topup_on = bool(outputs >> 4 & 1)
        state = self.state()
        self.reason, self.flow_fault = state["circulation"]["state"], state["flow_fault"]
        old = len(self.outbox)
        super()._collect()
        for topic, body in list(self.outbox)[old:]:
            if topic == "telemetry":
                self.readings = {r["metric"]: r for r in body["readings"]}

    def on_command(self, body: Any, retained: bool = False) -> None:
        if isinstance(body, dict) and body.get("action") == "calibrate" and f"{body['channel']}_mv" not in self.inputs:
            self._dip(body["channel"], body["params"].get("point"))
        super().on_command(body, retained)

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
