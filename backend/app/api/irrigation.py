"""Irrigation zones: beds, runs, settings and probe calibration (SRS section 3.9)."""
import uuid
from datetime import datetime
from typing import Any, Dict, Iterable, List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.common import Page, device_out, event_page, get_zone, live_out, zone_out
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.models import Device, Zone
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.commands import publish_config, send_command
from app.services.farm import output_key
from app.services.irrigation import BedSettings, IrrigationSettings, load_bed, load_irrigation, next_runs
from app.services.runtime import Node, aware, runtime
from app.services.schedules import LOCAL

router = APIRouter(prefix="/irrigation/zones")


def irrigation_out(zone: Zone, node: Optional[Device], rows: Iterable[Device]) -> Dict[str, Any]:
    """Water source, beds with their state and settings, and the parts of the node (FR-IRR-43)."""
    rows = list(rows)
    live = live_out(node.id if node else uuid.UUID(int=0))
    state, outputs = live["state"].get("irrigation") or {}, live["state"].get("outputs") or {}
    parts = sorted((p for p in rows if p.parent_id), key=lambda p: p.created_at)
    probes = {output_key(p): p for p in parts if p.type == "moisture"}
    now, beds = clock.now(), []
    for part in (p for p in parts if p.type == "bed"):
        key, settings = output_key(part), load_bed(part)
        bed_state = (state.get("beds") or {}).get(key) or {}
        probe = probes.get(settings.probe) if settings.probe else None
        reading = live["readings"].get(settings.probe) if settings.probe else None
        fault = bool(reading and reading["quality"] == "fault")
        no_probe = probe is None or not probe.is_enabled  # the node then follows the timer too (irrigation_config)
        beds.append({
            **device_out(part), "key": key, "settings": settings.out(),
            "state": bed_state.get("state"), "trigger": bed_state.get("trigger"), "remaining_sec": bed_state.get("remaining_sec"),
            "used_sec": bed_state.get("used_sec"), "valve_on": (outputs.get(key) or {}).get("on"),
            "moisture": reading["value"] if reading else None, "moisture_fault": fault,
            "probe": {**device_out(probe), "key": settings.probe} if probe else None,
            "next": [iso(t) for t in next_runs(settings, now, LOCAL, probe_fault=fault or no_probe)], "dry_runs": (part.config or {}).get("dry_runs", 0),
        })
    return {
        **zone_out(zone),
        "node": {**device_out(node), **live} if node else None,
        "settings": load_irrigation(zone.settings).model_dump(),
        "status": {"source": state.get("source"), "pump": (outputs.get("pump") or {}).get("on"), "main_valve": (outputs.get("main_valve") or {}).get("on"),
                   "tank": state.get("tank"), "flow": state.get("flow"), "leak": state.get("leak"),
                   "rain": state.get("rain"), "rain_hold_sec": state.get("rain_hold_sec")},
        "beds": beds,
        "parts": [{**device_out(p), "key": output_key(p)} for p in parts if p.type != "bed"],
        "settings_applied": bool(node) and live["applied_version"] == node.config_version,
    }


async def _zone(db: AsyncSession, zone_id: uuid.UUID) -> tuple[Zone, Optional[Device], List[Device]]:
    zone = await get_zone(db, zone_id, "irrigation")
    rows = list(await db.scalars(select(Device).where(Device.zone_id == zone.id, Device.removed_at.is_(None))))
    return zone, next((d for d in rows if d.parent_id is None), None), rows


def _bed(rows: List[Device], bed_id: uuid.UUID) -> Device:
    bed = next((d for d in rows if d.id == bed_id and d.type == "bed" and d.parent_id), None)
    if bed is None:
        raise AppError("not_found")
    if not bed.is_enabled:
        raise AppError("validation_error", {"bed_id": "This bed is disabled"})
    return bed


def _live(zone_id: uuid.UUID) -> Node:
    node = runtime.by_zone(zone_id, "irrigation_node")
    if node is None:
        raise AppError("device_offline")
    return node


class RunIn(BaseModel):
    duration_sec: int = Field(ge=60, le=3600, description="1 to 60 minutes; the node stops at the bed's run limit (FR-IRR-40)")


class CalibrateIn(BaseModel):
    point: Literal["dry", "wet"] = Field(description="dry: the probe in air; wet: the probe in water (FR-IRR-37)")


class SettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Optional[Literal["pump", "mains"]] = None
    beds_at_once: Optional[int] = Field(None, ge=1, le=4)
    rain_hold_h: Optional[int] = Field(None, ge=0, le=48)
    beds: Dict[uuid.UUID, Dict[str, Any]] = Field({}, description="Bed ID -> the bed settings to change")


