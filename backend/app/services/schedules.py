"""Schedules (FR-SCHED). The worker finds due occurrences; the backend, which holds the MQTT link, runs them.

Worker: every second it puts each due occurrence in the Redis list `sched:queue` and then moves its cursor.
Backend: takes one from the list, makes sure it never ran, sends the command and records the result.
So a stop of either side delays an occurrence or makes it `missed`, but never repeats it.
"""
import asyncio
import ctypes
import json
import logging
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from redis.exceptions import RedisError
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import Device, EventLog, Schedule, Zone
from app.services.clock import clock, iso

log = logging.getLogger("shf.schedules")
LOCAL = timezone(timedelta(hours=7))  # Phnom Penh has no daylight saving time
LATE_SEC = 120
QUEUE, CURSOR = "sched:queue", "sched:cursor"
LOOK_BACK = timedelta(days=7)
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")


def occurrences(schedule: Schedule, after: datetime) -> Iterator[datetime]:
    """Endless: each set time later than `after`, in UTC."""
    hour, minute = map(int, schedule.time_local.split(":"))
    day = after.astimezone(LOCAL).replace(hour=hour, minute=minute, second=0, microsecond=0)
    while schedule.days_of_week:
        if day > after and day.isoweekday() in schedule.days_of_week:
            yield day.astimezone(timezone.utc)
        day += timedelta(days=1)


# ---------------------------------------------------------------- worker side
def kernel_synchronised() -> bool:
    """The host kernel knows whether NTP has set the clock. A container may read this, but not change it."""
    if not sys.platform.startswith("linux"):
        return True  # development on a PC
    state = ctypes.CDLL(None, use_errno=True).adjtimex(ctypes.create_string_buffer(512))
    return state not in (-1, 5)  # 5 = TIME_ERROR


async def clock_ready() -> bool:
    """True after the first synchronisation since the host started (NFR-REL-06).

    The kernel drops its mark after some hours without Internet, although the clock is still good.
    So one success counts until the next boot.
    """
    if get_settings().CLOCK_TRUSTED:
        return True
    boot = BOOT_ID.read_text().strip() if BOOT_ID.exists() else "none"
    if await get_redis().get("clock:synced") == boot:
        return True
    if kernel_synchronised():
        await get_redis().set("clock:synced", boot)
        return True
    return False


async def find_due() -> int:
    """One pass of the worker. Returns the number of occurrences found."""
    redis, now = get_redis(), clock.now()
    ready = await clock_ready()
    await redis.set("worker:clock", "ok" if ready else "unsynchronised", ex=90)
    if not ready:
        return 0
    stored = await redis.get(CURSOR)
    if stored is None:
        await redis.set(CURSOR, now.isoformat())
        return 0
    cursor = max(datetime.fromisoformat(stored), now - LOOK_BACK)
    if cursor.replace(second=0, microsecond=0) >= now.replace(second=0, microsecond=0):
        return 0  # set times are whole minutes, so the database is read once a minute
    found: List[str] = []
    async with SessionLocal() as db:
        for schedule in await db.scalars(select(Schedule).where(Schedule.is_enabled.is_(True))):
            for due in occurrences(schedule, max(cursor, schedule.changed_at)):
                if due > now:
                    break
                found.append(json.dumps({"schedule_id": str(schedule.id), "due": iso(due)}))
    if found:
        await redis.rpush(QUEUE, *found)
    await redis.set(CURSOR, now.isoformat())  # last, so a crash before this line repeats the search and loses nothing
    return len(found)


# ---------------------------------------------------------------- backend side
running: set[asyncio.Task] = set()


async def take_due() -> None:
    """Start every waiting occurrence. A slow node does not delay the others."""
    while True:
        try:
            item = await get_redis().lpop(QUEUE)
        except RedisError:
            return
        if item is None:
            return
        data = json.loads(item)
        task = asyncio.create_task(execute(uuid.UUID(data["schedule_id"]), datetime.fromisoformat(data["due"].replace("Z", "+00:00"))))
        running.add(task)
        task.add_done_callback(_finished)


