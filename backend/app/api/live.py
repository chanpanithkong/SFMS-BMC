"""Zones, devices, readings, hydroponics and alerts for all signed-in users."""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.common import Page, device_out, event_page, fast_json, get_zone, hydro_out, live_out, outputs_out, poultry_out, zone_out
from app.api.irrigation import irrigation_out
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.models import CameraPhoto, Device, EventLog, SensorHourly, SensorReading, User, Zone
from app.services.alerts import engine
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.commands import publish_config, send_command
from app.services.hydro import DOSE_CHANNELS, HydroSettings, load_settings
from app.services.runtime import aware, runtime

router = APIRouter()


# ---- zones and devices ----
async def _zones(db: AsyncSession, kind: Optional[str] = None) -> list:
    stmt = select(Zone).where(Zone.removed_at.is_(None)).order_by(Zone.created_at)
    zones = (await db.scalars(stmt.where(Zone.type == kind) if kind else stmt)).all()
    devices = (await db.scalars(select(Device).where(Device.removed_at.is_(None)).order_by(Device.created_at))).all()
    by_zone: Dict[uuid.UUID, list] = {}
    for d in devices:
        by_zone.setdefault(d.zone_id, []).append(d)
    out = []
    for zone in zones:
        own = by_zone.get(zone.id, [])
        nodes = [d for d in own if d.parent_id is None]
        item = {**zone_out(zone), "nodes": [{**device_out(n), **live_out(n.id)} for n in nodes]}
        if zone.type == "hydroponic":
            item["hydro"] = hydro_out(zone, nodes[0] if nodes else None, own)
        elif zone.type == "poultry":
            item["poultry"] = poultry_out(zone, nodes[0] if nodes else None, own)
        elif zone.type == "irrigation":
            item["irrigation"] = irrigation_out(zone, nodes[0] if nodes else None, own)
        else:
            item["outputs"] = outputs_out(own)
        out.append(item)
    return out


@router.get("/zones")
async def zones(type: Optional[Literal["house", "poultry", "hydroponic", "irrigation"]] = None, _: Current = Depends(require("view")),
                db: AsyncSession = Depends(get_db)):
    return fast_json(await _zones(db, type))


@router.get("/devices")
async def devices(_: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Device).where(Device.removed_at.is_(None)).order_by(Device.created_at))).all()
    return fast_json([{**device_out(d), **({} if d.parent_id else live_out(d.id))} for d in rows])


