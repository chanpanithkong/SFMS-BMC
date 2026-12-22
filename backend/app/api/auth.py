"""Sign-in, sessions and the user's own profile (FR-AUTH, FR-I18N-03, FR-ALERT-12, FR-ALERT-15)."""
import secrets
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Current, authenticated, client_ip, require
from app.core.errors import AppError
from app.core.rbac import ROLES
from app.core.redis import get_redis
from app.core import totp
from app.core.security import check_password_rules, hash_password, verify_password
from app.models import User
from app.services import sessions
from app.services.audit import log_event
from app.services.hub import hub

router = APIRouter()
COOKIE = "shf_refresh"


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)
    otp: Optional[str] = Field(None, max_length=10)


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(max_length=200)


class ProfileIn(BaseModel):
    preferred_lang: Optional[Literal["en", "km"]] = None
    display_name: Optional[str] = Field(None, max_length=120)


TIME = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class QuietIn(BaseModel):
    """Both times, or neither to turn quiet hours off. The end may be on the next day."""
    start: Optional[str] = Field(None, pattern=TIME)
    end: Optional[str] = Field(None, pattern=TIME)

    @model_validator(mode="after")
    def both_or_neither(self):
        if (self.start is None) != (self.end is None) or (self.start is not None and self.start == self.end):
            raise ValueError("give a start and a different end, or neither")
        return self


class OtpIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class OtpOffIn(OtpIn):
    password: str = Field(min_length=1, max_length=128)


def profile(user: User) -> dict:
    return {
        "id": str(user.id),
        "username": user.username,
        "display_name": user.display_name or user.username,
        "role": user.role,
        "preferred_lang": user.preferred_lang,
        "telegram_linked": bool(user.telegram_chat_id),
        "facebook_linked": bool(user.facebook_psid),
        "quiet_hours": {"start": user.quiet_start, "end": user.quiet_end} if user.quiet_start else None,
        "totp_enabled": bool(user.totp_secret),
        "must_change_password": user.must_change_password,
        "capabilities": sorted(ROLES[user.role]),
    }


def _cookie(response: Response, value: str, max_age: int) -> None:
    response.set_cookie(COOKIE, value, max_age=max_age, path="/api/auth", httponly=True, secure=True, samesite="strict")


async def _session(response: Response, user: User, family: str | None = None) -> dict:
    access, refresh = await sessions.issue(user, family)
    _cookie(response, refresh, get_settings().REFRESH_TOKEN_DAYS * 86400)
    return {"access_token": access, "expires_in": get_settings().ACCESS_TOKEN_MINUTES * 60, "user": profile(user)}


