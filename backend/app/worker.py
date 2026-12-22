"""ARQ worker: Telegram, schedules, hourly summaries, retention and the worker heartbeat.

It is the only service with Internet access (NFR-SEC-07).
"""
import asyncio
import contextlib
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx
from arq import Retry, cron, func
from arq.connections import RedisSettings
from sqlalchemy import delete, func as sql, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.webhooks import link_telegram
from app.core.config import get_settings
from app.core.database import SessionLocal, engine as db_engine
from app.core.logs import setup_logging
from app.models import EventLog, SensorHourly, SensorReading, User
from app.services import facebook
from app.services.clock import clock
from app.services.schedules import find_due
from app.services.telegram import caption, quiet_now, render, render_both, summaries

log = logging.getLogger("shf.worker")
GIVE_UP_AFTER = 24 * 3600


# ---- Telegram & Facebook Messenger ----
async def call(http: httpx.AsyncClient, method: str, **body: Any) -> httpx.Response:
    return await http.post(f"https://api.telegram.org/bot{get_settings().TELEGRAM_BOT_TOKEN}/{method}", json=body)


async def send_photo_file(http: httpx.AsyncClient, chat: str, text: str, data: bytes) -> httpx.Response:
    return await http.post(f"https://api.telegram.org/bot{get_settings().TELEGRAM_BOT_TOKEN}/sendPhoto",
                           data={"chat_id": chat, "caption": text, "parse_mode": "HTML"}, files={"photo": ("photo.jpg", data, "image/jpeg")})


async def call_facebook(http: httpx.AsyncClient, body: Dict[str, Any]) -> httpx.Response:
    cfg = get_settings()
    return await http.post(
        f"https://graph.facebook.com/{cfg.FACEBOOK_GRAPH_VERSION}/me/messages",
        headers={"Authorization": f"Bearer {cfg.FACEBOOK_PAGE_ACCESS_TOKEN}"},
        json=body,
    )


async def send_facebook_photo_file(http: httpx.AsyncClient, psid: str, data: bytes) -> httpx.Response:
    cfg = get_settings()
    return await http.post(
        f"https://graph.facebook.com/{cfg.FACEBOOK_GRAPH_VERSION}/me/messages",
        headers={"Authorization": f"Bearer {cfg.FACEBOOK_PAGE_ACCESS_TOKEN}"},
        data={
            "recipient": json.dumps({"id": psid}),
            "messaging_type": "UPDATE",
            "message": json.dumps({"attachment": {"type": "image", "payload": {"is_reusable": False}}}),
        },
        files={"filedata": ("photo.jpg", data, "image/jpeg")},
    )


async def recipients(to: Dict[str, Any]) -> List[User]:
    async with SessionLocal() as db:
        users = (await db.scalars(select(User).where(User.is_active.is_(True), User.telegram_chat_id.is_not(None)))).all()
    return [u for u in users if u.role in to.get("roles", []) or str(u.id) in to.get("user_ids", [])]


async def facebook_recipients(to: Dict[str, Any]) -> List[User]:
    async with SessionLocal() as db:
        users = (await db.scalars(select(User).where(User.is_active.is_(True), User.facebook_psid.is_not(None)))).all()
    return [u for u in users if u.role in to.get("roles", []) or str(u.id) in to.get("user_ids", [])]


