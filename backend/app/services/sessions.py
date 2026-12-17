"""Token families, revocation and login limits in Redis (section 4.3, Redis key overview)."""
import secrets
import time
import uuid
from datetime import timedelta
from typing import Dict

from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis import get_redis
from app.core.security import make_token, read_token
from app.models import User

WINDOW = 15 * 60
_denied: Dict[str, float] = {}  # copy of the deny list, used while Redis is down (FR-ALERT-14)


async def deny(key: str) -> None:
    ttl = get_settings().ACCESS_TOKEN_MINUTES * 60 + 5
    now = time.monotonic()
    for old in [k for k, end in _denied.items() if end < now]:
        del _denied[old]
    _denied[key] = now + ttl
    await get_redis().set(f"auth:deny:{key}", "1", ex=ttl)


async def is_denied(jti: str, family: str) -> bool:
    if jti in _denied or family in _denied:
        return True
    try:
        return bool(await get_redis().exists(f"auth:deny:{jti}", f"auth:deny:{family}"))
    except RedisError:
        return False


async def issue(user: User, family: str | None = None) -> tuple[str, str]:
    """Return (access, refresh) and store the refresh token as the only valid one of its family."""
    cfg = get_settings()
    family = family or uuid.uuid4().hex
    access, _ = make_token("access", user.id, user.token_version, family, timedelta(minutes=cfg.ACCESS_TOKEN_MINUTES))
    refresh, jti = make_token("refresh", user.id, user.token_version, family, timedelta(days=cfg.REFRESH_TOKEN_DAYS))
    await get_redis().set(f"auth:refresh:{family}", jti, ex=cfg.REFRESH_TOKEN_DAYS * 86400)
    return access, refresh


async def consume_refresh(token: str) -> Dict:
    """Accept a refresh token once. Presenting a used one revokes its whole family (FR-AUTH-03)."""
    claims = read_token(token, "refresh")
    stored = await get_redis().getdel(f"auth:refresh:{claims['fam']}")
    if stored is None:
        raise AppError("unauthenticated")
    if stored != claims["jti"]:
        await deny(claims["fam"])
        raise AppError("unauthenticated")
    return claims


async def end_session(jti: str, family: str) -> None:
    await get_redis().delete(f"auth:refresh:{family}")
    await deny(jti)
    await deny(family)


def _keys(username: str, ip: str) -> tuple[str, str]:
    return f"auth:fail:{username.lower()[:50]}:{ip}", f"auth:fail:{ip}"


async def count_attempt(username: str, ip: str) -> None:
    """Count before checking the password, so parallel guesses cannot pass the limit (FR-AUTH-05)."""
    redis = get_redis()
    for key, limit in zip(_keys(username, ip), (5, 20)):
        count = await redis.incr(key)
        ttl = await redis.ttl(key)
        if ttl < 0:
            await redis.expire(key, WINDOW)
            ttl = WINDOW
        if count > limit:
            raise AppError("too_many_attempts", {"retry_after": ttl}, {"Retry-After": str(ttl)})


async def login_succeeded(username: str, ip: str) -> None:
    pair, per_ip = _keys(username, ip)
    await get_redis().delete(pair)
    await get_redis().decr(per_ip)


async def make_ws_ticket(user_id: uuid.UUID, family: str) -> str:
    ticket = secrets.token_urlsafe(32)
    await get_redis().set(f"auth:wsticket:{ticket}", f"{user_id}:{family}", ex=30)
    return ticket


async def use_ws_ticket(ticket: str) -> tuple[uuid.UUID, str] | None:
    value = await get_redis().getdel(f"auth:wsticket:{ticket}") if ticket else None
    if not value:
        return None
    user_id, _, family = value.partition(":")
    return uuid.UUID(user_id), family
