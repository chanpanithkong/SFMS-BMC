"""Schedules (FR-SCHED): create, view, change and delete. `services/schedules.py` runs them."""
import itertools
import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.common import names
from app.api.farm import check_action, get_output
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.models import Device, EventLog, Schedule, Zone
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.hydro import TIME
from app.services.schedules import occurrences

router = APIRouter(prefix="/schedules")
FIELDS = ("device_id", "action", "params", "days_of_week", "time_local", "duration_sec", "is_enabled")
DAY_MIN = 24 * 60


class ScheduleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: uuid.UUID
    action: Literal["on", "off", "auto"]
    params: Dict[str, Any] = Field({}, max_length=0, description="Reserved for air conditioners (FR-HOUSE-05)")
    days_of_week: List[int] = Field(min_length=1, max_length=7, description="1 = Monday to 7 = Sunday")
    time_local: str = Field(pattern=TIME, description="Phnom Penh time")
    duration_sec: Optional[int] = Field(None, ge=1)
    is_enabled: bool = True
    accept_conflict: bool = Field(False, description="Save although another schedule does something else at that time")
    accept_unattended: bool = Field(False, description="The admin accepted that a high-power device will start with nobody present")

    @field_validator("days_of_week")
    @classmethod
    def _days(cls, value: List[int]) -> List[int]:
        if not set(value) <= set(range(1, 8)):
            raise ValueError("use 1 (Monday) to 7 (Sunday)")
        return sorted(set(value))


async def _rows(db: AsyncSession, schedule_id: Optional[uuid.UUID] = None) -> List[Dict[str, Any]]:
    stmt = select(Schedule, Device, Zone).join(Device, Device.id == Schedule.device_id).join(Zone, Zone.id == Device.zone_id)
    if schedule_id:
        stmt = stmt.where(Schedule.id == schedule_id)
    rows = (await db.execute(stmt.order_by(Schedule.time_local, Schedule.created_at))).all()
    newest = select(EventLog.ref_id, func.max(EventLog.ts).label("ts")).where(
        EventLog.event_type == "schedule.result", EventLog.ref_id.in_([s.id for s, _, _ in rows])).group_by(EventLog.ref_id).subquery()
    last = {e.ref_id: e for e in await db.scalars(
        select(EventLog).join(newest, (newest.c.ref_id == EventLog.ref_id) & (newest.c.ts == EventLog.ts)).where(EventLog.event_type == "schedule.result"))}
    now = clock.now()
    out = []
    for schedule, device, zone in rows:
        result = last.get(schedule.id)
        out.append({
            "id": str(schedule.id), "device_id": str(device.id), "device": names(device), "device_type": device.type, "safety_class": device.safety_class,
            "zone": {"id": str(zone.id), "type": zone.type, **names(zone)}, "action": schedule.action, "days_of_week": schedule.days_of_week,
            "time_local": schedule.time_local, "duration_sec": schedule.duration_sec, "is_enabled": schedule.is_enabled,
            "next": [iso(t) for t in itertools.islice(occurrences(schedule, now), 5)] if schedule.is_enabled else [],
            "last": {"result": result.result, "reason": result.details.get("reason"), "due": result.details.get("due")} if result else None,
        })
    return out


def _minutes(schedule: Any) -> List[int]:
    """Set times as minutes of the week."""
    hour, minute = map(int, schedule.time_local.split(":"))
    return [(day - 1) * DAY_MIN + hour * 60 + minute for day in schedule.days_of_week]