async def deliver_alert(ctx: Dict[str, Any], payload: Dict[str, Any]) -> int:
    """Find the recipients and queue one message for each, so each one is retried on its own."""
    cfg, to = get_settings(), payload.get("recipients") or {}
    hold = payload.get("severity") != "critical" and payload.get("kind") != "test"
    mark = payload.get("alert_id") if payload.get("kind") == "alert" else None
    count = 0

    if cfg.TELEGRAM_BOT_TOKEN:
        messages = []
        for user in await recipients(to):
            text = render(payload, user.preferred_lang)
            if hold and quiet_now(user.quiet_start, user.quiet_end, clock.now()):
                await ctx["redis"].rpush(f"tg:quiet:{user.id}", text)  # sent together when quiet hours end (FR-ALERT-15)
                await ctx["redis"].expire(f"tg:quiet:{user.id}", 2 * 86400)
                if payload.get("alert_id"):  # a photo of this alert that comes after the quiet hours must not wait for a text
                    await ctx["redis"].set(f"tg:done:{payload['alert_id']}:{user.telegram_chat_id}", "held", ex=GIVE_UP_AFTER)
            else:
                messages.append((user.telegram_chat_id, text))
        if to.get("groups"):
            messages += [(chat, render_both(payload)) for chat in cfg.TELEGRAM_GROUP_CHAT_IDS]
        for chat, message in messages:
            await queue(ctx, "send_telegram", chat, message, clock.now().timestamp(), mark)
        count += len(messages)

    if cfg.FACEBOOK_PAGE_ACCESS_TOKEN:
        fb_messages = []
        for user in await facebook_recipients(to):
            text = facebook.render(payload, user.preferred_lang)
            if hold and quiet_now(user.quiet_start, user.quiet_end, clock.now()):
                await ctx["redis"].rpush(f"fb:quiet:{user.id}", text)
                await ctx["redis"].expire(f"fb:quiet:{user.id}", 2 * 86400)
                if payload.get("alert_id"):
                    await ctx["redis"].set(f"fb:done:{payload['alert_id']}:{user.facebook_psid}", "held", ex=GIVE_UP_AFTER)
            else:
                fb_messages.append((user.facebook_psid, text))
        if to.get("groups"):
            fb_messages += [(psid, facebook.render_both(payload)) for psid in cfg.FACEBOOK_RECIPIENT_IDS]
        for psid, message in fb_messages:
            await queue(ctx, "send_facebook", psid, message, clock.now().timestamp(), mark)
        count += len(fb_messages)

    return count


async def queue(ctx: Dict[str, Any], job: str, *args: Any) -> None:
    await ctx["redis"].enqueue_job(job, *args, _expires=GIVE_UP_AFTER + 3600)


async def deliver_photo(ctx: Dict[str, Any], payload: Dict[str, Any]) -> int:
    """The photo of an alert, to the same people as its text and after it (FR-CAM-10)."""
    cfg, to = get_settings(), payload.get("recipients") or {}
    count, now = 0, clock.now()

    if cfg.TELEGRAM_BOT_TOKEN:
        for user in await recipients(to):
            text = caption(payload, user.preferred_lang)
            if payload["severity"] != "critical" and quiet_now(user.quiet_start, user.quiet_end, now):
                key = f"tg:quietphoto:{user.id}"  # sent after the summary of the quiet hours
                await ctx["redis"].rpush(key, json.dumps([payload["file"], text]))
                await ctx["redis"].expire(key, 2 * 86400)
                continue
            await queue(ctx, "send_photo", user.telegram_chat_id, payload["file"], text, now.timestamp(), payload["alert_id"])
            count += 1
        for chat in cfg.TELEGRAM_GROUP_CHAT_IDS if to.get("groups") else []:
            await queue(ctx, "send_photo", chat, payload["file"], caption(payload, "en") + "\n" + caption(payload, "km"), now.timestamp(), payload["alert_id"])
            count += 1

    if cfg.FACEBOOK_PAGE_ACCESS_TOKEN:
        for user in await facebook_recipients(to):
            text = facebook.caption(payload, user.preferred_lang)
            if payload["severity"] != "critical" and quiet_now(user.quiet_start, user.quiet_end, now):
                key = f"fb:quietphoto:{user.id}"
                await ctx["redis"].rpush(key, json.dumps([payload["file"], text]))
                await ctx["redis"].expire(key, 2 * 86400)
                continue
            await queue(ctx, "send_facebook_photo", user.facebook_psid, payload["file"], text, now.timestamp(), payload["alert_id"])
            count += 1
        for psid in cfg.FACEBOOK_RECIPIENT_IDS if to.get("groups") else []:
            both = facebook.caption(payload, "en") + "\n" + facebook.caption(payload, "km")
            await queue(ctx, "send_facebook_photo", psid, payload["file"], both, now.timestamp(), payload["alert_id"])
            count += 1

    return count


async def send_telegram(ctx: Dict[str, Any], chat: str, message: str, created: float, mark: Optional[str] = None) -> str:
    result = await _send(ctx, created, lambda: call(ctx["http"], "sendMessage", chat_id=chat, text=message, parse_mode="HTML"))
    if mark:  # photos of this alert wait for the text
        await ctx["redis"].set(f"tg:done:{mark}:{chat}", result, ex=GIVE_UP_AFTER + 3600)
    return result


