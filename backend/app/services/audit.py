import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Current
from app.models import EventLog
from app.services.clock import clock


def log_event(
    db: AsyncSession,
    event_type: str,
    *,
    current: Optional[Current] = None,
    actor_type: str = "system",
    actor_id: Optional[uuid.UUID] = None,
    source_ip: Optional[str] = None,
    **fields: Any,
) -> EventLog:
    """Add one append-only event_logs row in the caller's transaction. Never pass passwords or tokens."""
    if current is not None:
        actor_type, actor_id, source_ip = "user", current.user.id, current.ip
    fields.setdefault("ts", clock.now())
    row = EventLog(id=uuid.uuid4(), event_type=event_type, actor_type=actor_type, actor_id=actor_id, source_ip=source_ip, **fields)
    db.add(row)
    return row