async def _check(db: AsyncSession, body: ScheduleIn, current: Current, own_id: Optional[uuid.UUID]) -> tuple[Device, Optional[int]]:
    part, node = await get_output(db, body.device_id)
    strong = part.safety_class == "high_power"
    if strong and not current.can("schedules.high_power"):
        raise AppError("forbidden")
    if strong and body.action == "on" and body.duration_sec is None:
        raise AppError("validation_error", {"duration_sec": "A high-power device needs a duration"})
    duration = check_action(part, node.type, body.action, body.duration_sec)
    if body.is_enabled and not body.accept_conflict:
        others = await db.scalars(select(Schedule).where(Schedule.device_id == part.id, Schedule.is_enabled.is_(True)))
        for other in others:
            gaps = (abs(a - b) for a in _minutes(body) for b in _minutes(other))
            if other.id != own_id and other.action != body.action and any(min(g, 7 * DAY_MIN - g) <= 1 for g in gaps):
                raise AppError("schedule_conflict", {"schedule_id": str(other.id), "action": other.action, "time_local": other.time_local, **names(part)})
    if strong and body.action == "on" and not body.accept_unattended:
        raise AppError("unattended_warning")
    return part, duration


@router.get("")
async def list_schedules(_: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    return await _rows(db)


@router.post("", status_code=201)
async def create_schedule(body: ScheduleIn, current: Current = Depends(require("schedules")), db: AsyncSession = Depends(get_db)):
    part, duration = await _check(db, body, current, None)
    schedule = Schedule(id=uuid.uuid4(), created_by=current.user.id, created_at=clock.now(), changed_at=clock.now(),
                        **{**body.model_dump(include=set(FIELDS)), "duration_sec": duration})
    db.add(schedule)
    log_event(db, "schedule.created", current=current, device_id=part.id, zone_id=part.zone_id, details=_details(schedule, body, part))
    await db.commit()
    return (await _rows(db, schedule.id))[0]


def _details(schedule: Schedule, body: ScheduleIn, part: Device) -> Dict[str, Any]:
    values = {name: getattr(schedule, name) for name in FIELDS if name not in ("device_id", "params")}
    accepted = {"unattended_accepted": True} if part.safety_class == "high_power" and schedule.action == "on" else {}
    return {"schedule_id": str(schedule.id), **values, **accepted, **({"conflict_accepted": True} if body.accept_conflict else {})}


async def _own(db: AsyncSession, schedule_id: uuid.UUID, current: Current) -> tuple[Schedule, Device]:
    row = (await db.execute(select(Schedule, Device).join(Device, Device.id == Schedule.device_id).where(Schedule.id == schedule_id))).first()
    if row is None:
        raise AppError("not_found")
    if row[1].safety_class == "high_power" and not current.can("schedules.high_power"):
        raise AppError("forbidden")
    return row[0], row[1]


@router.patch("/{schedule_id}")
async def update_schedule(schedule_id: uuid.UUID, body: Dict[str, Any], current: Current = Depends(require("schedules")), db: AsyncSession = Depends(get_db)):
    schedule, part = await _own(db, schedule_id, current)
    if body.get("is_enabled") is False and set(body) == {"is_enabled"}:
        schedule.is_enabled = False  # switching off always works, even when the device has changed since
        log_event(db, "schedule.changed", current=current, device_id=part.id, zone_id=part.zone_id,
                  details={"schedule_id": str(schedule.id), "is_enabled": False})
    else:
        wanted = ScheduleIn(**{**{name: getattr(schedule, name) for name in FIELDS}, **body})
        part, duration = await _check(db, wanted, current, schedule.id)
        for name in FIELDS:
            setattr(schedule, name, getattr(wanted, name))
        schedule.duration_sec, schedule.changed_at = duration, clock.now()
        log_event(db, "schedule.changed", current=current, device_id=part.id, zone_id=part.zone_id, details=_details(schedule, wanted, part))
    await db.commit()
    return (await _rows(db, schedule.id))[0]


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(schedule_id: uuid.UUID, current: Current = Depends(require("schedules")), db: AsyncSession = Depends(get_db)):
    schedule, part = await _own(db, schedule_id, current)
    log_event(db, "schedule.deleted", current=current, device_id=part.id, zone_id=part.zone_id,
              details={"schedule_id": str(schedule.id), "action": schedule.action, "time_local": schedule.time_local, "days_of_week": schedule.days_of_week})
    await db.delete(schedule)
    await db.commit()
