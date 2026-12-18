"""Poultry settings (Appendix B) and the outputs of house and poultry nodes."""
from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.hydro import TIME

ROM = r"^28[0-9a-f]{14}$"  # DS18B20 address
DEFAULT_RUNTIME_SEC = 3600  # FR-HOUSE-09
OVERRIDE_SEC = (60, 43200)  # 1 to 720 minutes (FR-POULTRY-15)
DEFAULT_OVERRIDE_SEC = 3600
TIMER_SEC = (60, 86400)  # optional timer of a lamp or house fan


class BroodingStep(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: int = Field(ge=1, le=100)
    setpoint: float = Field(ge=20, le=35)


class PoultrySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fan_on: float = Field(32.0, ge=26, le=38)
    fan_off: float = Field(30.0, ge=24, le=37.5)
    fan_on_fault: bool = True
    lamp_setpoint: float = Field(32.0, ge=20, le=35)
    lights_on: str = Field("05:00", pattern=TIME)
    light_hours: float = Field(16, ge=0, le=24, multiple_of=0.5)
    brooder_probe: Optional[str] = Field(None, pattern=ROM)
    water_probe: Optional[str] = Field(None, pattern=ROM)
    brooding_enabled: bool = False
    brooding_start: Optional[date] = None
    brooding_steps: List[BroodingStep] = Field([], max_length=12)

    @field_validator("brooding_steps")
    @classmethod
    def _sorted(cls, steps: List[BroodingStep]) -> List[BroodingStep]:
        if len({s.day for s in steps}) != len(steps):
            raise ValueError("each day can be used once")
        return sorted(steps, key=lambda s: s.day)

    @model_validator(mode="after")
    def _together(self) -> "PoultrySettings":
        if self.fan_off > self.fan_on - 0.5:
            raise ValueError("fan_off must be at least 0.5 °C below fan_on")
        if self.brooder_probe and self.brooder_probe == self.water_probe:
            raise ValueError("brooder_probe and water_probe must differ")
        if self.brooding_enabled and not (self.brooding_start and self.brooding_steps):
            raise ValueError("the brooding programme needs a start date and at least one step")
        return self


def load_poultry(raw: Optional[Dict[str, Any]]) -> PoultrySettings:
    return PoultrySettings(**(raw or {}))


# type, EN, KM, channel, unit, safety class
POULTRY_PARTS = (
    ("temperature", "Air temperature", "សីតុណ្ហភាពខ្យល់", "i2c", "°C", "standard"),
    ("humidity", "Humidity", "សំណើម", "i2c", "%", "standard"),
    ("brooder_temp", "Brooder probe", "ឧបករណ៍វាស់កន្លែងកូនមាន់", "gpio4", "°C", "standard"),
    ("water_temp", "Drinking water probe", "ឧបករណ៍វាស់ទឹកផឹក", "gpio4", "°C", "standard"),
    ("fan", "Exhaust fan", "កង្ហារបញ្ចេញខ្យល់", "gpio23", None, "standard"),
    ("heat_lamp", "Heat lamp", "អំពូលកម្តៅ", "gpio25", None, "standard"),
    ("lights", "Coop lights", "ភ្លើងទ្រុង", "gpio26", None, "standard"),
)
HOUSE_KINDS = {"lamp": "standard", "fan": "standard", "appliance": "high_power"}  # output type -> safety class
MAX_HOUSE_OUTPUTS = 14
CONTROLS = {"house_node": set(HOUSE_KINDS), "poultry_node": {"fan", "heat_lamp", "lights"}, "irrigation_node": {"bed"}}  # what a person or a schedule may switch
OUTPUTS = {"lamp", "fan", "appliance", "heat_lamp", "lights", "circulation", "ph_up", "ph_down", "nutrient_a", "nutrient_b", "topup_valve", "pump", "main_valve", "bed"}
ONE_WIRE = {"solution_temp", "brooder_temp", "water_temp"}  # several DS18B20 share one line
SECTIONS = {"house_node": "house", "poultry_node": "poultry", "hydroponic_node": "hydro", "irrigation_node": "irrigation"}  # prefix of event types


def output_key(part: Any) -> str:
    """Name of a part in MQTT messages. House nodes can have several outputs of one type."""
    return (part.config or {}).get("key") or part.type


def house_config(parts: List[Any]) -> Dict[str, Any]:
    outputs = {}
    for part in parts:
        if part.is_enabled and part.channel:
            spec: Dict[str, Any] = {"kind": part.type}
            if part.type == "appliance":
                spec["max_runtime_sec"] = part.max_runtime_sec or DEFAULT_RUNTIME_SEC
            elif part.config.get("restore"):
                spec["restore"] = True
            if part.config.get("button"):
                spec["button"] = part.config["button"]
            outputs[output_key(part)] = spec
    return {"outputs": outputs}
