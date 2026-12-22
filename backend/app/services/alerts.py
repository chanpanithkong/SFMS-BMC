"""Alert engine (FR-ALERT). It runs inside the single backend process and keeps working without Redis."""
import asyncio
import logging
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import AlertRule, EventLog
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.hub import hub
from app.services.hydro import UNITS, ZONE_THRESHOLDS, unit_of
from app.services.rules import BY_CODE, ONE_TIME

log = logging.getLogger("shf.alerts")
Key = Tuple[uuid.UUID, Optional[uuid.UUID]]
METRIC_UNITS = {**UNITS, "cpu_temp": "°C", "disk": "%", "ram": "%"}


@dataclass
class Subject:
    """What an alert is about: a node in a zone, or the server itself when empty."""

    device_id: Optional[uuid.UUID] = None
    zone_id: Optional[uuid.UUID] = None
    names: Dict[str, Any] = field(default_factory=dict)
    camera_id: Optional[uuid.UUID] = None

    @property
    def key(self) -> Optional[uuid.UUID]:
        return self.camera_id or self.device_id or self.zone_id


@dataclass
class Active:
    alert_id: uuid.UUID
    rule_id: uuid.UUID
    subject: Subject
    raised_at: datetime
    details: Dict[str, Any]
    severity: str
    acked: bool = False
    sent: bool = False


def compare(operator: str, value: float, threshold: float) -> bool:
    return {">": value > threshold, ">=": value >= threshold, "<": value < threshold, "<=": value <= threshold}[operator]


def holds(operator: str, value: float, threshold: float, margin: float, active: bool) -> bool:
    """An active alert clears only after the value has passed the clear margin (FR-ALERT-06)."""
    if active and margin:
        threshold = threshold - margin if operator in (">", ">=") else threshold + margin
    return compare(operator, value, threshold)


