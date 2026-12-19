"""Irrigation zone and bed settings (SRS section 3.9, Appendix B) and the configuration message for the node.

The zone holds the water source; each bed holds its own way of watering, in the `config` of its valve. The node
checks everything again and refuses a configuration that breaks a safety rule.
"""
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.hydro import TIME

MAX_BEDS, MAX_PROBES = 12, 6
# Parts of an irrigation node: type -> most on one node
IRRIGATION_KINDS = {"pump": 1, "main_valve": 1, "bed": MAX_BEDS, "moisture": MAX_PROBES, "float": 1, "flow": 1, "rain": 1}
NUMBERED = ("bed", "moisture")  # several on one node: bed_1, bed_2, ...


class IrrigationSettings(BaseModel):
    """Zone settings: how the water arrives."""

    model_config = ConfigDict(extra="forbid")
    source: Literal["pump", "mains"] = "mains"
    beds_at_once: int = Field(1, ge=1, le=4, description="Only with mains pressure; always 1 with a pump")
    rain_hold_h: int = Field(6, ge=0, le=48)

    @model_validator(mode="after")
    def _one_on_a_pump(self) -> "IrrigationSettings":
        if self.source == "pump" and self.beds_at_once != 1:
            raise ValueError("a pump waters one bed at a time")
        return self


class StartTime(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: str = Field(pattern=TIME)
    days: List[int] = Field(min_length=1, max_length=7, description="1 = Monday to 7 = Sunday")
    minutes: int = Field(ge=1, le=120)

    @field_validator("days")
    @classmethod
    def _days(cls, value: List[int]) -> List[int]:
        if not set(value) <= set(range(1, 8)):
            raise ValueError("use 1 (Monday) to 7 (Sunday)")
        return sorted(set(value))


class BedSettings(BaseModel):
    """How one bed is watered (FR-IRR-24, FR-IRR-31, FR-IRR-33 to FR-IRR-35)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    mode: Literal["timer", "moisture", "moisture_timer"] = "timer"
    probe: Optional[str] = Field(None, pattern=r"^moisture_\d{1,2}$", description="The moisture probe of this bed")
    run_limit_min: int = Field(30, ge=1, le=120)
    daily_limit_min: int = Field(60, ge=1, le=240)
    times: List[StartTime] = Field([], max_length=4)
    start_pct: int = Field(35, ge=10, le=80)
    stop_pct: int = Field(55, ge=15, le=95)
    rest_min: int = Field(120, ge=30, le=1440)
    from_: str = Field("05:00", pattern=TIME, alias="from")
    to: str = Field("19:00", pattern=TIME)
    cycle_on_min: int = Field(0, ge=0, le=30, description="0: no cycle and soak")
    cycle_off_min: int = Field(10, ge=1, le=60)

    @model_validator(mode="after")
    def _together(self) -> "BedSettings":
        if self.daily_limit_min < self.run_limit_min:
            raise ValueError("daily_limit_min must not be below run_limit_min")
        if self.stop_pct < self.start_pct + 5:
            raise ValueError("stop_pct must be at least 5 above start_pct")
        if self.mode != "timer" and not self.probe:
            raise ValueError("a moisture mode needs a probe")
        return self

    def out(self) -> Dict[str, Any]:
        return self.model_dump(by_alias=True)


def load_irrigation(raw: Optional[Dict[str, Any]]) -> IrrigationSettings:
    return IrrigationSettings(**(raw or {}))


def load_bed(part: Any) -> BedSettings:
    config = dict(part.config or {})
    return BedSettings(**{k: v for k, v in config.items() if k in BedSettings.model_fields or k == "from"})


def irrigation_config(zone: Any, parts: Iterable[Any], key_of: Any) -> Dict[str, Any]:
    """The `irrigation` part of the configuration message."""
    parts = list(parts)
    probes = {key_of(p) for p in parts if p.type == "moisture" and p.is_enabled and p.channel}
    beds = {}
    for part in parts:
        if part.type == "bed" and part.is_enabled and part.channel:
            bed = load_bed(part).out()
            if bed["probe"] not in probes:  # a disabled probe: the bed falls back to its timer
                bed.update(probe=None, mode="timer")
            beds[key_of(part)] = bed
    return {**load_irrigation(zone.settings).model_dump(), "beds": beds}


def next_runs(settings: BedSettings, after: datetime, local: Any, count: int = 3, probe_fault: bool = False) -> List[datetime]:
    """Next timer starts of a bed, for the Irrigation page (FR-IRR-43). `moisture_timer` uses its timer only while the probe is faulty (FR-IRR-36)."""
    by_clock = settings.mode == "timer" or (settings.mode == "moisture_timer" and probe_fault)
    if not by_clock or not settings.times:
        return []
    found: List[datetime] = []
    start = after.astimezone(local)
    for day in range(8):
        date = (start + timedelta(days=day)).date()
        for time in sorted(settings.times, key=lambda t: t.at):
            if date.isoweekday() not in time.days:
                continue
            hour, minute = map(int, time.at.split(":"))
            when = datetime(date.year, date.month, date.day, hour, minute, tzinfo=local)
            if when > start:
                found.append(when)
    return sorted(found)[:count]