@router.get("/{zone_id}")
async def irrigation_zone(zone_id: uuid.UUID, _: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    return irrigation_out(*await _zone(db, zone_id))


@router.get("/{zone_id}/events")
async def irrigation_events(
    zone_id: uuid.UUID,
    type: Optional[Literal["irrigation", "calibration", "maintenance", "boot", "settings_changed"]] = None,
    from_: Optional[datetime] = Query(None, alias="from"),
    to: Optional[datetime] = None,
    page: Page = Depends(),
    _: Current = Depends(require("view")),
    db: AsyncSession = Depends(get_db),
):
    await get_zone(db, zone_id, "irrigation")
    return await event_page(db, zone_id, "irrigation", page, type, aware(from_) if from_ else None, aware(to) if to else None)


@router.post("/{zone_id}/beds/{bed_id}/run")
async def run_bed(zone_id: uuid.UUID, bed_id: uuid.UUID, body: RunIn, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    _, _, rows = await _zone(db, zone_id)
    bed = _bed(rows, bed_id)
    return await send_command(db, current, _live(zone_id), output_key(bed), "run", body.model_dump(), bed.id)


@router.post("/{zone_id}/beds/{bed_id}/stop")
async def stop_bed(zone_id: uuid.UUID, bed_id: uuid.UUID, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    _, _, rows = await _zone(db, zone_id)
    bed = _bed(rows, bed_id)
    return await send_command(db, current, _live(zone_id), output_key(bed), "stop", {}, bed.id)


@router.post("/{zone_id}/stop-all")
async def stop_all(zone_id: uuid.UUID, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    await get_zone(db, zone_id, "irrigation")
    return await send_command(db, current, _live(zone_id), "irrigation", "stop_all", {})


@router.patch("/{zone_id}/settings")
async def irrigation_settings(zone_id: uuid.UUID, body: SettingsIn, current: Current = Depends(require("settings")), db: AsyncSession = Depends(get_db)):
    """Zone and bed settings in one change (FR-IRR-23 to FR-IRR-25). The node applies them without new firmware."""
    zone, node, rows = await _zone(db, zone_id)
    parts = [p for p in rows if p.parent_id]
    before = load_irrigation(zone.settings).model_dump()
    wanted = {**before, **body.model_dump(exclude_unset=True, exclude={"beds"})}
    if wanted["source"] == "pump":
        wanted["beds_at_once"] = 1  # a pump waters one bed at a time (FR-IRR-28)
    errors: Dict[str, Any] = {}
    try:
        after = IrrigationSettings(**wanted).model_dump()
    except ValidationError as exc:
        raise AppError("validation_error", {"settings": exc.errors(include_url=False, include_context=False)})
    if after["source"] == "pump":
        for kind, name in (("pump", "a pump"), ("float", "a tank float switch")):
            if not any(p.type == kind and p.is_enabled for p in parts):
                errors["source"] = f"Water from a pump needs {name}. Add it on the Devices page first."
    probes = {output_key(p) for p in parts if p.type == "moisture" and p.is_enabled}
    beds = {p.id: p for p in parts if p.type == "bed"}
    new_beds: Dict[uuid.UUID, Dict[str, Any]] = {}
    for bed_id, change in body.beds.items():
        bed = beds.get(bed_id)
        if bed is None:
            raise AppError("not_found")
        try:
            new_beds[bed_id] = BedSettings(**{**load_bed(bed).out(), **change}).out()
        except ValidationError as exc:
            errors[str(bed_id)] = exc.errors(include_url=False, include_context=False)
            continue
        if new_beds[bed_id]["probe"] and new_beds[bed_id]["probe"] not in probes:
            errors[str(bed_id)] = "This probe is not fitted or is disabled"
    chosen = [s["probe"] for b, s in ((b, new_beds.get(b.id) or load_bed(b).out()) for b in beds.values()) if s["probe"]]
    if len(chosen) != len(set(chosen)):
        errors["probe"] = "Each probe belongs to one bed"
    if errors:
        raise AppError("validation_error", errors)
    changes: Dict[str, Any] = {k: {"from": before[k], "to": v} for k, v in after.items() if v != before[k]}
    for bed_id, settings in new_beds.items():
        bed = beds[bed_id]
        old = load_bed(bed).out()
        diff = {k: {"from": old[k], "to": v} for k, v in settings.items() if v != old[k]}
        if diff:
            changes[f"bed:{output_key(bed)}"] = diff
            bed.config = {**bed.config, **settings}
    if changes:
        zone.settings = after
        if node:
            node.config_version += 1
        log_event(db, "irrigation.settings_changed", current=current, zone_id=zone.id, device_id=node.id if node else None, details={"changes": changes})
        await db.commit()
        await runtime.reload()
        if node:
            await publish_config(db, node.id)
    return irrigation_out(zone, node, rows)


@router.post("/{zone_id}/beds/{bed_id}/calibrate")
async def calibrate(zone_id: uuid.UUID, bed_id: uuid.UUID, body: CalibrateIn, current: Current = Depends(require("calibrate")),
                    db: AsyncSession = Depends(get_db)):
    """One step of the probe calibration of a bed: first in air, then in water. The node keeps the values."""
    _, _, rows = await _zone(db, zone_id)
    key = load_bed(_bed(rows, bed_id)).probe
    probe = next((p for p in rows if p.type == "moisture" and output_key(p) == key), None) if key else None
    if probe is None:
        raise AppError("validation_error", {"bed_id": "This bed has no moisture probe"})
    result = await send_command(db, current, _live(zone_id), key, "calibrate", body.model_dump(), probe.id)
    if result["data"].get("complete"):
        probe.calibration = result["data"].get("calibration", {})
        probe.calibrated_at = clock.now()
        await db.commit()
    return result
