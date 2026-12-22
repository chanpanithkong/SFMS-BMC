"""Host and service health (FR-ADMIN-09 to FR-ADMIN-11)."""
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import psutil
from redis.exceptions import RedisError
from sqlalchemy import text

from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.services.alerts import Subject, engine
from app.services.clock import clock, iso
from app.services.runtime import runtime

BACKUP_STATUS = Path(os.environ.get("BACKUP_STATUS_FILE", "/backups/status.json"))
OFFSITE_STATUS = BACKUP_STATUS.with_name("offsite.json")
LIMITS = {"cpu": (85, 95), "cpu_temp": (75, 80), "ram": (85, 95), "disk": (80, 90)}


def grade(name: str, value: Optional[float]) -> str:
    """`unknown` only where the host has no such sensor, for example a PC without a CPU temperature reading."""
    if value is None:
        return "unknown"
    warning, critical = LIMITS[name]
    return "critical" if value >= critical else "warning" if value >= warning else "ok"


def cpu_temperature() -> Optional[float]:
    sensors = getattr(psutil, "sensors_temperatures", dict)() or {}
    for name in ("cpu_thermal", "coretemp", "k10temp", *sensors):
        if sensors.get(name):
            return round(max(t.current for t in sensors[name]), 1)
    return None


def host_values() -> Dict[str, Optional[float]]:
    return {"cpu": psutil.cpu_percent(interval=None), "cpu_temp": cpu_temperature(), "ram": psutil.virtual_memory().percent,
            "disk": psutil.disk_usage("/").percent}


async def _postgres() -> bool:
    async with SessionLocal() as db:
        await db.execute(text("SELECT 1"))
    return True


async def _redis() -> bool:
    return bool(await get_redis().ping())


async def _worker() -> bool:
    return bool(await get_redis().exists("worker:heartbeat"))


async def _clock() -> bool:
    """The worker reports whether schedules may run (NFR-REL-06)."""
    return await get_redis().get("worker:clock") == "ok"


async def probe(check) -> str:
    try:
        return "ok" if await asyncio.wait_for(check(), 1.5) else "critical"
    except Exception:  # any failure of a dependency is the answer, not an error of this endpoint
        return "critical"


def backup() -> Dict[str, Any]:
    try:
        data = json.loads(BACKUP_STATUS.read_text(encoding="utf-8"))
        finished = datetime.fromisoformat(data["finished_at"].replace("Z", "+00:00")).astimezone(timezone.utc)
        fresh = (clock.now() - finished).total_seconds() <= 26 * 3600
        return {"finished_at": iso(finished), "size_bytes": data.get("size_bytes"), "result": data.get("result"),
                "status": "ok" if fresh and data.get("result") == "ok" else "critical"}
    except (OSError, ValueError, KeyError):
        return {"finished_at": None, "size_bytes": None, "result": "missing", "status": "critical"}


def offsite() -> Optional[Dict[str, Any]]:
    """The encrypted copy on a second device (NFR-OPS-05), or None where it is not set up."""
    try:
        data = json.loads(OFFSITE_STATUS.read_text(encoding="utf-8"))
        finished = datetime.fromisoformat(data["finished_at"].replace("Z", "+00:00")).astimezone(timezone.utc)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError):
        return {"finished_at": None, "result": "unreadable", "status": "critical"}
    fresh = (clock.now() - finished).total_seconds() <= 26 * 3600
    return {"finished_at": iso(finished), "result": data.get("result"), "status": "ok" if fresh and data.get("result") == "ok" else "critical"}


async def _offsite() -> bool:
    state = offsite()
    return state is not None and state["status"] == "ok"


async def system_health() -> Dict[str, Any]:
    postgres, redis, worker, time = await asyncio.gather(probe(_postgres), probe(_redis), probe(_worker), probe(_clock))
    services = {"postgres": postgres, "redis": redis, "mqtt": "ok" if runtime.broker_connected else "critical", "worker": worker, "clock": time}
    from app.services.cameras import cameras  # here, because most installations have none

    if cameras.items:
        services["cameras"] = "ok" if await cameras.service.alive() else "critical"
    return {
        "host": {name: {"value": value, "status": grade(name, value)} for name, value in host_values().items()},
        "services": {name: {"value": "up" if status == "ok" else "down", "status": status} for name, status in services.items()},
        "backup": backup(),
        "offsite": offsite(),
        "checked_at": iso(clock.now()),
    }


async def watch_health(started: datetime) -> None:
    """Feed the server rules (FR-ADMIN-10). New installations get time to start the worker and make a first backup."""
    server = Subject()
    for name, value in host_values().items():
        if value is not None and name in ("cpu_temp", "ram", "disk"):
            await engine.reading(name, value, server)
    age = (clock.now() - started).total_seconds()
    try:
        alive: Optional[bool] = bool(await get_redis().exists("worker:heartbeat"))
        time = await get_redis().get("worker:clock")
    except RedisError:
        alive = time = None
    await engine.condition("clock_unsynchronised", None if time is None else time != "ok", server)
    await engine.condition("worker_down", None if alive is None or (not alive and age < 90) else not alive, server)
    state = backup()
    bad = state["status"] != "ok"
    if bad and state["result"] == "missing" and age < 26 * 3600:
        return
    await engine.condition("backup_failed", bad, server)
