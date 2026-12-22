"""Incoming webhooks for Telegram and Facebook Messenger.

Outbound replies are queued to the ARQ worker so the backend stays without Internet access (NFR-SEC-07).
"""
import contextlib
import hmac
import json
import logging
import re
import uuid
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.redis import get_redis
from app.models import User
from app.services import facebook
from app.services.audit import log_event
from app.services.clock import clock
from app.services.telegram import LINK_REPLIES as TG_LINK_REPLIES

log = logging.getLogger("shf.webhooks")
router = APIRouter(prefix="/webhooks")
TG_CODE = re.compile(r"^(?:/start\s+)?([A-HJ-NP-Z2-9]{10})$")

# Wired in main.py lifespan to the ARQ Queue; tests may replace it.
enqueue: Optional[Callable[..., Awaitable[None]]] = None


async def link_telegram(redis: Any, update: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Consume a Telegram link code from a private message. Returns (chat_id, reply_text) or None."""
    message = update.get("message") or {}
    match = TG_CODE.match((message.get("text") or "").strip())
    chat = message.get("chat") or {}
    if not match or chat.get("type") != "private" or chat.get("id") is None:
        return None
    user_id = await redis.getdel(f"tg:link:{match.group(1)}")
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
    return str(chat["id"]), TG_LINK_REPLIES[reply]


async def link_facebook(redis: Any, event: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Consume a Facebook Messenger link code from a message or m.me referral. Returns (psid, reply_text) or None."""
    code = facebook.extract_code(event)
    psid = str((event.get("sender") or {}).get("id") or "")
    if not code or not psid:
        return None
    user_id = await redis.getdel(f"fb:link:{code}")
    reply = "invalid"
    if user_id:
        async with SessionLocal() as db:
            user = await db.get(User, uuid.UUID(user_id.decode() if isinstance(user_id, bytes) else user_id))
            if user and user.is_active:
                user.facebook_psid = psid
                log_event(db, "user.facebook_linked", actor_type="user", actor_id=user.id)
                with contextlib.suppress(IntegrityError):  # the PSID belongs to another account
                    await db.commit()
                    reply = "linked"
    return psid, facebook.LINK_REPLIES[reply]


@router.post("/telegram")
async def telegram_webhook(request: Request):
    """Receive Telegram Bot API updates when TELEGRAM_WEBHOOK_SECRET is configured."""
    cfg = get_settings()
    if not cfg.TELEGRAM_BOT_TOKEN or not cfg.TELEGRAM_WEBHOOK_SECRET:
        raise AppError("not_found")
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, cfg.TELEGRAM_WEBHOOK_SECRET):
        raise AppError("forbidden")
    try:
        update = await request.json()
    except Exception:
        raise AppError("validation_error")
    if not isinstance(update, dict):
        raise AppError("validation_error")
    result = await link_telegram(get_redis(), update)
    if result and enqueue is not None:
        chat_id, text = result
        await enqueue("send_telegram", chat_id, text, clock.now().timestamp(), None)
    return {"ok": True}


@router.get("/facebook")
async def facebook_verify(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
):
    """Meta webhook subscription verification handshake."""
    cfg = get_settings()
    if not cfg.FACEBOOK_VERIFY_TOKEN:
        raise AppError("not_found")
    if mode == "subscribe" and hmac.compare_digest(token, cfg.FACEBOOK_VERIFY_TOKEN):
        return PlainTextResponse(challenge)
    raise AppError("forbidden")


@router.post("/facebook")
async def facebook_webhook(request: Request):
    """Receive Facebook Messenger webhook events after verifying X-Hub-Signature-256."""
    cfg = get_settings()
    if not cfg.FACEBOOK_APP_SECRET:
        raise AppError("not_found")
    raw = await request.body()
    if not facebook.verify_signature(raw, request.headers.get("X-Hub-Signature-256"), cfg.FACEBOOK_APP_SECRET):
        raise AppError("forbidden")
    try:
        body = json.loads(raw)
    except Exception:
        raise AppError("validation_error")
    if isinstance(body, dict) and body.get("object") == "page":
        redis = get_redis()
        for entry in body.get("entry") or []:
            for event in entry.get("messaging") or []:
                result = await link_facebook(redis, event)
                if result and enqueue is not None:
                    psid, text = result
                    await enqueue("send_facebook", psid, text, clock.now().timestamp(), None)
    return {"ok": True}