class AlertEngine:
    on_raised: Optional[Callable[["Active", Dict[str, Any]], None]] = None  # set by the cameras; must return at once

    def __init__(self) -> None:
        self.rules: List[AlertRule] = []
        self.by_code: Dict[str, AlertRule] = {}
        self.pending: Dict[Key, datetime] = {}
        self.active: Dict[Key, Active] = {}
        self.outbox: Deque[Tuple[str, Dict[str, Any]]] = deque(maxlen=1000)
        self.enqueue = None  # set by the application: async (job name, payload)
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        """Load the rules and the alerts that were still open before a restart."""
        done = aliased(EventLog)
        async with SessionLocal() as db:
            rows = (
                await db.scalars(
                    select(EventLog).where(
                        EventLog.event_type == "alert.raised",
                        ~select(done.id).where(done.ref_id == EventLog.id, done.event_type == "alert.cleared").exists(),
                    )
                )
            ).all()
            marks = {
                (r.ref_id, r.event_type)
                for r in await db.scalars(
                    select(EventLog).where(
                        EventLog.ref_id.in_([r.id for r in rows]), EventLog.event_type.in_(["alert.acked", "alert.notified"])
                    )
                )
            }
        for row in rows:
            rule_id = uuid.UUID(row.details["rule_id"])
            camera = row.details.get("camera_id")
            subject = Subject(row.device_id, row.zone_id, row.details.get("names", {}), uuid.UUID(camera) if camera else None)
            self.active[(rule_id, subject.key)] = Active(
                row.id, rule_id, subject, row.ts, dict(row.details), row.severity or "warning",
                (row.id, "alert.acked") in marks, (row.id, "alert.notified") in marks,
            )
        await self.reload()

    async def reload(self) -> None:
        async with SessionLocal() as db:
            rules = list(await db.scalars(select(AlertRule)))
        async with self._lock:
            self.rules = [r for r in rules if r.is_enabled]
            self.by_code = {r.code: r for r in self.rules if r.code}
            enabled = {r.id for r in self.rules}
            for key in [k for k in self.active if k[0] not in enabled]:
                await self._clear(key, silent=True, reason="rule_disabled")
            for key in [k for k in self.pending if k[0] not in enabled]:
                del self.pending[key]

    # ---- evaluation ----
    async def condition(self, code: str, on: Optional[bool], subject: Subject, since: Optional[datetime] = None, **extra: Any) -> None:
        """Evaluate a condition rule. `on=None` means unknown and changes nothing."""
        rule = self.by_code.get(code)
        if rule is not None and on is not None:
            await self._check(rule, on, subject, since, extra)

    async def reading(self, metric: str, value: float, subject: Subject, settings: Any = None) -> None:
        for rule in list(self.rules):
            if rule.metric != metric or rule.operator is None:
                continue
            if (rule.device_id and rule.device_id != subject.device_id) or (rule.zone_id and rule.zone_id != subject.zone_id):
                continue
            threshold = rule.threshold
            if threshold is None:
                name = ZONE_THRESHOLDS.get(rule.code or "")
                if settings is None or name is None:
                    continue
                threshold = getattr(settings, name)
            active = (rule.id, subject.key) in self.active
            on = holds(rule.operator, value, threshold, rule.clear_margin, active)
            await self._check(rule, on, subject, None, {"value": value, "threshold": threshold, "unit": METRIC_UNITS.get(metric) or unit_of(metric)})

    async def _check(self, rule: AlertRule, on: bool, subject: Subject, since: Optional[datetime], extra: Dict[str, Any]) -> None:
        key = (rule.id, subject.key)
        async with self._lock:
            if not on:
                self.pending.pop(key, None)
                if key in self.active:
                    await self._clear(key)
                return
            if key in self.active:
                self.active[key].details.update(extra)
                return
            started = since or self.pending.setdefault(key, clock.now())
            if (clock.now() - started).total_seconds() >= rule.hold_sec:
                await self._raise(rule, key, subject, extra)
                self.pending.pop(key, None)

    async def drop_device(self, device_id: uuid.UUID) -> None:
        """Close the alerts of a node or camera that was removed or disabled."""
        async with self._lock:
            for key in [k for k in self.active if k[1] == device_id]:
                await self._clear(key, silent=True, reason="device_removed")
            for key in [k for k in self.pending if k[1] == device_id]:
                del self.pending[key]

    async def _raise(self, rule: AlertRule, key: Key, subject: Subject, extra: Dict[str, Any]) -> None:
        builtin = BY_CODE.get(rule.code or "")
        details = {
            "rule_id": str(rule.id),
            "code": rule.code,
            "metric": rule.metric,
            "operator": rule.operator,
            "title_en": rule.name_en or rule.name_km,
            "title_km": rule.name_km or rule.name_en,
            "hint_en": builtin.hint_en if builtin else "",
            "hint_km": builtin.hint_km if builtin else "",
            "names": subject.names,
            **({"camera_id": str(subject.camera_id)} if subject.camera_id else {}),
            **extra,
        }
        async with SessionLocal() as db:
            row = log_event(db, "alert.raised", severity=rule.severity, device_id=subject.device_id,
                            zone_id=subject.zone_id, details=dict(details))
            await db.commit()
        active = Active(row.id, rule.id, subject, row.ts, details, rule.severity)
        self.active[key] = active
        log.warning("alert raised", extra={"code": rule.code or str(rule.id), "subject": str(key[1])})
        hub.broadcast("alert.raised", self._event(active, row.ts))
        await self._notify(active, rule)
        if self.on_raised:
            self.on_raised(active, self._message(active, rule))

    async def _clear(self, key: Key, silent: bool = False, reason: Optional[str] = None) -> None:
        active = self.active[key]
        now = clock.now()
        duration = int((now - active.raised_at).total_seconds())
        async with SessionLocal() as db:
            log_event(db, "alert.cleared", severity=active.severity, device_id=active.subject.device_id, zone_id=active.subject.zone_id,
                      ref_id=active.alert_id, result=reason, details={"duration_sec": duration})
            await db.commit()
        del self.active[key]
        hub.broadcast("alert.cleared", self._event(active, now))
        if active.sent and not silent:
            rule = next((r for r in self.rules if r.id == active.rule_id), None)
            await self.send({**self._message(active, rule), "kind": "recovery", "duration_sec": duration, "ts": iso(now)})

    # ---- delivery ----
    async def tick(self) -> None:
        """Repeat unacknowledged alerts after their cooldown and flush messages kept while Redis was down."""
        while self.outbox and self.enqueue:
            job, payload = self.outbox[0]
            try:
                await self.enqueue(job, payload)
            except (RedisError, OSError):
                break
            self.outbox.popleft()
        async with self._lock:
            for active in list(self.active.values()):
                rule = next((r for r in self.rules if r.id == active.rule_id), None)
                if rule and not active.acked:
                    await self._notify(active, rule)

    async def _notify(self, active: Active, rule: AlertRule) -> None:
        subject = active.subject.key or "server"
        try:
            first = await get_redis().set(f"alert:cooldown:{rule.id}:{subject}", "1", ex=rule.cooldown_sec, nx=True)
        except RedisError:
            if active.sent:
                return
            first = True  # no deduplication while Redis is down, but only one message per alert
        if not first:
            return
        await self.send({**self._message(active, rule), "kind": "alert", "ts": iso(active.raised_at)})
        if not active.sent:
            active.sent = True
            async with SessionLocal() as db:
                log_event(db, "alert.notified", ref_id=active.alert_id, device_id=active.subject.device_id, zone_id=active.subject.zone_id)
                await db.commit()

    async def send(self, payload: Dict[str, Any], job: str = "deliver_alert") -> None:
        try:
            if self.enqueue is None:
                raise OSError("queue not ready")
            await self.enqueue(job, payload)
        except (RedisError, OSError):
            self.outbox.append((job, payload))

    def _message(self, active: Active, rule: Optional[AlertRule]) -> Dict[str, Any]:
        return {"alert_id": str(active.alert_id), "severity": active.severity, "details": dict(active.details),
                "recipients": rule.recipients if rule else {}}

    def _event(self, active: Active, ts: datetime) -> Dict[str, Any]:
        return {"alert_id": str(active.alert_id), "severity": active.severity, "ts": iso(ts),
                "device_id": str(active.subject.device_id) if active.subject.device_id else None,
                "zone_id": str(active.subject.zone_id) if active.subject.zone_id else None}

    async def acknowledge(self, alert_id: uuid.UUID) -> None:
        async with self._lock:
            for key, active in list(self.active.items()):
                if active.alert_id == alert_id:
                    active.acked = True
                    hub.broadcast("alert.acked", self._event(active, clock.now()))
                    if active.details.get("code") in ONE_TIME:
                        await self._clear(key, silent=True, reason="acknowledged")


engine = AlertEngine()
