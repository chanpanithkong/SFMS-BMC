"""ARQ worker: Telegram, schedules, hourly summaries, retention and the worker heartbeat.

It is the only service with Internet access (NFR-SEC-07).
"""
import asyncio
import contextlib
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import httpx
from arq import Retry, cron, func
from arq.connections import RedisSettings
from sqlalchemy import delete, func as sql, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.database import SessionLocal, engine as db_engine
from app.core.logs import setup_logging
from app.models import EventLog, SensorHourly, SensorReading, User
from app.services.audit import log_event
from app.services.clock import clock
from app.services.schedules import find_due
from app.services.telegram import LINK_REPLIES, quiet_now, render, render_both, summaries

log = logging.getLogger("shf.worker")
GIVE_UP_AFTER = 24 * 3600
CODE = re.compile(r"^(?:/start\s+)?([A-HJ-NP-Z2-9]{10})$")


# ---- Telegram ----
async def call(http: httpx.AsyncClient, method: str, **body: Any) -> httpx.Response:
    return await http.post(f"https://api.telegram.org/bot{get_settings().TELEGRAM_BOT_TOKEN}/{method}", json=body)


async def deliver_alert(ctx: Dict[str, Any], payload: Dict[str, Any]) -> int:
    """Find the recipients and queue one message for each, so each one is retried on its own."""
    cfg, to = get_settings(), payload.get("recipients") or {}
    if not cfg.TELEGRAM_BOT_TOKEN:
        return 0
    async with SessionLocal() as db:
        users = (await db.scalars(select(User).where(User.is_active.is_(True), User.telegram_chat_id.is_not(None)))).all()
    chosen = [u for u in users if u.role in to.get("roles", []) or str(u.id) in to.get("user_ids", [])]
    hold = payload.get("severity") != "critical" and payload.get("kind") != "test"
    messages = []
    for user in chosen:
        text = render(payload, user.preferred_lang)
        if hold and quiet_now(user.quiet_start, user.quiet_end, clock.now()):
            await ctx["redis"].rpush(f"tg:quiet:{user.id}", text)  # sent together when quiet hours end (FR-ALERT-15)
            await ctx["redis"].expire(f"tg:quiet:{user.id}", 2 * 86400)
        else:
            messages.append((user.telegram_chat_id, text))
    if to.get("groups"):
        messages += [(chat, render_both(payload)) for chat in cfg.TELEGRAM_GROUP_CHAT_IDS]
    for chat, message in messages:
        await ctx["redis"].enqueue_job("send_telegram", chat, message, clock.now().timestamp(), _expires=GIVE_UP_AFTER + 3600)
    return len(messages)


async def send_telegram(ctx: Dict[str, Any], chat: str, message: str, created: float) -> str:
    """Retry with increasing delay, at most 4 minutes, for up to 24 h (FR-ALERT-09)."""
    if clock.now().timestamp() - created > GIVE_UP_AFTER:
        log.error("telegram message given up after 24 h")
        return "expired"
    delay = min(5 * 2 ** (ctx["job_try"] - 1), 240)
    try:
        answer = await call(ctx["http"], "sendMessage", chat_id=chat, text=message, parse_mode="HTML")
    except httpx.HTTPError as exc:
        log.warning("telegram not reachable: %s", type(exc).__name__)
        raise Retry(defer=delay)
    if answer.status_code == 429:
        raise Retry(defer=min(int(answer.json().get("parameters", {}).get("retry_after", delay)) + 1, 240))
    if answer.status_code >= 500:
        raise Retry(defer=delay)
    if answer.status_code != 200:
        log.error("telegram refused a message", extra={"status": answer.status_code})
        return "refused"
    return "sent"


async def flush_quiet(ctx: Dict[str, Any]) -> int:
    """Each minute: one summary for every user whose quiet hours have ended."""
    keys = [k.decode() if isinstance(k, bytes) else k async for k in ctx["redis"].scan_iter(match="tg:quiet:*")]
    if not keys:
        return 0
    async with SessionLocal() as db:
        users = {str(u.id): u for u in await db.scalars(select(User).where(User.id.in_([uuid.UUID(k.rsplit(":", 1)[1]) for k in keys])))}
    sent = 0
    for key in keys:
        user = users.get(key.rsplit(":", 1)[1])
        if user is not None and user.is_active and user.telegram_chat_id and quiet_now(user.quiet_start, user.quiet_end, clock.now()):
            continue
        async with ctx["redis"].pipeline(transaction=True) as pipe:
            held, _ = await pipe.lrange(key, 0, -1).delete(key).execute()
        if user is None or not user.is_active or not user.telegram_chat_id or not held:
            continue
        for text in summaries([h.decode() if isinstance(h, bytes) else h for h in held], user.preferred_lang):
            await ctx["redis"].enqueue_job("send_telegram", user.telegram_chat_id, text, clock.now().timestamp(), _expires=GIVE_UP_AFTER + 3600)
            sent += 1
    return sent


async def handle_update(ctx: Dict[str, Any], update: Dict[str, Any]) -> None:
    """Only a code-shaped message is answered. Everything else from any chat is ignored (FR-ALERT-12)."""
    message = update.get("message") or {}
    match = CODE.match((message.get("text") or "").strip())
    chat = message.get("chat") or {}
    if not match or chat.get("type") != "private":
        return
    user_id = await ctx["redis"].getdel(f"tg:link:{match.group(1)}")
    reply = "invalid"
    if user_id:
        async with SessionLocal() as db:
            user = await db.get(User, uuid.UUID(user_id.decode() if isinstance(user_id, bytes) else user_id))
            if user and user.is_active:
                user.telegram_chat_id = str(chat["id"])
                log_event(db, "user.telegram_linked", actor_type="user", actor_id=user.id)
                with contextlib.suppress(IntegrityError):  # the chat belongs to another account
                    await db.commit()
                    reply = "linked"
    with contextlib.suppress(httpx.HTTPError):
        await call(ctx["http"], "sendMessage", chat_id=chat["id"], text=LINK_REPLIES[reply])