async def send_photo(ctx: Dict[str, Any], chat: str, file: str, text: str, created: float, after: Optional[str] = None) -> str:
    if after and clock.now().timestamp() - created <= GIVE_UP_AFTER and not await ctx["redis"].exists(f"tg:done:{after}:{chat}"):
        raise Retry(defer=min(ctx["job_try"], 60))
    try:
        data = await asyncio.to_thread((Path(get_settings().PHOTO_DIR) / file).read_bytes)
    except OSError:
        return "missing"
    return await _send(ctx, created, lambda: send_photo_file(ctx["http"], chat, text, data))


async def send_facebook(ctx: Dict[str, Any], psid: str, message: str, created: float, mark: Optional[str] = None) -> str:
    body = {"recipient": {"id": psid}, "messaging_type": "UPDATE", "message": {"text": message}}
    result = await _send(ctx, created, lambda: call_facebook(ctx["http"], body), channel="facebook")
    if mark:
        await ctx["redis"].set(f"fb:done:{mark}:{psid}", result, ex=GIVE_UP_AFTER + 3600)
    return result


async def send_facebook_photo(ctx: Dict[str, Any], psid: str, file: str, text: str, created: float, after: Optional[str] = None) -> str:
    if after and clock.now().timestamp() - created <= GIVE_UP_AFTER and not await ctx["redis"].exists(f"fb:done:{after}:{psid}"):
        raise Retry(defer=min(ctx["job_try"], 60))
    try:
        data = await asyncio.to_thread((Path(get_settings().PHOTO_DIR) / file).read_bytes)
    except OSError:
        return "missing"
    result = await _send(ctx, created, lambda: send_facebook_photo_file(ctx["http"], psid, data), channel="facebook")
    if result == "sent" and text:
        await _send(ctx, created, lambda: call_facebook(ctx["http"], {"recipient": {"id": psid}, "messaging_type": "UPDATE", "message": {"text": text}}), channel="facebook")
    return result


async def _send(ctx: Dict[str, Any], created: float, request: Callable[[], Awaitable[httpx.Response]], channel: str = "telegram") -> str:
    """Retry with increasing delay, at most 4 minutes, for up to 24 h (FR-ALERT-09)."""
    if clock.now().timestamp() - created > GIVE_UP_AFTER:
        log.error("%s message given up after 24 h", channel)
        return "expired"
    delay = min(5 * 2 ** (ctx["job_try"] - 1), 240)
    try:
        answer = await request()
    except httpx.HTTPError as exc:
        log.warning("%s not reachable: %s", channel, type(exc).__name__)
        raise Retry(defer=delay)
    if answer.status_code == 429:
        retry_after = delay
        with contextlib.suppress(Exception):
            retry_after = int(answer.json().get("parameters", {}).get("retry_after", delay))
        raise Retry(defer=min(retry_after + 1, 240))
    if answer.status_code >= 500:
        raise Retry(defer=delay)
    if answer.status_code != 200:
        log.error("%s refused a message", channel, extra={"status": answer.status_code})
        return "refused"
    return "sent"


async def _flush_channel(ctx: Dict[str, Any], prefix: str, attr: str, send_job: str, photo_job: str, make_summaries: Callable[[List[str], str], List[str]]) -> int:
    keys = [k.decode() if isinstance(k, bytes) else k async for k in ctx["redis"].scan_iter(match=f"{prefix}:quiet:*")]
    if not keys:
        return 0
    async with SessionLocal() as db:
        users = {str(u.id): u for u in await db.scalars(select(User).where(User.id.in_([uuid.UUID(k.rsplit(":", 1)[1]) for k in keys])))}
    sent = 0
    for key in keys:
        user = users.get(key.rsplit(":", 1)[1])
        target = getattr(user, attr, None) if user is not None else None
        if user is not None and user.is_active and target and quiet_now(user.quiet_start, user.quiet_end, clock.now()):
            continue
        async with ctx["redis"].pipeline(transaction=True) as pipe:
            held, _ = await pipe.lrange(key, 0, -1).delete(key).execute()
        if user is None or not user.is_active or not target or not held:
            continue
        mark = uuid.uuid4().hex
        for text in make_summaries([h.decode() if isinstance(h, bytes) else h for h in held], user.preferred_lang):
            await queue(ctx, send_job, target, text, clock.now().timestamp(), mark)
            sent += 1
        async with ctx["redis"].pipeline(transaction=True) as pipe:
            photos, _ = await pipe.lrange(f"{prefix}:quietphoto:{user.id}", -10, -1).delete(f"{prefix}:quietphoto:{user.id}").execute()
        for photo in photos:  # the last ones; all of them are in the app
            file, text = json.loads(photo)
            await queue(ctx, photo_job, target, file, text, clock.now().timestamp(), mark)
    return sent