def _finished(task: asyncio.Task) -> None:
    running.discard(task)
    if not task.cancelled() and task.exception():
        log.error("schedule failed", exc_info=task.exception())


async def execute(schedule_id: uuid.UUID, due: datetime) -> Optional[str]:
    """Run one occurrence at most once and record its result (FR-SCHED-05 to FR-SCHED-07)."""
    from app.services.alerts import Subject, engine
    from app.services.audit import log_event
    from app.services.hub import hub

    source_id = f"sched:{schedule_id}:{iso(due)}"
    if not await get_redis().set(f"sched:done:{schedule_id}:{iso(due)}", "1", nx=True, ex=86400):
        return None
    async with SessionLocal() as db:
        if await db.scalar(select(EventLog.id).where(EventLog.source_event_id == source_id)):
            return None  # it ran before Redis lost its data
        row = (await db.execute(select(Schedule, Device, Zone).join(Device, Device.id == Schedule.device_id)
                                .join(Zone, Zone.id == Device.zone_id).where(Schedule.id == schedule_id))).first()
        if row is None or not row[0].is_enabled:
            return None  # deleted or switched off a moment ago
        schedule, part, zone = row
        result, reason, cmd_id = await _run(schedule, part, (clock.now() - due).total_seconds())
        log_event(db, "schedule.result", actor_type="schedule", device_id=part.id, zone_id=zone.id, result=result, ref_id=schedule.id,
                  source_event_id=source_id,
                  details={"schedule_id": str(schedule.id), "due": iso(due), "action": schedule.action, "duration_sec": schedule.duration_sec,
                           "reason": reason, "cmd_id": cmd_id})
        await db.commit()
    log.info("schedule finished", extra={"schedule_id": str(schedule.id), "result": result})
    hub.broadcast("schedule.result", {"schedule_id": str(schedule.id), "result": result, "ts": iso(clock.now())})
    if result == "success":
        await settle(part.id)
    elif result != "skipped" and (part.safety_class == "high_power" or zone.type != "house"):
        subject = Subject(part.id, zone.id, {"device_en": part.name_en or part.name_km, "device_km": part.name_km or part.name_en,
                                             "zone_en": zone.name_en or zone.name_km, "zone_km": zone.name_km or zone.name_en})
        await engine.condition("schedule_failed", True, subject, reason=reason or result, time_local=schedule.time_local, action=schedule.action)
    return result


async def _run(schedule: Schedule, part: Device, late: float) -> Tuple[str, Optional[str], Optional[str]]:
    """(result, reason, command id) of one occurrence."""
    from app.services.commands import transmit
    from app.services.farm import output_key
    from app.services.runtime import runtime

    if late > LATE_SEC:
        return "missed", None, None
    node = runtime.by_id(part.parent_id)
    if node is None or not part.is_enabled or part.removed_at:
        return "skipped", "disabled", None
    if node.online and node.state.get("maintenance_sec"):
        return "skipped", "maintenance_active", None
    params: Dict[str, Any] = {**schedule.params, **({"duration_sec": schedule.duration_sec} if schedule.duration_sec else {})}
    if node.type == "irrigation_node" and schedule.action == "on":
        params["trigger"] = "schedule"  # skipped in rain, and refused when it would pass the daily limit (FR-IRR-38, FR-IRR-41)
    answer = await transmit(node, output_key(part), schedule.action, params)
    if answer.reason in ("maintenance_active", "rain_hold"):
        return "skipped", answer.reason, answer.cmd_id
    if answer.reason in (None, "timeout", "device_offline"):
        return answer.reason or "success", None, answer.cmd_id
    if answer.reason == "broker_unavailable":
        return "device_offline", answer.reason, answer.cmd_id
    return "rejected", answer.reason, answer.cmd_id


async def settle(part_id: uuid.UUID) -> None:
    """The output obeys again, so alerts about one event on it are closed."""
    from app.services.alerts import Subject, engine

    for code in ("schedule_failed", "runtime_cutoff"):
        await engine.condition(code, False, Subject(part_id))
