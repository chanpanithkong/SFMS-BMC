"""First start: the bootstrap admin (FR-AUTH-08) and the built-in alert rules (FR-ALERT-13)."""
import logging
import uuid

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import check_password_rules, hash_password
from app.models import AlertRule, User
from app.services.audit import log_event
from app.services.rules import BUILTINS

log = logging.getLogger("shf.seed")


async def seed() -> None:
    cfg = get_settings()
    async with SessionLocal() as db:
        if await db.scalar(select(User.id).limit(1)) is None:
            check_password_rules(cfg.ADMIN_PASSWORD, cfg.ADMIN_USERNAME)
            user = User(id=uuid.uuid4(), username=cfg.ADMIN_USERNAME.lower(), display_name="Administrator", role="admin",
                        password_hash=hash_password(cfg.ADMIN_PASSWORD), must_change_password=True)
            db.add(user)
            log_event(db, "user.created", details={"user_id": str(user.id), "username": user.username, "role": "admin", "source": "deployment"})
            log.info("first admin created")
        known = set(await db.scalars(select(AlertRule.code).where(AlertRule.is_builtin.is_(True))))
        for rule in BUILTINS:
            if rule.code not in known:
                db.add(AlertRule(id=uuid.uuid4(), code=rule.code, name_en=rule.name_en, name_km=rule.name_km, metric=rule.metric, operator=rule.operator,
                                 threshold=rule.threshold, clear_margin=rule.clear_margin, hold_sec=rule.hold_sec, severity=rule.severity,
                                 cooldown_sec=600 if rule.severity == "critical" else 1800,
                                 recipients={"roles": ["admin", "user"], "user_ids": [], "groups": True}, is_builtin=True, is_enabled=True))
        await db.commit()
