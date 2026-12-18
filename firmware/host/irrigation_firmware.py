"""The firmware logic of the irrigation node behind the interface of simulator.irrigation.

The soil, tank and pipe model and the faults come from the simulator; every decision comes from the C++ code.
"""
from typing import Any, Dict, List, Optional

from farm_firmware import FarmFirmware
from library import IrrigationInputs, lib

from simulator.irrigation import IrrigationNode


class FirmwareIrrigation(FarmFirmware, IrrigationNode):
    prefix = "irrigation"

    def restart(self, time_valid: Optional[bool] = None) -> Any:
        node = super().restart(time_valid)
        node.soil, node.water, node.model = dict(self.soil), self.water, self.model
        return node

    def outputs(self) -> Dict[str, bool]:
        state = self.state()["outputs"] if self.c_node else {}
        return {"pump": False, "main_valve": False, **{k: v["on"] for k, v in state.items()}}

    def open_valves(self) -> List[str]:
        return [k for k, on in self.outputs().items() if on and k.startswith("bed_")]

    def tick(self, dt: float = 1.0) -> None:
        self.uptime += dt
        if self.model:
            self._simulate(dt)
        found = self.inputs()
        inputs = IrrigationInputs(water=found["water"], flow=found["flow"], rain=found["rain"])
        for i, probe in enumerate(self.probes()[:6]):
            ok, raw = found["probes"][probe]
            inputs.ok[i], inputs.value[i] = ok, raw
        lib.irrigation_tick(self.c_node, round(dt * 1000), inputs)
        self._collect()
