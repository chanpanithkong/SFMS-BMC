import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from zxcvbn.frequency_lists import FREQUENCY_LISTS

from app.core.config import get_settings
from app.core.errors import AppError

# NFR-SEC-04: Argon2id, 19 MiB, 2 iterations, 1 lane (kept small for the Raspberry Pi)
_hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
_DUMMY = _hasher.hash(secrets.token_hex(16))
COMMON_PASSWORDS = frozenset(FREQUENCY_LISTS["passwords"])


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    """Always hashes, so an unknown username takes as long as a wrong password."""
    try:
        return _hasher.verify(hashed or _DUMMY, password) and hashed is not None
    except (Argon2Error, InvalidHashError):
        return False


def check_password_rules(password: str, username: str = "") -> None:
    """FR-AUTH-07. The list has 30,000 entries, bundled with the zxcvbn package."""
    low = password.lower()
    if not 12 <= len(password) <= 128 or low in COMMON_PASSWORDS or (username and low == username.lower()):
        raise AppError("weak_password")


def now() -> datetime:
    return datetime.now(timezone.utc)


def make_token(kind: str, user_id: uuid.UUID, version: int, family: str, life: timedelta) -> tuple[str, str]:
    jti = uuid.uuid4().hex
    issued = now()
    claims = {"sub": str(user_id), "typ": kind, "ver": version, "fam": family, "jti": jti, "iat": issued, "exp": issued + life}
    return jwt.encode(claims, get_settings().JWT_SECRET, algorithm="HS256"), jti


def read_token(token: str, kind: str) -> Dict[str, Any]:
    try:
        claims = jwt.decode(token, get_settings().JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "sub", "jti"]})
    except jwt.PyJWTError:
        raise AppError("unauthenticated")
    if claims.get("typ") != kind:
        raise AppError("unauthenticated")
    return claims
