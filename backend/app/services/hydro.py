"""Hydroponic zone settings (Appendix B) and the configuration message sent to the node."""
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TIME = r"^([01]\d|2[0-3]):[0-5]\d$"
DOSE_CHANNELS = ("ph_up", "ph_down", "nutrient_a", "nutrient_b")
UNITS = {"ph": "pH", "ec": "mS/cm", "solution_temp": "°C", "level": "%", "temperature": "°C", "humidity": "%",
         "brooder_temp": "°C", "water_temp": "°C"}


def unit_of(metric: str) -> str:
    """Soil-moisture probes are numbered: moisture_1, moisture_2, ..."""
    return UNITS.get(metric) or ("%" if metric.startswith("moisture") else "")


class HydroSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    programme_mode: Literal["continuous", "interval"] = "continuous"
    day_on_min: int = Field(15, ge=1, le=60)
    day_off_min: int = Field(15, ge=1, le=30)
    night_on_min: Optional[int] = Field(None, ge=1, le=60)
    night_off_min: Optional[int] = Field(None, ge=1, le=30)
    day_start: str = Field("06:00", pattern=TIME)
    night_start: str = Field("18:00", pattern=TIME)
    max_interruption_min: int = Field(15, ge=5, le=30)

    ph_min: float = Field(5.5, ge=4.5, le=7.5)
    ph_max: float = Field(6.5, ge=4.5, le=7.5)
    ec_min: float = Field(1.2, ge=0.5, le=3.0)
    ec_max: float = Field(1.8, ge=0.5, le=3.0)
    temp_warning: float = Field(28.0, ge=20, le=40)
    temp_critical: float = Field(32.0, ge=20, le=40)

    tank_capacity_l: float = Field(100, gt=0, le=10000)
    tank_depth_cm: float = Field(50, gt=0, le=500)
    sensor_gap_cm: float = Field(5, ge=0, le=200)
    battery_low_v: float = Field(12.0, ge=3, le=60)

    auto_ph: bool = False
    auto_ec: bool = False
    pulse_sec: int = Field(2, ge=1, le=10)
    lockout_min: int = Field(10, ge=5, le=120)
    ab_wait_sec: int = Field(5, ge=5, le=300)
    daily_limit_sec: int = Field(60, ge=5, le=300)
    calibration_reminder_days: int = Field(30, ge=7, le=180)

    # Top-up valve (FR-HYDRO-11): needs the valve and the high-level switch enabled on the Devices page
    auto_topup: bool = False
    topup_start_pct: int = Field(60, ge=20, le=90)

    @model_validator(mode="after")
    def _ordered(self) -> "HydroSettings":
        for low, high in (("ph_min", "ph_max"), ("ec_min", "ec_max"), ("temp_warning", "temp_critical")):
            if getattr(self, low) >= getattr(self, high):
                raise ValueError(f"{low} must be below {high}")
        if (self.night_on_min is None) != (self.night_off_min is None):
            raise ValueError("night_on_min and night_off_min must be set together")
        if self.day_start == self.night_start:
            raise ValueError("day_start and night_start must differ")
        return self

    def longest_off_min(self) -> int:
        """Longest stop the programme itself allows (FR-HYDRO-06)."""
        return 0 if self.programme_mode == "continuous" else max(self.day_off_min, self.night_off_min or 0)


def load_settings(raw: Dict[str, Any] | None) -> HydroSettings:
    return HydroSettings(**(raw or {}))


# metric -> threshold taken from the zone settings, for built-in rules without their own threshold
ZONE_THRESHOLDS = {
    "ph_low": "ph_min",
    "ph_high": "ph_max",
    "ec_low": "ec_min",
    "ec_high": "ec_max",
    "solution_temp_warning": "temp_warning",
    "solution_temp_critical": "temp_critical",
}

# The sensors and actuators created with each hydroponic node: type, EN, KM, channel, unit, safety class
HYDRO_PARTS = (
    ("ph", "pH probe", "ឧបករណ៍វាស់ pH", "gpio34", "pH", "standard"),
    ("ec", "EC probe", "ឧបករណ៍វាស់ EC", "gpio35", "mS/cm", "standard"),
    ("battery_voltage", "Backup battery voltage", "វ៉ុលអាគុយបម្រុង", "gpio32", "V", "standard"),
    ("solution_temp", "Solution temperature", "សីតុណ្ហភាពសូលុយស្យុង", "gpio4", "°C", "standard"),
    ("level", "Reservoir level", "កម្រិតទឹកក្នុងធុង", "gpio27", "%", "standard"),
    ("float", "Tank float switch", "កុងតាក់បណ្តែតធុងទឹក", "gpio33", None, "standard"),
    ("flow", "Flow sensor", "ឧបករណ៍វាស់លំហូរ", "gpio26", None, "standard"),
    ("mains", "Mains supply input", "សញ្ញាភ្លើងរដ្ឋ", "gpio25", None, "standard"),
    ("circulation", "Circulation pump", "ម៉ូទ័របង្វិលទឹក", "gpio23", None, "circulation"),
    ("ph_up", "pH up pump", "ម៉ូទ័របន្ថែម pH", "gpio16", None, "dosing"),
    ("ph_down", "pH down pump", "ម៉ូទ័របន្ថយ pH", "gpio17", None, "dosing"),
    ("nutrient_a", "Nutrient A pump", "ម៉ូទ័រជី A", "gpio18", None, "dosing"),
    ("nutrient_b", "Nutrient B pump", "ម៉ូទ័រជី B", "gpio19", None, "dosing"),
    ("topup_valve", "Top-up valve", "វ៉ាល់បំពេញទឹក", "gpio21", None, "standard"),
    ("high_level", "High-level switch", "កុងតាក់កម្រិតទឹកខ្ពស់", "gpio22", None, "standard"),
)
OPTIONAL_PARTS = {"topup_valve", "high_level"}  # created disabled: most tanks are filled by hand
ANALOG = {"ph", "ec", "battery_voltage"}