@router.post("/auth/login")
async def login(body: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip = client_ip(request)
    try:
        await sessions.count_attempt(body.username, ip)
    except AppError:
        log_event(db, "auth.login", actor_type="user", source_ip=ip, result="too_many_attempts", details={"username": body.username})
        await db.commit()
        raise
    user = await db.scalar(select(User).where(User.username == body.username.lower()))
    ok = verify_password(body.password, user.password_hash if user else None)
    if not ok or not user.is_active:
        log_event(db, "auth.login", actor_type="user", actor_id=user.id if user else None, source_ip=ip, result="invalid_credentials",
                  details={"username": body.username})
        await db.commit()
        raise AppError("invalid_credentials")
    if user.totp_secret:
        if not body.otp:
            raise AppError("otp_required")  # the password was right: the page now asks for the code
        if not await _otp_ok(user, body.otp):
            log_event(db, "auth.login", actor_type="user", actor_id=user.id, source_ip=ip, result="invalid_otp")
            await db.commit()
            raise AppError("invalid_otp")
    await sessions.login_succeeded(body.username, ip)
    log_event(db, "auth.login", actor_type="user", actor_id=user.id, source_ip=ip, result="ok")
    await db.commit()
    return await _session(response, user)


async def _otp_ok(user: User, code: str, secret: Optional[str] = None) -> bool:
    """A code counts once: a second use within its 90 s is refused."""
    step = totp.matching_step(secret or user.totp_secret, code)
    return step is not None and bool(await get_redis().set(f"totp:used:{user.id}:{step}", 1, nx=True, ex=120))


@router.post("/auth/refresh")
async def refresh(response: Response, shf_refresh: Optional[str] = Cookie(None), db: AsyncSession = Depends(get_db)):
    if not shf_refresh:
        raise AppError("unauthenticated")
    claims = await sessions.consume_refresh(shf_refresh)
    user = await db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active or user.token_version != claims["ver"]:
        raise AppError("unauthenticated")
    return await _session(response, user, claims["fam"])


@router.post("/auth/logout", status_code=204)
async def logout(response: Response, current: Current = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    await sessions.end_session(current.jti, current.family)
    hub.close(current.user.id, current.family)
    log_event(db, "auth.logout", current=current, result="ok")
    await db.commit()
    _cookie(response, "", 0)


@router.post("/auth/change-password")
async def change_password(body: PasswordIn, response: Response, current: Current = Depends(authenticated), db: AsyncSession = Depends(get_db)):
    """End every session of the user and start a new one for this browser."""
    user = current.user
    await sessions.count_attempt(user.username, current.ip)
    if not verify_password(body.current_password, user.password_hash):
        raise AppError("invalid_credentials")
    await sessions.login_succeeded(user.username, current.ip)
    check_password_rules(body.new_password, user.username)
    if body.new_password == body.current_password:
        raise AppError("weak_password")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.token_version += 1
    log_event(db, "auth.password_changed", current=current, result="ok")
    await db.commit()
    hub.close(user.id)
    return await _session(response, user)


@router.post("/auth/ws-ticket")
async def ws_ticket(current: Current = Depends(require("view"))):
    return {"ticket": await sessions.make_ws_ticket(current.user.id, current.family)}


@router.get("/me")
async def me(current: Current = Depends(require("profile"))):
    return profile(current.user)


@router.patch("/me")
async def update_me(body: ProfileIn, current: Current = Depends(require("profile")), db: AsyncSession = Depends(get_db)):
    changes = body.model_dump(exclude_none=True)
    for name, value in changes.items():
        setattr(current.user, name, value)
    if changes:
        log_event(db, "user.profile_changed", current=current, details=changes)
        await db.commit()
    return profile(current.user)


@router.post("/me/telegram-link")
async def telegram_link(current: Current = Depends(require("profile"))):
    cfg = get_settings()
    if not cfg.TELEGRAM_BOT_TOKEN:
        raise AppError("telegram_not_configured")
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(10))
    await get_redis().set(f"tg:link:{code}", str(current.user.id), ex=600)
    url = f"https://t.me/{cfg.TELEGRAM_BOT_NAME}?start={code}" if cfg.TELEGRAM_BOT_NAME else None
    return {"code": code, "url": url, "expires_in": 600}


@router.delete("/me/telegram-link", status_code=204)
async def telegram_unlink(current: Current = Depends(require("profile")), db: AsyncSession = Depends(get_db)):
    current.user.telegram_chat_id = None
    log_event(db, "user.telegram_unlinked", current=current)
    await db.commit()


@router.post("/me/facebook-link")
async def facebook_link(current: Current = Depends(require("profile"))):
    cfg = get_settings()
    if not cfg.FACEBOOK_PAGE_ACCESS_TOKEN:
        raise AppError("facebook_not_configured")
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(10))
    await get_redis().set(f"fb:link:{code}", str(current.user.id), ex=600)
    url = f"https://m.me/{cfg.FACEBOOK_PAGE_ID}?ref={code}" if cfg.FACEBOOK_PAGE_ID else None
    return {"code": code, "url": url, "expires_in": 600}


@router.delete("/me/facebook-link", status_code=204)
async def facebook_unlink(current: Current = Depends(require("profile")), db: AsyncSession = Depends(get_db)):
    current.user.facebook_psid = None
    log_event(db, "user.facebook_unlinked", current=current)
    await db.commit()


@router.patch("/me/quiet-hours")
async def quiet_hours(body: QuietIn, current: Current = Depends(require("profile")), db: AsyncSession = Depends(get_db)):
    current.user.quiet_start, current.user.quiet_end = body.start, body.end
    log_event(db, "user.quiet_hours_changed", current=current, details=body.model_dump())
    await db.commit()
    return profile(current.user)


# ---- two-factor sign-in for admins (FR-AUTH-10) ----
@router.post("/me/totp/setup")
async def totp_setup(current: Current = Depends(require("admin"))):
    """A new secret, kept for 10 minutes until a code from the app confirms it."""
    user = current.user
    secret = totp.new_secret()
    await get_redis().set(f"totp:pending:{user.id}", secret, ex=600)
    return {"secret": secret, "uri": totp.uri(secret, user.username), "expires_in": 600}


@router.post("/me/totp/enable")
async def totp_enable(body: OtpIn, current: Current = Depends(require("admin")), db: AsyncSession = Depends(get_db)):
    user = current.user
    secret = await get_redis().get(f"totp:pending:{user.id}")
    if not secret or not await _otp_ok(user, body.code, secret):
        raise AppError("invalid_otp")
    await get_redis().delete(f"totp:pending:{user.id}")
    user.totp_secret = secret
    log_event(db, "auth.totp_enabled", current=current, result="ok")
    await db.commit()
    return profile(user)


@router.post("/me/totp/disable")
async def totp_disable(body: OtpOffIn, current: Current = Depends(require("profile")), db: AsyncSession = Depends(get_db)):
    user = current.user
    if not user.totp_secret:
        return profile(user)
    await sessions.count_attempt(user.username, current.ip)
    if not verify_password(body.password, user.password_hash):
        raise AppError("invalid_credentials")
    if not await _otp_ok(user, body.code):
        raise AppError("invalid_otp")
    user.totp_secret = None
    log_event(db, "auth.totp_disabled", current=current, result="ok")
    await db.commit()
    return profile(user)