async def flush_quiet(ctx: Dict[str, Any]) -> int:
    """Each minute: one summary for every user whose quiet hours have ended."""
    tg = await _flush_channel(ctx, "tg", "telegram_chat_id", "send_telegram", "send_photo", summaries)
    fb = await _flush_channel(ctx, "fb", "facebook_psid", "send_facebook", "send_facebook_photo", facebook.summaries)
    return tg + fb


async def handle_update(ctx: Dict[str, Any], update: Dict[str, Any]) -> None:
    """Only a code-shaped message is answered. Everything else from any chat is ignored (FR-ALERT-12)."""
    result = await link_telegram(ctx["redis"], update)
    if result:
        chat_id, text = result
        with contextlib.suppress(httpx.HTTPError):
            await call(ctx["http"], "sendMessage", chat_id=chat_id, text=text)


async def register_telegram_webhook(ctx: Dict[str, Any]) -> None:
    """Register the Telegram webhook URL and secret token with Telegram Bot API, retrying if offline."""
    cfg = get_settings()
    body: Dict[str, Any] = {"url": cfg.TELEGRAM_WEBHOOK_URL, "allowed_updates": ["message"]}
    if cfg.TELEGRAM_WEBHOOK_SECRET:
        body["secret_token"] = cfg.TELEGRAM_WEBHOOK_SECRET
    while True:
        try:
            answer = await call(ctx["http"], "setWebhook", **body)
            if answer.status_code == 200:
                log.info("telegram webhook registered")
                return
            log.warning("telegram setWebhook refused: %s", answer.status_code)
        except Exception as exc:
            log.warning("telegram setWebhook failed: %s", type(exc).__name__)
        await asyncio.sleep(30)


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
    cfg = get_settings()
    if cfg.HEARTBEAT_URL:
        ctx["tasks"].append(asyncio.create_task(outside_heartbeat(ctx)))
    if cfg.TELEGRAM_BOT_TOKEN:
        if cfg.TELEGRAM_WEBHOOK_URL:
            ctx["tasks"].append(asyncio.create_task(register_telegram_webhook(ctx)))
        else:
            ctx["tasks"].append(asyncio.create_task(poll_telegram(ctx)))
    elif not cfg.FACEBOOK_PAGE_ACCESS_TOKEN:
        log.warning("TELEGRAM_BOT_TOKEN and FACEBOOK_PAGE_ACCESS_TOKEN are empty: alerts are shown only in the web app")
    await prune(ctx)  # creates the next reading partitions after a long stop


async def shutdown(ctx: Dict[str, Any]) -> None:
    for task in ctx.get("tasks", []):  # empty when the start itself failed
        task.cancel()
    if "http" in ctx:
        await ctx["http"].aclose()


class WorkerSettings:
    functions = [func(deliver_alert, max_tries=400), func(deliver_photo, max_tries=400),
                 func(send_telegram, max_tries=400, timeout=40), func(send_photo, max_tries=2000, timeout=60),
                 func(send_facebook, max_tries=400, timeout=40), func(send_facebook_photo, max_tries=2000, timeout=60)]
    cron_jobs = [cron(summarise, minute=3, run_at_startup=True), cron(prune, hour=3, minute=30), cron(flush_quiet, second=10)]
    redis_settings = RedisSettings.from_dsn(get_settings().REDIS_URL)
    on_startup, on_shutdown = startup, shutdown
    timezone = timezone(timedelta(hours=7))
    keep_result = 60
