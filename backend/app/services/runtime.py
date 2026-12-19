"""Live state of every node: MQTT ingestion, online status, reading storage and the watchdog."""
import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import select, update

from app.core.database import SessionLocal, engine as db_engine
from app.core.redis import get_redis
from app.models import Device, EventLog, SensorReading, Zone
from app.services.alerts import Subject, engine
from app.services.clock import clock, iso
from app.services.farm import SECTIONS, load_poultry, output_key
from app.services.hub import hub
from app.services.hydro import load_settings, unit_of
from app.services.irrigation import load_irrigation

log = logging.getLogger("shf.runtime")
MAX_PAYLOAD = 4096
SILENCE_SEC = 120


# ---- MQTT messages (IF-MQTT-01) ----
class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")
    v: Literal[1]
    ts: datetime


class StatusMsg(BaseModel):
    v: Literal[1]
    status: Literal["online", "offline"]


class Reading(BaseModel):
    metric: str = Field(pattern=r"^[a-z][a-z0-9_]{0,29}$")
    value: Optional[float] = Field(None, allow_inf_nan=False)
    quality: Literal["good", "fault"] = "good"


class TelemetryMsg(Message):
    readings: List[Reading] = Field(max_length=40)


class HeartbeatMsg(Message):
    rssi: Optional[int] = None
    uptime_sec: int = 0
    free_heap: Optional[int] = None
    firmware: str = Field("", max_length=40)
    restart_reason: str = Field("", max_length=40)


class Circulation(BaseModel):
    on: bool
    state: Literal["running", "off_interval", "manual_run", "paused", "tank_low", "maintenance", "starting"]
    remaining_sec: Optional[int] = None


class Supply(BaseModel):
    mains: bool
    battery: Literal["ok", "low", "disconnected"]
    battery_v: Optional[float] = None


class LoopState(BaseModel):
    auto: bool
    state: Literal["off", "ready", "lockout", "blocked", "no_effect"]
    reason: Optional[str] = Field(None, max_length=40)


class Dosing(BaseModel):
    ph: LoopState
    ec: LoopState
    active: Optional[str] = Field(None, max_length=20)
    lockout_sec: int = 0
    used_ms: Dict[str, int] = {}
    limited: List[str] = Field([], max_length=4)


class Topup(BaseModel):
    state: Literal["off", "ready", "waiting", "filling", "fault"]
    fill_sec: Optional[int] = None
    wait_sec: Optional[int] = None


class Output(BaseModel):
    on: bool
    source: str = Field("", max_length=20)
    remaining_sec: Optional[int] = None
    cutoff: bool = False


class StateMsg(Message):
    config_version: int = 0
    maintenance_sec: int = 0
    circulation: Optional[Circulation] = None
    flow: Optional[bool] = None
    flow_fault: bool = False
    tank: Optional[Literal["ok", "low"]] = None
    supply: Optional[Supply] = None
    dosing: Optional[Dosing] = None
    topup: Optional[Topup] = None
    time_valid: Optional[bool] = None
    outputs: Dict[Annotated[str, Field(max_length=20)], Output] = Field({}, max_length=20)
    failsafes: List[Annotated[str, Field(max_length=20)]] = Field([], max_length=8)
    setpoint: Optional[float] = Field(None, allow_inf_nan=False)
    update: Optional[Literal["downloading", "checking"]] = None
    probes: List[Annotated[str, Field(pattern=r"^[0-9a-f]{16}$")]] = Field([], max_length=8)
    irrigation: Optional[Dict[str, Any]] = None


class EventMsg(Message):
    event_id: str = Field(min_length=1, max_length=40)
    type: Literal["dose", "dosing_blocked", "circulation", "calibration", "maintenance", "fault", "boot",
                  "output", "cutoff", "failsafe", "setpoint", "update", "topup", "irrigation"]
    data: Dict[str, Any] = {}


class AckMsg(Message):
    cmd_id: str = Field(max_length=40)
    result: Literal["ok", "rejected"]
    reason: Optional[str] = Field(None, max_length=40)
    data: Dict[str, Any] = {}


MODELS = {"status": StatusMsg, "telemetry": TelemetryMsg, "heartbeat": HeartbeatMsg, "state": StateMsg, "event": EventMsg, "ack": AckMsg}


def aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@dataclass
class Node:
    id: uuid.UUID
    uid: str
    type: str
    zone_id: uuid.UUID
    names: Dict[str, Any]
    settings: Any  # HydroSettings, PoultrySettings or None
    config_version: int
    parts: Dict[str, Subject] = field(default_factory=dict)  # sensors and outputs by their MQTT name
    online: bool = False
    offline_since: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    last_run: Optional[datetime] = None
    grouped: bool = False  # part of one combined offline alert (FR-ALERT-10)
    held: bool = False  # waiting to become part of one
    readings: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    state: Dict[str, Any] = field(default_factory=dict)
    heartbeat: Dict[str, Any] = field(default_factory=dict)

    @property
    def subject(self) -> Subject:
        return Subject(self.id, self.zone_id, self.names)


class Runtime:
    def __init__(self) -> None:
        self.nodes: Dict[str, Node] = {}
        self.buffer: Dict[Tuple[uuid.UUID, str, datetime], List[float]] = {}
        self.acks: Dict[str, asyncio.Future] = {}
        self.rejected: Dict[str, int] = {}
        self.broker_connected = False
        self.broker_down_since: Optional[datetime] = clock.now()
        self.broker_up_since: Optional[datetime] = None

    # ---- registry ----
    async def reload(self) -> None:
        """Read nodes from the database and keep the live values of those already known."""
        async with SessionLocal() as db:
            rows = (
                await db.execute(
                    select(Device, Zone)
                    .join(Zone, Zone.id == Device.zone_id)
                    .where(Device.parent_id.is_(None), Device.removed_at.is_(None), Device.is_enabled.is_(True))
                )
            ).all()
            parts = (await db.scalars(select(Device).where(Device.parent_id.is_not(None), Device.removed_at.is_(None)))).all()
        found = {}
        for device, zone in rows:
            in_zone = {"zone_en": zone.name_en or zone.name_km, "zone_km": zone.name_km or zone.name_en}
            fields = dict(
                id=device.id, uid=device.device_uid, type=device.type, zone_id=zone.id,
                names={"device_en": device.name_en or device.name_km, "device_km": device.name_km or device.name_en, **in_zone},
                settings={"hydroponic_node": load_settings, "poultry_node": load_poultry, "irrigation_node": load_irrigation}.get(device.type, lambda _: None)(zone.settings),
                parts={output_key(p): Subject(p.id, zone.id, {"device_en": p.name_en or p.name_km, "device_km": p.name_km or p.name_en, **in_zone})
                       for p in parts if p.parent_id == device.id},
                config_version=device.config_version,
            )
            node = self.nodes.get(device.device_uid)
            if node is not None and node.id == device.id:
                for name, value in fields.items():
                    setattr(node, name, value)
            else:
                node = Node(**fields, last_seen=device.last_seen_at, offline_since=device.last_seen_at)
                await self._restore(node)
            found[node.uid] = node
        self.nodes = found

    async def _restore(self, node: Node) -> None:
        try:
            state, last, run = await get_redis().mget(f"dev:state:{node.uid}", f"dev:last:{node.uid}", f"dev:run:{node.uid}")
        except RedisError:
            return
        node.state, node.readings = json.loads(state or "{}"), json.loads(last or "{}")
        node.last_run = datetime.fromisoformat(run) if run else None

    def by_zone(self, zone_id: uuid.UUID, kind: str = "hydroponic_node") -> Optional[Node]:
        return next((n for n in self.nodes.values() if n.zone_id == zone_id and n.type == kind), None)

    def by_id(self, device_id: uuid.UUID) -> Optional[Node]:
        return next((n for n in self.nodes.values() if n.id == device_id), None)

    # ---- ingestion ----
    def reject(self, reason: str) -> None:
        self.rejected[reason] = self.rejected.get(reason, 0) + 1

    async def handle(self, topic: str, payload: bytes, retained: bool = False) -> None:
        parts = topic.split("/")
        if len(parts) != 4 or parts[:2] != ["shf", "v1"] or parts[3] not in MODELS:
            return self.reject("unknown_topic")
        if not payload:
            return None  # a retained message was cleared
        node = self.nodes.get(parts[2])
        if node is None:
            return self.reject("unknown_node")
        if len(payload) > MAX_PAYLOAD:
            return self.reject("too_large")
        kind = parts[3]
        try:
            message = MODELS[kind].model_validate_json(payload)
        except (ValidationError, ValueError):
            return self.reject("malformed")
        if kind == "status" and message.status == "offline":
            return await self._set_online(node, False)
        if retained and kind != "status":
            # A value stored by the broker: useful for display, but no proof that the node is alive
            if kind == "state" and not node.state:
                node.state = self._state(message)
            return None
        node.last_seen = clock.now()
        await self._set_online(node, True)
        await getattr(self, f"_on_{kind}")(node, message)

    async def _on_status(self, node: Node, message: StatusMsg) -> None:
        return None

    async def _on_heartbeat(self, node: Node, message: HeartbeatMsg) -> None:
        node.heartbeat = message.model_dump(exclude={"v", "ts"})

    async def _on_telemetry(self, node: Node, message: TelemetryMsg) -> None:
        ts = aware(message.ts)
        if abs((clock.now() - ts).total_seconds()) > 300:
            ts = clock.now()  # the node's clock is clearly wrong
        for item in message.readings:
            good = item.quality == "good" and item.value is not None
            node.readings[item.metric] = {"value": item.value if good else None, "quality": "good" if good else "fault", "ts": iso(ts)}
            hub.broadcast("sensor.reading", {"device_id": str(node.id), "metric": item.metric, "unit": unit_of(item.metric),
                                             **node.readings[item.metric]})
            if good:
                minute = ts.replace(second=0, microsecond=0)
                self.buffer.setdefault((node.id, item.metric, minute), []).append(item.value)
                await engine.reading(item.metric, item.value, node.subject, node.settings)
        await self._save(f"dev:last:{node.uid}", json.dumps(node.readings))
        await self.evaluate(node)

    @staticmethod
    def _state(message: StateMsg) -> Dict[str, Any]:
        return {**message.model_dump(exclude={"v", "ts"}), "ts": iso(aware(message.ts))}

    async def _on_state(self, node: Node, message: StateMsg) -> None:
        before = node.state.get("circulation") or {}
        node.state = self._state(message)
        await self._save(f"dev:state:{node.uid}", json.dumps(node.state))
        hub.broadcast("device.state", {"device_id": str(node.id), "zone_id": str(node.zone_id), "state": node.state,
                                       "source": "node", "ts": node.state["ts"]})
        now = node.state.get("circulation") or {}
        if now and (now["state"], now["on"]) != (before.get("state"), before.get("on")):
            hub.broadcast("hydro.circulation", {"zone_id": str(node.zone_id), "state": "running" if now["on"] else "stopped",
                                                "reason": now["state"], "remaining_sec": now.get("remaining_sec")})
        await self.evaluate(node)

    async def _on_event(self, node: Node, message: EventMsg) -> None:
        source_id = f"{node.uid}:{message.event_id}"
        ts = min(aware(message.ts), clock.now())  # buffered records keep their original time (FR-HYDRO-22)
        data = message.data
        async with SessionLocal() as db:
            if await db.scalar(select(EventLog.id).where(EventLog.source_event_id == source_id)):
                return
            db.add(EventLog(id=uuid.uuid4(), ts=ts, event_type=f"{SECTIONS[node.type]}.{message.type}", actor_type="node", device_id=node.id,
                            zone_id=node.zone_id, result=str(data.get("result") or data.get("reason") or "")[:40] or None,
                            details=data, source_event_id=source_id))
            await db.commit()
        part = node.parts.get(str(data.get("channel")))
        if message.type == "update":
            hub.broadcast("device.update", {"device_id": str(node.id), "result": data.get("result"), "version": data.get("version")})
        if message.type == "cutoff" and part:
            await engine.condition("runtime_cutoff", True, part)
        if message.type == "irrigation":
            await self._irrigation_run(node, part, data)
        if message.type in ("dose", "dosing_blocked"):
            hub.broadcast("hydro.dose", {"zone_id": str(node.zone_id), "channel": data.get("channel"), "duration_ms": data.get("duration_ms"),
                                         "result": data.get("result") or "blocked", "lockout_sec": data.get("lockout_sec")})

    async def _on_ack(self, node: Node, message: AckMsg) -> None:
        future = self.acks.get(f"{node.uid}:{message.cmd_id}")
        if future and not future.done():
            future.set_result(message)

    async def _save(self, key: str, value: str) -> None:
        try:
            await get_redis().set(key, value)
        except RedisError:
            pass  # the in-memory copy stays valid

    async def _set_online(self, node: Node, online: bool) -> None:
        if node.online == online:
            return
        node.online = online
        node.offline_since = None if online else clock.now()
        node.held = False
        if online:
            node.grouped = False
        else:
            async with SessionLocal() as db:
                await db.execute(update(Device).where(Device.id == node.id).values(last_seen_at=node.last_seen))
                await db.commit()
        log.info("node online" if online else "node offline", extra={"uid": node.uid})
        hub.broadcast("device.status", {"device_id": str(node.id), "online": online, "ts": iso(clock.now())})

    # ---- watchdog ----
    def broker(self, connected: bool) -> None:
        self.broker_connected = connected
        self.broker_down_since = None if connected else (self.broker_down_since or clock.now())
        self.broker_up_since = clock.now() if connected else None

    async def watch(self) -> None:
        """Run every few seconds: silence, offline groups and all conditions that depend on time."""
        now = clock.now()
        server = Subject()
        await engine.condition("broker_down", not self.broker_connected, server, self.broker_down_since)
        for node in list(self.nodes.values()):
            if node.online and node.last_seen and (now - node.last_seen).total_seconds() >= SILENCE_SEC:
                await self._set_online(node, False)
        self._group_offline(now)
        grouped = [n for n in self.nodes.values() if n.grouped]
        await engine.condition("mass_offline", bool(grouped), server, count=len(grouped),
                               devices_en=[n.names["device_en"] for n in grouped][:30], devices_km=[n.names["device_km"] for n in grouped][:30])
        for node in list(self.nodes.values()):
            await self.evaluate(node)
        await engine.tick()
        for node in list(self.nodes.values()):
            if node.last_seen:
                await self._save(f"dev:seen:{node.uid}", node.last_seen.isoformat())
            if node.last_run:
                await self._save(f"dev:run:{node.uid}", node.last_run.isoformat())

    def _group_offline(self, now: datetime) -> None:
        """Five or more nodes lost within 60 s give one combined alert (FR-ALERT-10)."""
        if not self.broker_connected:
            return
        rule = engine.by_code.get("node_offline")
        delay = rule.hold_sec if rule else SILENCE_SEC
        lost = sorted(
            (n for n in self.nodes.values() if not n.online and n.offline_since and n.last_seen and not n.grouped
             and not (rule and (rule.id, n.id) in engine.active)),
            key=lambda n: n.offline_since,
        )
        for node in lost:
            node.held = False
        for first in lost:
            group = [n for n in lost if timedelta(0) <= n.offline_since - first.offline_since <= timedelta(seconds=60)]
            if len(group) < 5:
                continue
            # After a broker outage every node gets the full delay to come back
            since = max(first.offline_since, self.broker_up_since or first.offline_since)
            ready = (now - since).total_seconds() >= delay
            for node in group:
                node.grouped, node.held = ready, not ready

    async def evaluate(self, node: Node) -> None:
        now, subject = clock.now(), node.subject
        if node.last_seen is None:
            return  # registered but never connected
        if node.online:
            await engine.condition("node_offline", False, subject)
        elif self.broker_connected and not node.grouped and not node.held and node.offline_since:
            since = max(node.offline_since, self.broker_up_since or node.offline_since)
            await engine.condition("node_offline", True, subject, since)
        if node.type == "poultry_node":
            return await self._evaluate_poultry(node)
        if node.type == "irrigation_node":
            return await self._evaluate_irrigation(node)
        if node.type != "hydroponic_node":
            return
        state = node.state
        circulation, supply, dosing = state.get("circulation") or {}, state.get("supply") or {}, state.get("dosing") or {}
        if node.online and circulation.get("on") and state.get("flow") is not False and not state.get("flow_fault"):
            node.last_run = node.last_seen  # the last proof, so a power cut counts from the last message
        node.last_run = node.last_run or now  # first contact starts the interruption timer
        allowed = timedelta(minutes=node.settings.longest_off_min() + node.settings.max_interruption_min)
        await engine.condition("circulation_stopped", now - node.last_run > allowed, subject,
                               reason=circulation.get("state") if node.online else "node_offline")
        if not node.online or not state:
            return
        faults = sorted(m for m, r in node.readings.items() if r["quality"] == "fault")
        await engine.condition("sensor_fault", bool(faults), subject, metrics=faults)
        await engine.condition("tank_low", state.get("tank") == "low", subject)
        await engine.condition("flow_fault", bool(state.get("flow_fault")), subject)
        if supply:
            await engine.condition("mains_loss", not supply["mains"], subject)
            await engine.condition("battery_low", supply["battery"] == "low", subject, value=supply.get("battery_v"), unit="V",
                                   threshold=node.settings.battery_low_v)
            await engine.condition("battery_disconnected", supply["battery"] == "disconnected", subject)
        if dosing:
            await engine.condition("dosing_limit", bool(dosing.get("limited")), subject, channels=dosing.get("limited"))
            stopped = [k for k in ("ph", "ec") if dosing[k]["state"] == "no_effect"]
            await engine.condition("dosing_no_effect", bool(stopped), subject, metrics=stopped)
        topup = state.get("topup") or {}
        await engine.condition("topup_fault", topup.get("state") == "fault", subject)

    async def _evaluate_poultry(self, node: Node) -> None:
        if not node.online or not node.state:
            return
        active, subject = node.state.get("failsafes") or [], node.subject
        value = {m: r["value"] for m, r in node.readings.items()}
        await engine.condition("coop_hot", "fan_hot" in active, subject, value=value.get("temperature"), threshold=node.settings.fan_on,
                               unit="°C", operator=">")
        await engine.condition("coop_air_sensor", "air_sensor" in active, subject)
        await engine.condition("brooder_probe", "brooder_probe" in active, subject)
        await engine.condition("brooder_hot", "brooder_hot" in active, subject, value=value.get("brooder_temp"), threshold=38, unit="°C", operator=">")
        await engine.condition("node_time", node.state.get("time_valid") is False, subject)
        # The air sensor (which also measures humidity) and the brooder probe have their own alerts above
        faults = {m for m, r in node.readings.items() if r["quality"] == "fault"}
        faults -= {"brooder_temp", "temperature", *(["humidity"] if "temperature" in faults else [])}
        await engine.condition("sensor_fault", bool(faults), subject, metrics=sorted(faults))

    async def _evaluate_irrigation(self, node: Node) -> None:
        if not node.online or not node.state:
            return
        state, subject = node.state.get("irrigation") or {}, node.subject
        await engine.condition("tank_low", state.get("source") == "pump" and state.get("tank") == "low", subject)
        await engine.condition("irrigation_leak", state.get("leak") is True, subject)
        await engine.condition("node_time", node.state.get("time_valid") is False, subject)
        faults = sorted(m for m, r in node.readings.items() if r["quality"] == "fault")
        await engine.condition("sensor_fault", bool(faults), subject, metrics=faults)

    async def _irrigation_run(self, node: Node, part: Optional[Subject], data: Dict[str, Any]) -> None:
        """A finished or skipped run of one bed: live update, alerts, and the check for moisture that does not rise (FR-IRR-39)."""
        result = data.get("result")
        hub.broadcast("irrigation.run", {"zone_id": str(node.zone_id), "bed_id": str(part.device_id) if part else None, "channel": data.get("channel"),
                                         "trigger": data.get("trigger"), "result": result, "minutes": data.get("minutes"),
                                         "moisture_before": data.get("moisture_before"), "moisture_after": data.get("moisture_after")})
        if part is None:
            return
        if result == "no_flow":
            await engine.condition("irrigation_no_flow", True, part)
        if result == "daily_limit" or data.get("reason") == "daily_limit":
            await engine.condition("irrigation_daily_limit", True, part)
        if result == "interrupted":
            await engine.condition("irrigation_interrupted", True, part)
        if result not in ("done", "run_limit"):
            return
        await engine.condition("irrigation_no_flow", False, part)
        before, after, minutes, planned = (data.get(k) for k in ("moisture_before", "moisture_after", "minutes", "planned_min"))
        if None in (before, after, minutes, planned) or minutes < planned - 0.05:
            return  # no probe, or not a full run
        async with SessionLocal() as db:
            bed = await db.get(Device, part.device_id)
            if bed is None:
                return
            count = 0 if after - before >= 2 else (bed.config or {}).get("dry_runs", 0) + 1
            bed.config = {**(bed.config or {}), "dry_runs": count}
            await db.commit()
        await engine.condition("irrigation_no_rise", count >= 1, part, value=round(after - before, 1), unit="%")
        await engine.condition("irrigation_blocked", count >= 3, part, count=count)

    # ---- storage ----
    async def flush(self, everything: bool = False) -> None:
        """Store one averaged value per metric and minute, in one batch (NFR-OPS-07)."""
        current = clock.now().replace(second=0, microsecond=0)
        ready = [k for k in self.buffer if everything or k[2] < current]
        if not ready:
            return
        rows = [{"device_id": k[0], "metric": k[1], "ts": k[2], "value": round(sum(self.buffer[k]) / len(self.buffer[k]), 4), "quality": "good"}
                for k in ready]
        if db_engine.dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        async with SessionLocal() as db:
            await db.execute(insert(SensorReading).on_conflict_do_nothing(), rows)
            for node in self.nodes.values():
                if node.online:
                    await db.execute(update(Device).where(Device.id == node.id).values(last_seen_at=node.last_seen))
            await db.commit()
        for key in ready:
            self.buffer.pop(key, None)


runtime = Runtime()
