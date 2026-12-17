"""The firmware logic of the house node and the poultry node behind the interface of simulator.farm.

The coop model and the faults come from the simulator; every decision comes from the C++ code.
"""
import ctypes as c
from datetime import datetime
from math import isnan, nan
from typing import Any, Dict, List, Optional

from library import Firmware, lib

from simulator.farm import HouseNode, PoultryNode


class FarmFirmware(Firmware):
    def __init__(self, uid: str, flash: Any = None, start: Optional[datetime] = None, seed: Optional[int] = None, time_valid: bool = True, load_events: bool = True):
        self._clock_set = time_valid
        super().__init__(uid, None, start, seed, time_valid)
        self._power_on(flash, time_valid, load_events)

    @property
    def time_valid(self) -> bool:
        return self._clock_set

    @time_valid.setter
    def time_valid(self, value: bool) -> None:
        self._clock_set = value
        if value and self.c_node:
            lib.node_time(self.c_node, self.epoch())

    def _nvs(self) -> Dict[str, Any]:
        stored = self.stored_config()
        return {**super()._nvs(), self.section: stored[self.section], "channels": stored["channels"]}

    def restart(self, time_valid: Optional[bool] = None) -> Any:
        node = type(self)(self.uid, self.flash, self.now, time_valid=self.time_valid if time_valid is None else time_valid)
        node.faults = set(self.faults)
        return node


class FirmwareHouse(FarmFirmware, HouseNode):
    prefix = "house"
    PINS = {"lamp_1": 23, "lamp_2": 22, "fan_1": 21, "cooker": 19}  # for tests that do not care about pins
    BUTTONS = {"lamp_1": 34, "lamp_2": 35, "fan_1": 36}

    def on_config(self, body: Dict[str, Any], exact: bool = False) -> None:
        if not exact:
            outputs = {k: {**o, **({"button": f"gpio{self.BUTTONS[k]}"} if k in self.BUTTONS else {})} for k, o in body["house"]["outputs"].items()}
            body = {**body, "house": {"outputs": outputs}, "channels": {k: f"gpio{self.PINS[k]}" for k in outputs}}
        super().on_config(body)

    def tick(self, dt: float = 1.0, closed: int = 0) -> None:
        self.uptime += dt
        lib.house_tick(self.c_node, round(dt * 1000), closed)
        self._collect()

    def press(self, key: str) -> None:
        for closed in (0, 1 << self.BUTTONS.get(key, 39), 0):
            for _ in range(5):
                self.tick(0.02, closed)

    def pins(self) -> List[int]:
        mask = lib.house_pins(self.c_node)
        return [pin for pin in range(40) if mask >> pin & 1]


SENSORS = {"temperature": "i2c", "humidity": "i2c", "brooder_temp": "gpio4", "water_temp": "gpio4"}
METRICS = ("temperature", "humidity", "brooder_temp", "water_temp")


class FirmwarePoultry(FarmFirmware, PoultryNode):
    prefix = "poultry"

    def on_config(self, body: Dict[str, Any], exact: bool = False) -> None:
        super().on_config(body if exact else {**body, "channels": {**SENSORS, **body.get("channels", {})}})

    def _roms(self) -> Dict[str, Optional[str]]:
        if not self.c_node:
            return super()._roms()
        stored = (self.saved("probes") or b"").decode().split()
        stored = stored if len(stored) == 2 else ["0", "0"]
        jobs = [self.cfg[key] or (rom if int(rom, 16) else None) for key, rom in zip(("brooder_probe", "water_probe"), stored)]
        return dict(zip(("brooder_temp", "water_temp"), jobs))

    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        if self.model:
            self._simulate(dt)
        roms, values = self._roms(), {}
        for rom, value in self.probes.items():
            fault = (rom == roms["brooder_temp"] and "brooder_probe" in self.faults) or (rom == roms["water_temp"] and "water_probe" in self.faults)
            values[rom] = nan if fault else 85.0 if rom == roms["brooder_temp"] and "brooder_85" in self.faults else value
        air = {} if "ambient_sensor" in self.faults else self.air
        count = len(values)
        lib.poultry_tick(self.c_node, round(dt * 1000), air.get("temperature", nan), air.get("humidity", nan), (c.c_uint64 * count)(*[int(r, 16) for r in values]),
                         (c.c_double * count)(*values.values()), count)
        self._collect()

    def _collect(self) -> None:
        super()._collect()
        state = self.state()
        self.on = {k: o["on"] for k, o in state["outputs"].items()}
        self.source = {k: o["source"] for k, o in state["outputs"].items()}
        self.failsafes = state["failsafes"]
        bits = lib.poultry_outputs(self.c_node)
        assert self.on == {k: bool(bits >> i & 1) for i, k in enumerate(("fan", "heat_lamp", "lights"))}
        self.readings = {m: None if isnan(v := lib.poultry_reading(self.c_node, i)) else v for i, m in enumerate(METRICS)}

    def setpoint(self) -> float:
        return self.state()["setpoint"] if self.c_node else super().setpoint()

    def restart(self, time_valid: Optional[bool] = None) -> "FirmwarePoultry":
        node = FarmFirmware.restart(self, time_valid)
        node.air, node.probes, node.model = dict(self.air), dict(self.probes), self.model
        return node
