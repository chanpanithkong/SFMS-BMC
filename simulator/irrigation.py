"""Decision logic of the irrigation node (SRS section 3.9), and a simple model of its soil, tank and pipes.

Like `node.py` and `farm.py`, the rules have no network or real-time code and are the reference for the ESP32 firmware.
The water source, beds, probes and watering modes are settings: the safety rules hold for every combination.

Configuration: {"source": "pump" | "mains", "beds_at_once": 1..4, "rain_hold_h": 0..48, "beds": {key: bed settings}}.
The channels name the parts: pump, main_valve, float, flow, rain, bed_N (valves) and moisture_N (probes).
"""
from datetime import timedelta
from math import ceil
from typing import Any, Dict, List, Optional, Tuple

from simulator.farm import LOCAL, Answer, BaseNode, number

MAX_BEDS, MAX_PROBES = 12, 6
MAX_RUN_MIN = 120  # fixed in firmware, also with damaged settings (FR-IRR-31)
MAX_DAILY_MIN = 240
VALVE_DELAY = 2.0  # between a valve and the pump (FR-IRR-27)
NO_FLOW_SEC = 30.0  # FR-IRR-30
WATER_BACK_SEC = 60.0  # FR-IRR-29
LEAK_SEC = 60.0  # FR-IRR-46
SAMPLE_SEC, PUBLISH_SEC = 10.0, 30.0
DRY_RAW, WET_RAW = 2800, 1200  # probe readings (12-bit ADC) before a calibration
MIN_GAP = 410  # 10 % of the ADC range (FR-IRR-37)
MODES = ("timer", "moisture", "moisture_timer")
BED_DEFAULTS = {"mode": "timer", "probe": None, "run_limit_min": 30, "daily_limit_min": 60, "times": [], "start_pct": 35, "stop_pct": 55,
                "rest_min": 120, "from": "05:00", "to": "19:00", "cycle_on_min": 0, "cycle_off_min": 10}


def minutes_of(text: Any) -> Optional[int]:
    if not isinstance(text, str) or len(text) != 5 or text[2] != ":" or not (text[:2] + text[3:]).isdigit():
        return None
    hour, minute = int(text[:2]), int(text[3:])
    return hour * 60 + minute if hour < 24 and minute < 60 else None


def whole(value: Any, low: int, high: int) -> bool:
    return number(value) and value == int(value) and low <= value <= high


def valid_bed(key: str, bed: Any, channels: Dict[str, Any], probes_used: set) -> bool:
    if not isinstance(bed, dict) or not key.startswith("bed_") or key not in channels:
        return False
    b = {**BED_DEFAULTS, **bed}
    probe = b["probe"]
    if probe is not None and (not isinstance(probe, str) or not probe.startswith("moisture_") or probe not in channels or probe in probes_used):
        return False
    if probe:
        probes_used.add(probe)
    times = b["times"]
    good_times = isinstance(times, list) and len(times) <= 4 and all(
        isinstance(t, dict) and minutes_of(t.get("at")) is not None and whole(t.get("minutes"), 1, MAX_RUN_MIN)
        and isinstance(t.get("days"), list) and t["days"] and all(whole(d, 1, 7) for d in t["days"]) for t in times)
    return (b["mode"] in MODES and (b["mode"] == "timer" or probe is not None) and good_times
            and whole(b["run_limit_min"], 1, MAX_RUN_MIN) and whole(b["daily_limit_min"], b["run_limit_min"], MAX_DAILY_MIN)
            and whole(b["start_pct"], 10, 80) and whole(b["stop_pct"], b["start_pct"] + 5, 95) and whole(b["rest_min"], 30, 1440)
            and minutes_of(b["from"]) is not None and minutes_of(b["to"]) is not None
            and whole(b["cycle_on_min"], 0, 30) and whole(b["cycle_off_min"], 1, 60))


class Run:
    """One bed that waits for, or has, a run slot."""

    def __init__(self, bed: str, trigger: str, seconds: float, limited: bool, before: Optional[float], asked: float):
        self.bed, self.trigger, self.planned, self.limited, self.before, self.asked = bed, trigger, seconds, limited, before, asked
        self.phase = "queued"  # queued, opening, watering, closing, soaking
        self.phase_left = 0.0
        self.watered = 0.0  # seconds with water, without the pauses
        self.cycle_left = 0.0
        self.dry_for = 0.0  # seconds without flow
        self.result: Optional[str] = None  # set when it must stop
        self.reason: Optional[str] = None