@router.get("/devices/{device_id}")
async def device(device_id: uuid.UUID, _: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    row = await db.get(Device, device_id)
    if row is None:
        raise AppError("not_found")
    children = (await db.scalars(select(Device).where(Device.parent_id == row.id, Device.removed_at.is_(None)).order_by(Device.created_at))).all()
    return {**device_out(row), **({} if row.parent_id else live_out(row.id)), "children": [device_out(c) for c in children]}


@router.get("/devices/{device_id}/readings")
async def readings(
    device_id: uuid.UUID,
    from_: Optional[datetime] = Query(None, alias="from"),
    to: Optional[datetime] = None,
    interval: Literal["1m", "5m", "1h"] = "5m",
    metric: Optional[str] = Query(None, max_length=200, description="One metric or a comma-separated list"),
    _: Current = Depends(require("view")),
    db: AsyncSession = Depends(get_db),
):
    """Valid readings only; faults never appear in charts (FR-HYDRO-14)."""
    row = await db.get(Device, device_id)
    if row is None:
        raise AppError("not_found")
    end = aware(to) if to else clock.now()
    start = aware(from_) if from_ else end - timedelta(hours=24)
    longest = {"1m": timedelta(days=2), "5m": timedelta(days=8), "1h": timedelta(days=732)}[interval]
    if not timedelta(0) < end - start <= longest:
        raise AppError("validation_error", {"from": "range does not fit the interval"})
    node_id = row.parent_id or row.id
    wanted = [m.strip() for m in metric.split(",")] if metric else None
    if row.parent_id:
        wanted = [row.type]
    series: Dict[str, list] = {}
    if interval == "1h":
        stmt = select(SensorHourly.metric, SensorHourly.ts, SensorHourly.avg, SensorHourly.min, SensorHourly.max).where(
            SensorHourly.device_id == node_id, SensorHourly.ts >= start, SensorHourly.ts < end).order_by(SensorHourly.ts)
        if wanted:
            stmt = stmt.where(SensorHourly.metric.in_(wanted))
        for name, ts, avg, low, high in await db.execute(stmt):
            series.setdefault(name, []).append({"ts": iso(ts), "value": round(avg, 3), "min": low, "max": high})
        start = max(start, clock.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1))
    step = {"1m": 60, "5m": 300, "1h": 3600}[interval]
    # The database does the summary: 7 days are 40,000 rows, and reading them here would hold up all other requests
    bucket = (cast(extract("epoch", SensorReading.ts), BigInteger) // step).label("bucket")
    value = SensorReading.value
    stmt = select(SensorReading.metric, bucket, func.avg(value), func.min(value), func.max(value)).where(
        SensorReading.device_id == node_id, SensorReading.ts >= start, SensorReading.ts < end, SensorReading.quality == "good")
    if wanted:
        stmt = stmt.where(SensorReading.metric.in_(wanted))
    for name, number, avg, low, high in await db.execute(stmt.group_by(SensorReading.metric, bucket).order_by(bucket)):
        ts = iso(datetime.fromtimestamp(number * step, timezone.utc))
        points = series.setdefault(name, [])
        if not any(p["ts"] == ts for p in points[-2:]):  # the hour may already be summarised
            points.append({"ts": ts, "value": round(avg, 3), "min": low, "max": high})
    return fast_json({"device_id": str(node_id), "interval": interval, "series": series})


# ---- hydroponics ----
async def _hydro(db: AsyncSession, zone_id: uuid.UUID) -> tuple[Zone, Optional[Device], list]:
    zone = await get_zone(db, zone_id, "hydroponic")
    rows = (await db.scalars(select(Device).where(Device.zone_id == zone.id, Device.removed_at.is_(None)))).all()
    return zone, next((d for d in rows if d.parent_id is None), None), list(rows)


def _node_of(zone_id: uuid.UUID):
    node = runtime.by_zone(zone_id)
    if node is None:
        raise AppError("device_offline")
    return node


class RunIn(BaseModel):
    duration_sec: int = Field(ge=60, le=3600)


class PauseIn(BaseModel):
    duration_sec: int = Field(600, ge=60, le=1800)


class DoseIn(BaseModel):
    channel: Literal["ph_up", "ph_down", "nutrient_a", "nutrient_b"]
    duration_sec: int = Field(ge=1, le=10)
    confirmed: Literal[True] = Field(description="The person confirmed a message naming the zone and the liquid")


class CalibrateIn(BaseModel):
    probe: Literal["ph", "ec"]
    point: Literal["ph7", "ph4", "dry", "standard"]


@router.get("/hydroponics/zones/{zone_id}")
async def hydro_zone(zone_id: uuid.UUID, _: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    return hydro_out(*await _hydro(db, zone_id))


@router.get("/hydroponics/zones/{zone_id}/events")
async def hydro_events(
    zone_id: uuid.UUID,
    type: Optional[Literal["dose", "dosing_blocked", "circulation", "calibration", "maintenance", "fault", "boot", "settings_changed"]] = None,
    from_: Optional[datetime] = Query(None, alias="from"),
    to: Optional[datetime] = None,
    page: Page = Depends(),
    _: Current = Depends(require("view")),
    db: AsyncSession = Depends(get_db),
):
    await get_zone(db, zone_id, "hydroponic")
    return await event_page(db, zone_id, "hydro", page, type, aware(from_) if from_ else None, aware(to) if to else None)


@router.post("/hydroponics/zones/{zone_id}/circulation/run")
async def circulation_run(zone_id: uuid.UUID, body: RunIn, current: Current = Depends(require("circulation")), db: AsyncSession = Depends(get_db)):
    await get_zone(db, zone_id, "hydroponic")
    return await send_command(db, current, _node_of(zone_id), "circulation", "run", body.model_dump())


@router.post("/hydroponics/zones/{zone_id}/circulation/pause")
async def circulation_pause(zone_id: uuid.UUID, body: PauseIn, current: Current = Depends(require("circulation")), db: AsyncSession = Depends(get_db)):
    await get_zone(db, zone_id, "hydroponic")
    return await send_command(db, current, _node_of(zone_id), "circulation", "pause", body.model_dump())


@router.post("/hydroponics/zones/{zone_id}/circulation/resume")
async def circulation_resume(zone_id: uuid.UUID, current: Current = Depends(require("circulation")), db: AsyncSession = Depends(get_db)):
    """End a run or pause early and return to the programme."""
    await get_zone(db, zone_id, "hydroponic")
    return await send_command(db, current, _node_of(zone_id), "circulation", "resume", {})


@router.patch("/hydroponics/zones/{zone_id}/settings")
async def hydro_settings(zone_id: uuid.UUID, body: Dict[str, Any], current: Current = Depends(require("settings")), db: AsyncSession = Depends(get_db)):
    zone, node, rows = await _hydro(db, zone_id)
    before = load_settings(zone.settings).model_dump()
    after = HydroSettings(**{**before, **body}).model_dump()
    changes = {k: {"from": before[k], "to": v} for k, v in after.items() if v != before[k]}
    # Sending auto_ph or auto_ec = true again re-enables dosing that stopped without effect (FR-HYDRO-20),
    # and auto_topup = true opens the valve again after a fill that reached its time limit (FR-HYDRO-11)
    resets = [loop for loop in ("ph", "ec", "topup") if body.get(f"auto_{loop}") is True]
    if changes or resets:
        zone.settings = after
        if node:
            node.config = {**node.config, **{f"{r}_reset": node.config.get(f"{r}_reset", 0) + 1 for r in resets}}
            node.config_version += 1
        log_event(db, "hydro.settings_changed", current=current, zone_id=zone.id, device_id=node.id if node else None,
                  details={"changes": changes, "dosing_enabled": resets})
        await db.commit()
        await runtime.reload()
        if node:
            await publish_config(db, node.id)
    return hydro_out(zone, node, rows)


@router.post("/hydroponics/zones/{zone_id}/dose")
async def manual_dose(zone_id: uuid.UUID, body: DoseIn, current: Current = Depends(require("dose")), db: AsyncSession = Depends(get_db)):
    await get_zone(db, zone_id, "hydroponic")
    assert body.channel in DOSE_CHANNELS
    return await send_command(db, current, _node_of(zone_id), body.channel, "dose", {"duration_sec": body.duration_sec})


@router.post("/hydroponics/zones/{zone_id}/calibrate")
async def calibrate(zone_id: uuid.UUID, body: CalibrateIn, current: Current = Depends(require("calibrate")), db: AsyncSession = Depends(get_db)):
    """One calibration step. The node stores the values and returns them with the second point."""
    if body.point not in {"ph": ("ph7", "ph4"), "ec": ("dry", "standard")}[body.probe]:
        raise AppError("validation_error", {"point": "does not belong to this probe"})
    _, _, rows = await _hydro(db, zone_id)
    result = await send_command(db, current, _node_of(zone_id), body.probe, "calibrate", {"point": body.point})
    probe = next((d for d in rows if d.type == body.probe and d.parent_id), None)
    if result["data"].get("complete") and probe:
        probe.calibration = result["data"].get("calibration", {})
        probe.calibrated_at = clock.now()
        await db.commit()
    return result


# ---- alerts ----
@router.get("/alerts")
async def alerts(
    status: Literal["active", "past", "all"] = "active",
    severity: Optional[Literal["info", "warning", "critical"]] = None,
    zone_id: Optional[uuid.UUID] = None,
    page: Page = Depends(),
    _: Current = Depends(require("view")),
    db: AsyncSession = Depends(get_db),
):
    cleared = aliased(EventLog)
    is_cleared = select(cleared.id).where(cleared.ref_id == EventLog.id, cleared.event_type == "alert.cleared").exists()
    stmt = select(EventLog).where(EventLog.event_type == "alert.raised")
    if status != "all":
        stmt = stmt.where(is_cleared if status == "past" else ~is_cleared)
    if severity:
        stmt = stmt.where(EventLog.severity == severity)
    if zone_id:
        stmt = stmt.where(EventLog.zone_id == zone_id)
    rows, total = await page.run(db, stmt.order_by(EventLog.ts.desc()))
    follow = (
        await db.execute(
            select(EventLog, User).outerjoin(User, User.id == EventLog.actor_id)
            .where(EventLog.ref_id.in_([r.id for r in rows]), EventLog.event_type.in_(["alert.cleared", "alert.acked", "alert.photos"])).order_by(EventLog.ts)
        )
    ).all()
    kept = {str(p) for p in await db.scalars(select(CameraPhoto.id).where(CameraPhoto.alert_id.in_([r.id for r in rows])))}
    live = {a.alert_id: a.details for a in engine.active.values()}
    items = []
    for row in rows:
        own = [(e, u) for e, u in follow if e.ref_id == row.id]
        end = next((e for e, _u in own if e.event_type == "alert.cleared"), None)
        ack, who = next(((e, u) for e, u in own if e.event_type == "alert.acked"), (None, None))
        taken = next((e for e, _u in own if e.event_type == "alert.photos"), None)
        photos = [{"id": c["photo_id"] if c["photo_id"] in kept else None, "name_en": c["name_en"], "name_km": c["name_km"], "ts": iso(taken.ts),
                   "expired": bool(c["photo_id"]) and c["photo_id"] not in kept} for c in taken.details["cameras"]] if taken else []
        items.append({
            "photos": photos,
            "id": str(row.id), "severity": row.severity, "raised_at": iso(row.ts), "cleared_at": iso(end.ts) if end else None,
            "acked_at": iso(ack.ts) if ack else None, "acked_by": (who.display_name or who.username) if who else None,
            "zone_id": str(row.zone_id) if row.zone_id else None, "device_id": str(row.device_id) if row.device_id else None,
            "details": live.get(row.id, row.details),
        })
    return page.wrap(items, total)


@router.post("/alerts/{alert_id}/ack")
async def acknowledge(alert_id: uuid.UUID, current: Current = Depends(require("alerts.ack")), db: AsyncSession = Depends(get_db)):
    alert = await db.get(EventLog, alert_id)
    if alert is None or alert.event_type != "alert.raised":
        raise AppError("not_found")
    done = await db.scalar(select(EventLog).where(EventLog.ref_id == alert_id, EventLog.event_type == "alert.acked"))
    if done is None:
        done = log_event(db, "alert.acked", current=current, ref_id=alert_id, device_id=alert.device_id, zone_id=alert.zone_id)
        await db.commit()
        await engine.acknowledge(alert_id)
    return {"id": str(alert_id), "acked_at": iso(done.ts)}