async def poll_telegram(ctx: Dict[str, Any]) -> None:
    offset = 0
    while True:
        try:
            answer = await call(ctx["http"], "getUpdates", offset=offset, timeout=25, allowed_updates=["message"])
            answer.raise_for_status()
            for update in answer.json()["result"]:
                offset = update["update_id"] + 1
                await handle_update(ctx, update)
        except Exception as exc:  # no Internet, or a broken answer: wait and continue
            log.warning("telegram polling: %s", type(exc).__name__)
            await asyncio.sleep(15)


# ---- data jobs ----
async def summarise(_: Dict[str, Any], hours: int = 3) -> int:
    """Rebuild the hourly summary of the last hours, so late readings are included."""
    if db_engine.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    current, count = clock.now().replace(minute=0, second=0, microsecond=0), 0
    async with SessionLocal() as db:
        for back in range(1, hours + 1):
            start = current - timedelta(hours=back)
            rows = (
                await db.execute(
                    select(SensorReading.device_id, SensorReading.metric, sql.min(SensorReading.value), sql.max(SensorReading.value),
                           sql.avg(SensorReading.value), sql.count())
                    .where(SensorReading.ts >= start, SensorReading.ts < start + timedelta(hours=1), SensorReading.quality == "good")
                    .group_by(SensorReading.device_id, SensorReading.metric)
                )
            ).all()
            for device_id, metric, low, high, avg, number in rows:
                values = {"min": low, "max": high, "avg": float(avg), "count": number}
                await db.execute(insert(SensorHourly).values(device_id=device_id, metric=metric, ts=start, **values)
                                 .on_conflict_do_update(index_elements=["device_id", "metric", "ts"], set_=values))
                count += 1
        await db.commit()
    return count


async def prune(_: Dict[str, Any]) -> None:
    """Retention (section 6.3), with the role that alone may delete event_logs."""
    url, now = get_settings().RETENTION_DATABASE_URL, clock.now()
    retention = create_async_engine(url) if url else db_engine
    try:
        async with retention.begin() as conn:
            if retention.dialect.name == "postgresql":
                await conn.execute(text("SELECT shf_maintain_partitions()"))
            else:
                await conn.execute(delete(SensorReading).where(SensorReading.ts < now - timedelta(days=90)))
            await conn.execute(delete(SensorHourly).where(SensorHourly.ts < now - timedelta(days=730)))
            removed = await conn.execute(delete(EventLog).where(EventLog.ts < now - timedelta(days=365)))
        log.info("retention finished", extra={"event_logs_removed": removed.rowcount})
    finally:
        if retention is not db_engine:
            await retention.dispose()


async def heartbeat(ctx: Dict[str, Any]) -> None:
    while True:
        with contextlib.suppress(Exception):
            await ctx["redis"].set("worker:heartbeat", datetime.now(timezone.utc).isoformat(), ex=90)
        await asyncio.sleep(30)


async def outside_heartbeat(ctx: Dict[str, Any]) -> None:
    """The Pi cannot report its own power cut: an outside service notices when these calls stop (NFR-REL-09).
    Only sent while the database answers, so a Pi that runs but cannot store readings is also reported."""
    url = get_settings().HEARTBEAT_URL
    while True:
        try:
            async with SessionLocal() as db:
                await db.execute(text("SELECT 1"))
            await ctx["http"].get(url, timeout=10)
        except Exception as exc:  # no Internet now; the outside service raises the alarm if it lasts
            log.warning("outside heartbeat: %s", type(exc).__name__)
        await asyncio.sleep(60)


async def watch_schedules() -> None:
    """A task of its own, so that slow Telegram or data jobs never delay a schedule (FR-ALERT-09)."""
    while True:
        try:
            await find_due()
        except Exception as exc:  # Redis or the database is not ready: the cursor stays, so nothing is lost
            log.error("schedules: %s", type(exc).__name__)
        await asyncio.sleep(1)


async def startup(ctx: Dict[str, Any]) -> None:
    setup_logging("worker")
    get_settings().check()
    ctx["http"] = httpx.AsyncClient(timeout=httpx.Timeout(35, connect=10))
    ctx["tasks"] = [asyncio.create_task(heartbeat(ctx)), asyncio.create_task(watch_schedules())]
    if get_settings().HEARTBEAT_URL:
        ctx["tasks"].append(asyncio.create_task(outside_heartbeat(ctx)))
    if get_settings().TELEGRAM_BOT_TOKEN:
        ctx["tasks"].append(asyncio.create_task(poll_telegram(ctx)))
    else:
        log.warning("TELEGRAM_BOT_TOKEN is empty: alerts are shown only in the web app")
    await prune(ctx)  # creates the next reading partitions after a long stop


async def shutdown(ctx: Dict[str, Any]) -> None:
    for task in ctx.get("tasks", []):  # empty when the start itself failed
        task.cancel()
    if "http" in ctx:
        await ctx["http"].aclose()


class WorkerSettings:
    functions = [func(deliver_alert, max_tries=400), func(send_telegram, max_tries=400, timeout=40)]
    cron_jobs = [cron(summarise, minute=3, run_at_startup=True), cron(prune, hour=3, minute=30), cron(flush_quiet, second=10)]
    redis_settings = RedisSettings.from_dsn(get_settings().REDIS_URL)
    on_startup, on_shutdown = startup, shutdown
    timezone = timezone(timedelta(hours=7))
    keep_result = 60
