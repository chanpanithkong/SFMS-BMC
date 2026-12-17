import uuid
from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.core.rbac import ROLES
from app.core.security import read_token
from app.models import User


@dataclass
class Current:
    user: User
    jti: str
    family: str
    exp: int
    ip: str

    def can(self, capability: str) -> bool:
        return capability in ROLES.get(self.user.role, frozenset())


def client_ip(request: Request) -> str:
    """Nginx is the only way in and always overwrites X-Real-IP."""
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")


async def authenticated(request: Request, db: AsyncSession = Depends(get_db)) -> Current:
    """A valid session, even when the password must still be changed."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError("unauthenticated")
    claims = read_token(token, "access")
    from app.services.sessions import is_denied

    if await is_denied(claims["jti"], claims["fam"]):
        raise AppError("unauthenticated")
    user = await db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active or user.token_version != claims["ver"]:
        raise AppError("unauthenticated")
    return Current(user, claims["jti"], claims["fam"], claims["exp"], client_ip(request))


def require(capability: str) -> Callable:
    async def checker(current: Current = Depends(authenticated)) -> Current:
        if current.user.must_change_password:
            raise AppError("password_change_required")
        if not current.can(capability):
            raise AppError("forbidden")
        return current

    checker.capability = capability  # type: ignore[attr-defined]
    return checker