class IrrigationNode(BaseNode):
    section = "irrigation"
    defaults = {"source": "mains", "beds_at_once": 1, "rain_hold_h": 6, "beds": {}}
    FAULTS = ("tank_low", "no_flow", "leak", "rain", "probe_fault", "blocked", "no_ack", "offline")

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.nvs.setdefault("cal", {})  # probe -> {"dry", "wet"}
        self.nvs.setdefault("used", {"day": None, "beds": {}})  # seconds watered today (FR-IRR-31)
        self.runs: List[Run] = []
        self.moisture: Dict[str, Optional[float]] = {}  # probe -> percent, None when it is faulty
        self.below: Dict[str, int] = {}  # bed -> readings below the start level in a row
        self.last_end: Dict[str, float] = {}  # bed -> uptime at the end of its last run
        self.timer_done: Dict[str, int] = {}  # "bed time" -> minute number of the last start
        self.water_for = WATER_BACK_SEC  # water reported this long without a gap
        self.tank_low = False
        self.leak = False
        self.leak_for = 0.0  # seconds in which the flow did not agree with `leak`
        self.rain_left = 0.0
        self.raining = False
        self.dry_raw: Dict[str, int] = {}  # first calibration step
        self.sample_in, self.publish_in, self.save_in = 0.0, 2.0, 300.0
        self.boot_minute: Optional[int] = None  # the first minute with valid time: a start time in it may have passed already
        interrupted = self.nvs.pop("run", None)
        if interrupted:  # never resumed (FR-IRR-26); its minutes still count for the day
            self._add_used(interrupted["bed"], interrupted.get("watered", 0))
            self._record(interrupted["bed"], interrupted["trigger"], "interrupted", interrupted.get("watered", 0), interrupted.get("planned", 0), None, None)
        # the model of the site
        self.soil: Dict[str, float] = {}
        self.water, self.model = True, True

    def restart(self, time_valid: Optional[bool] = None) -> "IrrigationNode":
        node = super().restart(time_valid)
        node.soil, node.water, node.model = dict(self.soil), self.water, self.model
        return node

    # ---- settings ----
    @property
    def channels(self) -> Dict[str, Any]:
        return self.nvs["channels"]

    def beds(self) -> Dict[str, Dict[str, Any]]:
        return {k: {**BED_DEFAULTS, **b} for k, b in self.cfg["beds"].items()}

    def probes(self) -> List[str]:
        return [k for k in self.channels if k.startswith("moisture_")]

    def pump(self) -> bool:
        return self.cfg["source"] == "pump"

    def slots(self) -> int:
        return 1 if self.pump() else self.cfg["beds_at_once"]

    def on_config(self, body: Dict[str, Any]) -> None:
        # The channels belong to the settings here: a bed without its valve is not allowed
        self._incoming_channels = body.get("channels") if isinstance(body.get("channels"), dict) else {}
        super().on_config(body)

    def _valid(self, s: Dict[str, Any]) -> bool:
        channels = getattr(self, "_incoming_channels", self.channels)
        beds = s.get("beds")
        if s.get("source") not in ("pump", "mains") or not whole(s.get("beds_at_once"), 1, 4) or not whole(s.get("rain_hold_h"), 0, 48):
            return False
        if s["source"] == "pump" and not ("pump" in channels and "float" in channels):
            return False  # dry-run protection is not optional (FR-IRR-23)
        if not isinstance(beds, dict) or len(beds) > MAX_BEDS or len([k for k in channels if k.startswith("moisture_")]) > MAX_PROBES:
            return False
        used: set = set()
        return all(valid_bed(k, b, channels, used) for k, b in beds.items())

    def _apply(self) -> None:
        beds = self.beds()
        moved = getattr(self, "_source", self.cfg["source"]) != self.cfg["source"]
        self._source = self.cfg["source"]
        for run in self.runs:
            if run.bed not in beds or moved:  # a new water source stops every run first (FR-IRR-23)
                run.result, run.reason = "stopped", "settings"
            else:  # a lower limit applies at once
                run.planned = min(run.planned, beds[run.bed]["run_limit_min"] * 60)
        if not self.pump():
            for run in self.runs:  # no pump: no delays
                if run.phase == "opening":
                    run.phase = "watering"

    # ---- the site ----
    def _simulate(self, dt: float) -> None:
        self.water = "tank_low" not in self.faults
        self.raining = "rain" in self.faults
        valves = self.open_valves()
        flowing = self.flowing()
        for bed, settings in self.beds().items():
            probe = settings["probe"]
            if not probe:
                continue
            value = self.soil.setdefault(probe, 45.0)
            if bed in valves and flowing and "blocked" not in self.faults:
                value += dt / 60  # 1 point per minute
            else:
                value -= dt / 3600  # 1 point per hour
            self.soil[probe] = min(100.0, max(0.0, value))

    def flowing(self) -> bool:
        if "leak" in self.faults:
            return True
        if "no_flow" in self.faults or not self.open_valves():
            return False
        return self.outputs()["pump"] if self.pump() else True

    def inputs(self) -> Dict[str, Any]:
        probes = {}
        for probe in self.probes():
            if "probe_fault" in self.faults:
                probes[probe] = (True, 0)  # cut cable: the pull-down reads 0 (IF-HW-09)
            else:
                pct = self.soil.get(probe, 45.0)
                probes[probe] = (True, round(DRY_RAW - pct / 100 * (DRY_RAW - WET_RAW)))
        return {"water": self.water, "flow": self.flowing(), "rain": self.raining, "probes": probes}

    def _control(self, dt: float) -> None:
        if self.model and dt:
            self._simulate(dt)
        self.decide(dt, self.inputs())

    # ---- rules ----
    def _minute(self) -> int:
        local = self.now + LOCAL
        return (local.toordinal() * 1440) + local.hour * 60 + local.minute

    def _today(self) -> Optional[int]:
        return (self.now + LOCAL).toordinal() if self.time_valid else None

    def used(self, bed: str) -> float:
        day = self._today()
        record = self.nvs["used"]
        if day is not None and record["day"] != day:
            record.update(day=day, beds={})
        return record["beds"].get(bed, 0.0) + sum(r.watered for r in self.runs if r.bed == bed)

    def percent(self, probe: str, ok: bool, raw: float) -> Optional[float]:
        cal = self.nvs["cal"].get(probe) or {"dry": DRY_RAW, "wet": WET_RAW}
        pct = (cal["dry"] - raw) / (cal["dry"] - cal["wet"]) * 100
        if not ok or not -10 <= pct <= 110:  # a cut cable reads as a fault, never as dry soil (FR-IRR-36)
            return None
        return round(min(100.0, max(0.0, pct)), 1)

    def decide(self, dt: float, inputs: Dict[str, Any]) -> None:
        self.last_inputs = inputs
        # tank (FR-IRR-29): low at once, water again only after 60 s without a gap
        self.water_for = self.water_for + dt if inputs["water"] else 0.0
        if self.pump() and not inputs["water"]:
            self.tank_low = True
        elif self.water_for >= WATER_BACK_SEC or not self.pump():
            self.tank_low = False
        # leak (FR-IRR-46): flow while every valve is closed. In maintenance mode people open taps by hand
        if "flow" not in self.channels:
            self.leak, self.leak_for = False, 0.0
        elif self.open_valves() or self.maintenance > 0 or bool(inputs["flow"]) == self.leak:
            self.leak_for = 0.0
        else:
            self.leak_for += dt
            if self.leak_for >= LEAK_SEC:
                self.leak, self.leak_for = not self.leak, 0.0
        # rain (FR-IRR-38)
        if "rain" in self.channels and inputs["rain"]:
            self.rain_left = self.cfg["rain_hold_h"] * 3600.0
        else:
            self.rain_left = max(0.0, self.rain_left - dt)
        # probes
        self.sample_in -= dt
        sampled = self.sample_in <= 0
        if sampled:
            self.sample_in = SAMPLE_SEC
            self.moisture = {p: self.percent(p, *inputs["probes"].get(p, (False, 0))) for p in self.probes()}
        beds = self.beds()
        if sampled:
            for bed, s in beds.items():
                value = self.moisture.get(s["probe"]) if s["probe"] else None
                self.below[bed] = self.below.get(bed, 0) + 1 if value is not None and value < s["start_pct"] else 0
        self._starts(beds)
        self._run(dt, beds, inputs)
        self.save_in -= dt
        if self.save_in <= 0:
            self.save_in = 300.0
            self._save_running()
        self.publish_in -= dt
        if self.publish_in <= 0 and self.probes():
            self.publish_in = PUBLISH_SEC
            self._send("telemetry", {"readings": [{"metric": p, "value": self.moisture.get(p), "quality": "good" if self.moisture.get(p) is not None else "fault"}
                                                  for p in self.probes()]})

    def _blocked(self, bed: str, settings: Dict[str, Any], trigger: str) -> Optional[str]:
        """Why a run cannot start now, or None."""
        if self.maintenance > 0:
            return "maintenance_active"
        if self.pump() and self.tank_low:
            return "tank_low"
        if self.used(bed) >= settings["daily_limit_min"] * 60:
            return "daily_limit"
        if trigger != "manual" and self.rain_left > 0:
            return "rain_hold"
        return None

    def _starts(self, beds: Dict[str, Dict[str, Any]]) -> None:
        if not self.time_valid:
            return
        minute = self._minute()
        if self.boot_minute is None:
            self.boot_minute = minute
        local = self.now + LOCAL
        for bed, s in beds.items():
            if any(r.bed == bed for r in self.runs):
                continue
            probe_ok = s["probe"] is not None and self.moisture.get(s["probe"]) is not None
            if s["mode"] == "timer" or (s["mode"] == "moisture_timer" and not probe_ok):
                for t in s["times"]:
                    key = f"{bed} {t['at']}"
                    if local.isoweekday() not in t["days"] or local.hour * 60 + local.minute != minutes_of(t["at"]):
                        continue
                    if self.timer_done.get(key) == minute or self.boot_minute == minute:
                        continue
                    self.timer_done[key] = minute
                    self._start(bed, s, "timer", t["minutes"] * 60)
            elif probe_ok and self.below.get(bed, 0) >= 3:
                now_min, start, end = local.hour * 60 + local.minute, minutes_of(s["from"]), minutes_of(s["to"])
                inside = start <= now_min < end if start <= end else now_min >= start or now_min < end
                rested = bed not in self.last_end or self.uptime - self.last_end[bed] >= s["rest_min"] * 60
                if inside and rested and not self._blocked(bed, s, "moisture"):
                    self._start(bed, s, "moisture", s["run_limit_min"] * 60)

    def _start(self, bed: str, s: Dict[str, Any], trigger: str, seconds: float) -> Optional[str]:
        reason = self._blocked(bed, s, trigger)
        if reason:
            if trigger in ("timer", "moisture"):
                self._record(bed, trigger, "skipped_rain" if reason == "rain_hold" else "skipped", 0, seconds, None, None, reason)
            return reason
        limit = s["run_limit_min"] * 60
        probe = s["probe"]
        self.runs.append(Run(bed, trigger, min(seconds, limit), seconds > limit, self.moisture.get(probe) if probe else None, self.uptime))
        self._run(0, self.beds(), getattr(self, "last_inputs", None))
        return None

    def _run(self, dt: float, beds: Dict[str, Dict[str, Any]], inputs: Optional[Dict[str, Any]]) -> None:
        flow_fitted = "flow" in self.channels
        for run in list(self.runs):
            s = beds.get(run.bed)
            if run.phase == "queued":
                continue
            if run.result is None and s is not None:
                if run.phase == "watering":
                    run.watered += dt
                    if run.cycle_left:
                        run.cycle_left = max(0.0, run.cycle_left - dt)
                    probe = s["probe"]
                    value = self.moisture.get(probe) if probe else None
                    run.dry_for = run.dry_for + dt if flow_fitted and inputs and not inputs["flow"] else 0.0
                    if self.pump() and self.tank_low:
                        run.result = "tank_low"
                    elif run.dry_for >= NO_FLOW_SEC:
                        run.result = "no_flow"
                    elif run.trigger == "moisture" and value is not None and value >= s["stop_pct"]:
                        run.result = "done"
                    elif self.used(run.bed) >= s["daily_limit_min"] * 60:
                        run.result = "daily_limit"
                    elif run.watered >= run.planned:
                        run.result = "run_limit" if run.limited or run.trigger == "moisture" else "done"
                    elif s["cycle_on_min"] and run.cycle_left == 0:
                        self._phase(run, "closing" if self.pump() else "soaking")
                        continue
                elif run.phase in ("opening", "soaking", "closing"):
                    run.phase_left -= dt
                    if run.phase_left <= 0:
                        if run.phase == "closing":
                            self._phase(run, "soaking")
                        else:
                            self._phase(run, "opening" if run.phase == "soaking" and self.pump() else "watering")
                    continue
            if run.result is not None or s is None:
                if run.phase == "watering" and self.pump():
                    self._phase(run, "closing", final=True)  # the pump stops first, the valve 2 s later
                elif run.phase == "closing" and run.phase_left > 0:
                    run.phase_left -= dt
                    if run.phase_left <= 0:
                        self._end(run)
                else:
                    self._end(run)
        # free slots go to the oldest waiting beds
        active = [r for r in self.runs if r.phase != "queued"]
        for run in sorted((r for r in self.runs if r.phase == "queued"), key=lambda r: r.asked):
            if run.result is not None:
                self._end(run)
                continue
            if len(active) >= self.slots():
                break
            s = beds.get(run.bed)
            reason = self._blocked(run.bed, s, run.trigger) if s else "settings"
            if reason:
                run.result, run.reason = "skipped_rain" if reason == "rain_hold" else "skipped", reason
                self._end(run)
                continue
            self._phase(run, "opening" if self.pump() else "watering")
            active.append(run)
            self._save_running()

    def _phase(self, run: Run, phase: str, final: bool = False) -> None:
        run.phase = phase
        run.phase_left = {"opening": VALVE_DELAY, "closing": VALVE_DELAY, "soaking": self.beds().get(run.bed, BED_DEFAULTS)["cycle_off_min"] * 60.0}.get(phase, 0.0)
        if phase == "watering":
            run.cycle_left = self.beds()[run.bed]["cycle_on_min"] * 60.0
            run.dry_for = 0.0
        if phase == "closing" and not final and run.result is None:
            pass  # a pause of cycle and soak: the slot stays with this bed

    def _end(self, run: Run) -> None:
        self.runs.remove(run)
        s = self.beds().get(run.bed, BED_DEFAULTS)
        after = self.moisture.get(s["probe"]) if s.get("probe") else None
        self._add_used(run.bed, run.watered)
        if run.phase != "queued" or run.watered:
            self.last_end[run.bed] = self.uptime
        self._record(run.bed, run.trigger, run.result or "stopped", run.watered, run.planned, run.before, after, run.reason)
        self.nvs.pop("run", None)
        self._save_running()

    def _add_used(self, bed: str, seconds: float) -> None:
        self.used(bed)  # starts a new day when needed
        if seconds:
            beds = self.nvs["used"]["beds"]
            beds[bed] = beds.get(bed, 0.0) + seconds

    def _save_running(self) -> None:
        """The node writes down the runs in progress, so that a power cut can be reported after the restart."""
        running = [r for r in self.runs if r.phase != "queued"]
        if running:
            r = running[0]
            self.nvs["run"] = {"bed": r.bed, "trigger": r.trigger, "watered": round(r.watered), "planned": r.planned}
        else:
            self.nvs.pop("run", None)

    def _record(self, bed: str, trigger: str, result: str, watered: float, planned: float, before: Optional[float], after: Optional[float],
                reason: Optional[str] = None) -> None:
        self._event("irrigation", {"channel": bed, "trigger": trigger, "result": result, "minutes": round(watered / 60, 1),
                                   "planned_min": round(planned / 60, 1), "moisture_before": before, "moisture_after": after,
                                   **({"reason": reason} if reason else {})})

    def stop(self, bed: Optional[str], why: str = "stopped", reason: Optional[str] = None) -> None:
        for run in list(self.runs):
            if bed is None or run.bed == bed:
                run.result, run.reason = why, reason
        self._run(0, self.beds(), getattr(self, "last_inputs", None))

    # ---- outputs ----
    def open_valves(self) -> List[str]:
        return [r.bed for r in self.runs if r.phase in ("opening", "watering", "closing")]

    def outputs(self) -> Dict[str, bool]:
        valves = self.open_valves()
        pumping = self.pump() and not self.tank_low and any(r.phase == "watering" and r.result is None for r in self.runs)
        out = {"pump": pumping and bool(valves), "main_valve": bool(valves)}
        for bed in self.beds():
            out[bed] = bed in valves
        return out

    # ---- messages ----
    def _maintenance_started(self) -> None:
        self.stop(None, "stopped", "maintenance")

    def _execute(self, channel: Any, action: Any, params: Dict[str, Any]) -> Answer:
        beds = self.beds()
        if channel == "irrigation" and action == "stop_all":
            self.stop(None)
            return None, {}
        if isinstance(channel, str) and channel.startswith("moisture_") and channel in self.probes() and action == "calibrate":
            return self._calibrate(channel, params.get("point"))
        if channel not in beds:
            return "rejected", {}
        if action in ("stop", "off"):
            self.stop(channel)
            return None, {}
        if action not in ("run", "on"):
            return "rejected", {}
        seconds = params.get("duration_sec")
        if not number(seconds) or not 60 <= seconds <= 3600:
            return "duration_out_of_range", {}
        if any(r.bed == channel for r in self.runs):
            return "already_running", {}
        trigger = "schedule" if params.get("trigger") == "schedule" else "manual"
        s = beds[channel]
        if trigger == "schedule" and self.used(channel) + min(seconds, s["run_limit_min"] * 60) > s["daily_limit_min"] * 60:
            return "daily_limit", {}  # FR-IRR-41
        reason = self._start(channel, s, trigger, float(seconds))
        if reason:
            return reason, {}
        run = next(r for r in self.runs if r.bed == channel)
        return None, {"queued": run.phase == "queued", "planned_sec": round(run.planned)}

    def _calibrate(self, probe: str, point: Any) -> Answer:
        ok, raw = self.last_inputs["probes"].get(probe, (False, 0)) if hasattr(self, "last_inputs") else (False, 0)
        if not ok:
            return "sensor_fault", {}
        if point == "dry":
            self.dry_raw[probe] = raw
            self._event("calibration", {"channel": probe, "result": "dry", "raw": raw})
            return None, {"raw": raw, "complete": False}
        if point != "wet":
            return "rejected", {}
        if probe not in self.dry_raw:
            return "calibration_order", {}
        dry = self.dry_raw.pop(probe)
        if abs(dry - raw) < MIN_GAP:
            return "calibration_points_too_close", {}
        self.nvs["cal"][probe] = {"dry": dry, "wet": raw}
        self.sample_in = 0  # the new values are used at once
        self._event("calibration", {"channel": probe, "result": "complete", "dry": dry, "wet": raw})
        return None, {"raw": raw, "complete": True, "calibration": {"dry": dry, "wet": raw}}

    def _state(self) -> Dict[str, Any]:
        out = self.outputs()
        runs = {r.bed: r for r in self.runs}
        outputs = {"pump": {"on": out["pump"], "source": "auto", "remaining_sec": None},
                   "main_valve": {"on": out["main_valve"], "source": "auto", "remaining_sec": None}}
        beds = {}
        for bed, s in self.beds().items():
            run = runs.get(bed)
            left = ceil(max(0.0, run.planned - run.watered)) if run else None
            outputs[bed] = {"on": out[bed], "source": run.trigger if run else "idle", "remaining_sec": left}
            beds[bed] = {"state": run.phase if run else "idle", "trigger": run.trigger if run else None, "remaining_sec": left,
                         "used_sec": round(self.used(bed)), "moisture": self.moisture.get(s["probe"]) if s["probe"] else None}
        if "pump" not in self.channels:
            outputs.pop("pump")
        if "main_valve" not in self.channels:
            outputs.pop("main_valve")
        return {"outputs": outputs, "irrigation": {
            "source": self.cfg["source"], "tank": ("low" if self.tank_low else "ok") if "float" in self.channels else None,
            "flow": bool(self.last_inputs["flow"]) if "flow" in self.channels and hasattr(self, "last_inputs") else None,
            "leak": self.leak if "flow" in self.channels else None,
            "rain": bool(self.rain_left > 0) if "rain" in self.channels else None, "rain_hold_sec": ceil(self.rain_left), "beds": beds}}

    def report_key(self) -> Any:
        state = self._state()["irrigation"]
        return [state["tank"], state["rain"], state["flow"], state["leak"], {k: (b["state"], b["moisture"] is None) for k, b in state["beds"].items()}]
