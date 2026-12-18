"""Shared helpers for the routers: paging, names and the JSON views of zones, devices and nodes."""
import json
import uuid
from datetime import timedelta
from typing import Any, Dict, Iterable, List, Optional

from fastapi import Query, Response
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Device, EventLog, Zone
from app.services.clock import clock, iso
from app.services.farm import CONTROLS, load_poultry, output_key
from app.services.hydro import UNITS, load_settings
from app.services.runtime import runtime
from app.services.schedules import LOCAL


def fast_json(data: Any) -> Response:
    """For large answers: FastAPI's own conversion takes longer than reading the data (NFR-PERF-03)."""
    return Response(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=_text), media_type="application/json")


def _text(value: Any) -> str:
    if isinstance(value, uuid.UUID):
        return str(value)
    return value.isoformat()  # date and time; anything else is a programming error


class Page:
    def __init__(self, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
        self.page, self.page_size = page, page_size

    async def run(self, db: AsyncSession, stmt: Select) -> tuple[list, int]:
        total = await db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        rows = (await db.scalars(stmt.offset((self.page - 1) * self.page_size).limit(self.page_size))).all()
        return list(rows), total or 0

    def wrap(self, items: list, total: int) -> Dict[str, Any]:
        return {"items": items, "total": total, "page": self.page, "page_size": self.page_size}


class Names(BaseModel):
    name_en: Optional[str] = Field(None, max_length=80)
    name_km: Optional[str] = Field(None, max_length=80)

    @field_validator("name_en", "name_km")
    @classmethod
    def _strip(cls, value: Optional[str]) -> Optional[str]:
        return (value or "").strip() or None


class RequiredNames(Names):
    @model_validator(mode="after")
    def _one(self):
        if not self.name_en and not self.name_km:
            raise ValueError("Give a name in English or Khmer")
        return self


def names(row: Any) -> Dict[str, Optional[str]]:
    """If one language is empty the other is shown (FR-I18N-04)."""
    return {"name_en": row.name_en or row.name_km, "name_km": row.name_km or row.name_en}


async def get_zone(db: AsyncSession, zone_id: uuid.UUID, kind: Optional[str] = None) -> Zone:
    zone = await db.get(Zone, zone_id)
    if zone is None or zone.removed_at or (kind and zone.type != kind):
        raise AppError("not_found")
    return zone


async def get_node(db: AsyncSession, device_id: uuid.UUID) -> Device:
    node = await db.get(Device, device_id)
    if node is None or node.removed_at or node.parent_id:
        raise AppError("not_found")
    return node


def zone_out(zone: Zone) -> Dict[str, Any]:
    return {"id": str(zone.id), **names(zone), "type": zone.type}


def device_out(device: Device) -> Dict[str, Any]:
    return {
        "id": str(device.id),
        "parent_id": str(device.parent_id) if device.parent_id else None,
        "device_uid": device.device_uid,
        "zone_id": str(device.zone_id),
        **names(device),
        "type": device.type,
        "channel": device.channel,
        "unit": device.unit,
        "safety_class": device.safety_class,
        "max_runtime_sec": device.max_runtime_sec,
        "restore_last": bool((device.config or {}).get("restore")),
        "button": (device.config or {}).get("button"),
        "is_enabled": device.is_enabled,
        "config_version": device.config_version,
        "calibrated_at": iso(device.calibrated_at),
    }


def live_out(device_id: uuid.UUID) -> Dict[str, Any]:
    """Live values of a node, from memory (NFR-PERF-03)."""
    node = runtime.by_id(device_id)
    if node is None:
        return {"online": False, "last_seen_at": None, "readings": {}, "state": {}, "heartbeat": {}, "applied_version": None}
    return {
        "online": node.online,
        "last_seen_at": iso(node.last_seen),
        "readings": {m: {**r, "unit": UNITS.get(m, "")} for m, r in node.readings.items()},
        "state": node.state,
        "heartbeat": node.heartbeat,
        "applied_version": node.state.get("config_version"),
    }


def outputs_out(rows: Iterable[Device]) -> List[Dict[str, Any]]:
    """The switchable outputs of a house or poultry zone with the state that their node reported (FR-HOUSE-02)."""
    rows = list(rows)
    nodes = {d.id: d for d in rows if d.parent_id is None}
    out = []
    for part in rows:
        node = nodes.get(part.parent_id)
        if node is None or part.type not in CONTROLS.get(node.type, set()):
            continue
        live = live_out(node.id)
        state = (live["state"].get("outputs") or {}).get(output_key(part))
        out.append({**device_out(part), "online": live["online"], "state_ts": live["state"].get("ts"), "maintenance": bool(live["state"].get("maintenance_sec")),
                    "on": state["on"] if state else None, "source": state["source"] if state else None,
                    "remaining_sec": state["remaining_sec"] if state else None, "cutoff": bool(state and state.get("cutoff"))})
    return out


def poultry_out(zone: Zone, node: Optional[Device], rows: Iterable[Device]) -> Dict[str, Any]:
    settings, live, rows = load_poultry(zone.settings), live_out(node.id if node else uuid.UUID(int=0)), list(rows)
    day = (clock.now().astimezone(LOCAL).date() - settings.brooding_start).days + 1 if settings.brooding_start else None
    return {
        **zone_out(zone),
        "node": {**device_out(node), **live} if node else None,
        "settings": settings.model_dump(mode="json"),
        "outputs": outputs_out(rows),
        "sensors": [device_out(p) for p in rows if p.parent_id and p.unit],
        "flock_day": day,
        "settings_applied": bool(node) and live["applied_version"] == node.config_version,
    }


async def event_page(db: AsyncSession, zone_id: uuid.UUID, section: str, page: Page, kind: Optional[str] = None, start: Any = None, end: Any = None) -> Dict[str, Any]:
    """Records of one zone, newest first."""
    stmt = select(EventLog).where(EventLog.zone_id == zone_id, EventLog.event_type == f"{section}.{kind}" if kind else EventLog.event_type.like(f"{section}.%"))
    if start:
        stmt = stmt.where(EventLog.ts >= start)
    if end:
        stmt = stmt.where(EventLog.ts < end)
    rows, total = await page.run(db, stmt.order_by(EventLog.ts.desc()))
    return page.wrap([{"id": str(r.id), "ts": iso(r.ts), "type": r.event_type.removeprefix(f"{section}."), "result": r.result, "details": r.details}
                      for r in rows], total)


def hydro_out(zone: Zone, node: Optional[Device], probes: Iterable[Device]) -> Dict[str, Any]:
    settings = load_settings(zone.settings)
    live = live_out(node.id) if node else live_out(uuid.UUID(int=0))
    level = live["readings"].get("level", {}).get("value")
    due = clock.now() - timedelta(days=settings.calibration_reminder_days)
    calibration = {
        p.type: {"calibrated_at": iso(p.calibrated_at), "due": p.calibrated_at is None or p.calibrated_at <= due}
        for p in probes if p.type in ("ph", "ec")
    }
    return {
        **zone_out(zone),
        "node": {**device_out(node), **live} if node else None,
        "settings": settings.model_dump(),
        "level_litres": round(level * settings.tank_capacity_l / 100, 1) if level is not None else None,
        "calibration": calibration,
        "settings_applied": bool(node) and live["applied_version"] == node.config_version,
    }
