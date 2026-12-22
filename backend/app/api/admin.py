"""Administration (FR-ADMIN): users, nodes, zones, alert rules, audit log and system health."""
import csv
import io
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.common import Names, Page, RequiredNames, device_out, get_node, get_zone, live_out, names, zone_out
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.core.security import check_password_rules, hash_password
from app.models import AlertRule, Camera, Device, EventLog, Schedule, User, Zone
from app.services.alerts import METRIC_UNITS, engine
from app.services.audit import log_event
from app.services.cameras import cameras
from app.services.clock import clock, iso
from app.services.commands import publish_config, send_command
from app.services.health import system_health
from app.services.hub import hub
from app.services.farm import DEFAULT_RUNTIME_SEC, HOUSE_KINDS, MAX_HOUSE_OUTPUTS, ONE_WIRE, OUTPUTS, POULTRY_PARTS
from app.services.hydro import ANALOG, HYDRO_PARTS, OPTIONAL_PARTS, ZONE_THRESHOLDS
from app.services.irrigation import IRRIGATION_KINDS, BedSettings, load_bed, load_irrigation
from app.services.mqtt import link
from app.services.runtime import aware, runtime

router = APIRouter(prefix="/admin")
Admin = Depends(require("admin"))
Role = Literal["admin", "user", "viewer"]


async def commit_unique(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("duplicate")


# ---- users ----
class UserIn(BaseModel):
    username: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{2,49}$")
    display_name: str = Field("", max_length=120)
    role: Role
    preferred_lang: Literal["en", "km"] = "en"
    password: str = Field(max_length=200)


class UserPatch(BaseModel):
    display_name: Optional[str] = Field(None, max_length=120)
    role: Optional[Role] = None
    preferred_lang: Optional[Literal["en", "km"]] = None
    is_active: Optional[bool] = None


class ResetIn(BaseModel):
    password: str = Field(max_length=200)


def user_out(user: User) -> Dict[str, Any]:
    return {"id": str(user.id), "username": user.username, "display_name": user.display_name, "role": user.role, "preferred_lang": user.preferred_lang,
            "is_active": user.is_active, "must_change_password": user.must_change_password, "telegram_linked": bool(user.telegram_chat_id),
            "facebook_linked": bool(user.facebook_psid), "totp_enabled": bool(user.totp_secret), "created_at": iso(user.created_at)}


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise AppError("not_found")
    return user


@router.get("/users")
async def list_users(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    return [user_out(u) for u in await db.scalars(select(User).order_by(User.created_at))]


@router.post("/users", status_code=201)
async def create_user(body: UserIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    check_password_rules(body.password, body.username)
    user = User(id=uuid.uuid4(), **body.model_dump(exclude={"password"}), password_hash=hash_password(body.password), must_change_password=True)
    db.add(user)
    log_event(db, "user.created", current=current, details={"user_id": str(user.id), "username": user.username, "role": user.role})
    await commit_unique(db)
    return user_out(user)


@router.patch("/users/{user_id}")
async def update_user(user_id: uuid.UUID, body: UserPatch, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    # Locking all active admins keeps two parallel requests from removing the last two (FR-AUTH-09)
    admins = (await db.scalars(select(User).where(User.role == "admin", User.is_active.is_(True)).with_for_update())).all()
    user = await get_user(db, user_id)
    changes = {k: v for k, v in body.model_dump(exclude_none=True).items() if getattr(user, k) != v}
    loses_admin = changes.get("is_active") is False or changes.get("role", "admin") != "admin"
    if loses_admin and [a.id for a in admins] == [user.id]:
        raise AppError("last_admin")
    for name, value in changes.items():
        setattr(user, name, value)
    revoke = "role" in changes or changes.get("is_active") is False
    if changes.get("role", "admin") != "admin":
        user.totp_secret = None  # two-factor sign-in is for admins only (FR-AUTH-10)
    if revoke:
        user.token_version += 1
    if changes:
        log_event(db, "user.changed", current=current, details={"user_id": str(user.id), "username": user.username, "changes": changes})
    await db.commit()
    if revoke:
        hub.close(user.id)
    return user_out(user)


@router.post("/users/{user_id}/reset-password")
async def reset_password(user_id: uuid.UUID, body: ResetIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    user = await get_user(db, user_id)
    check_password_rules(body.password, user.username)
    user.password_hash, user.must_change_password = hash_password(body.password), True
    user.token_version += 1
    had_totp, user.totp_secret = bool(user.totp_secret), None  # the way back in after a lost phone (FR-AUTH-10)
    log_event(db, "user.password_reset", current=current, details={"user_id": str(user.id), "username": user.username, "totp_removed": had_totp})
    await db.commit()
    hub.close(user.id)
    return user_out(user)


@router.post("/users/{user_id}/revoke-sessions")
async def revoke_sessions(user_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    user = await get_user(db, user_id)
    user.token_version += 1
    log_event(db, "user.sessions_revoked", current=current, details={"user_id": str(user.id), "username": user.username})
    await db.commit()
    hub.close(user.id)
    return user_out(user)


# ---- zones ----
ZONE_TYPES = Literal["house", "poultry", "hydroponic", "irrigation"]


class ZoneIn(RequiredNames):
    type: ZONE_TYPES


class ZonePatch(Names):
    type: Optional[ZONE_TYPES] = None


async def _zone_devices(db: AsyncSession, zone_id: uuid.UUID) -> bool:
    return bool(await db.scalar(select(Device.id).where(Device.zone_id == zone_id, Device.removed_at.is_(None)).limit(1)))


async def _zone_cameras(db: AsyncSession, zone_id: uuid.UUID) -> bool:
    return bool(await db.scalar(select(Camera.id).where(Camera.zone_id == zone_id, Camera.removed_at.is_(None)).limit(1)))


@router.get("/zones")
async def list_zones(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Zone).where(Zone.removed_at.is_(None)).order_by(Zone.created_at))).all()
    nodes = (await db.scalars(select(Device.zone_id).where(Device.parent_id.is_(None), Device.removed_at.is_(None)))).all()
    watched = (await db.scalars(select(Camera.zone_id).where(Camera.removed_at.is_(None)))).all()
    return [{**zone_out(z), "raw_name_en": z.name_en, "raw_name_km": z.name_km, "device_count": nodes.count(z.id), "camera_count": watched.count(z.id)}
            for z in rows]


@router.post("/zones", status_code=201)
async def create_zone(body: ZoneIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    zone = Zone(id=uuid.uuid4(), **body.model_dump(), settings={})
    db.add(zone)
    log_event(db, "zone.created", current=current, details={"zone_id": str(zone.id), **body.model_dump()})
    await db.commit()
    return zone_out(zone)


@router.patch("/zones/{zone_id}")
async def update_zone(zone_id: uuid.UUID, body: ZonePatch, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    zone = await get_zone(db, zone_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("type", zone.type) != zone.type and (changes["type"] is None or await _zone_devices(db, zone.id)):
        raise AppError("zone_not_empty")
    for name, value in changes.items():
        setattr(zone, name, value)
    if not zone.name_en and not zone.name_km:
        raise AppError("validation_error", {"name_en": "Give a name in English or Khmer"})
    log_event(db, "zone.changed", current=current, zone_id=zone.id, details=changes)
    await db.commit()
    await runtime.reload()
    await cameras.reload()
    return zone_out(zone)


@router.delete("/zones/{zone_id}", status_code=204)
async def delete_zone(zone_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    zone = await get_zone(db, zone_id)
    if await _zone_devices(db, zone.id):
        raise AppError("zone_not_empty")
    if await _zone_cameras(db, zone.id):
        raise AppError("zone_has_cameras")
    zone.removed_at = clock.now()
    log_event(db, "zone.deleted", current=current, zone_id=zone.id)
    await db.commit()


# ---- devices ----
class NodeIn(RequiredNames):
    device_uid: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,31}$")
    type: Literal["house_node", "poultry_node", "hydroponic_node", "irrigation_node"]
    zone_id: uuid.UUID

    @field_validator("device_uid")
    @classmethod
    def _reserved(cls, value: str) -> str:
        if value.startswith("shf-"):
            raise ValueError("UIDs starting with shf- are reserved")
        return value


CHANNEL = r"^(gpio\d{1,2}|exp\d{1,2}|adc\d{1,2}|i2c)$"


class PartIn(RequiredNames):
    """A lamp, fan or high-power appliance on a house node, or a part of an irrigation node (FR-IRR-22).
    The type sets the safety class (FR-ADMIN-03)."""

    type: Literal["lamp", "fan", "appliance", "pump", "main_valve", "bed", "moisture", "float", "flow", "rain"]
    channel: str = Field(pattern=CHANNEL)
    max_runtime_sec: int = Field(DEFAULT_RUNTIME_SEC, ge=60, le=7200, description="Only for an appliance")
    restore_last: bool = Field(False, description="Lamp or fan: return to the last state after a power cut")
    button: Optional[str] = Field(None, pattern=r"^gpio\d{1,2}$", description="Lamp or fan: input of a push-button")


class PartPatch(Names):
    id: uuid.UUID
    channel: Optional[str] = Field(None, pattern=CHANNEL)
    restore_last: Optional[bool] = None
    button: Optional[str] = Field(None, pattern=r"^gpio\d{1,2}$")
    unit: Optional[str] = Field(None, max_length=10)
    is_enabled: Optional[bool] = None
    max_runtime_sec: Optional[int] = Field(None, ge=60, le=7200)


class NodePatch(Names):
    zone_id: Optional[uuid.UUID] = None
    is_enabled: Optional[bool] = None
    parts: List[PartPatch] = Field([], max_length=40)


class MaintenanceIn(BaseModel):
    minutes: int = Field(30, ge=0, le=120, description="5 to 120, or 0 to end the mode early")

    @field_validator("minutes")
    @classmethod
    def _range(cls, value: int) -> int:
        if 0 < value < 5:
            raise ValueError("must be 0 or 5 to 120")
        return value


NODE_ZONE = {"house_node": "house", "poultry_node": "poultry", "hydroponic_node": "hydroponic", "irrigation_node": "irrigation"}
# Output-capable ESP32 pins that are safe at boot, and the ADC1 pins usable while Wi-Fi is on (C-06, IF-HW-01)
OUTPUT_PINS = {4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33}
INPUT_PINS = OUTPUT_PINS | {34, 35, 36, 39}
ADC1_PINS = {32, 33, 34, 35, 36, 39}


async def _check_zone(db: AsyncSession, node_type: str, zone_id: uuid.UUID, node_id: Optional[uuid.UUID] = None) -> Zone:
    zone = await get_zone(db, zone_id)
    if zone.type != NODE_ZONE[node_type]:
        raise AppError("validation_error", {"zone_id": "The zone type does not match the device type"})
    if node_type != "house_node":  # its settings belong to the zone
        other = await db.scalar(select(Device.id).where(Device.zone_id == zone.id, Device.parent_id.is_(None), Device.removed_at.is_(None)))
        if other and other != node_id:
            raise AppError("zone_has_node")
    return zone


def check_channels(parts: List[Device]) -> None:
    """Refuse duplicate and unusable channels on one node (FR-ADMIN-03)."""
    seen: Dict[str, str] = {}
    errors: Dict[str, str] = {}
    parts = sorted(parts, key=lambda p: p.channel != "i2c")  # so the fixed pins are known first
    for part in parts:
        if part.type in ("float", "circulation") and not (part.is_enabled and part.channel):
            errors[str(part.id)] = f"{part.type} cannot be disabled: the pump needs dry-run protection"  # FR-HYDRO-03
        if not part.is_enabled and (part.type == "temperature" or (part.type == "fan" and any(p.type == "temperature" for p in parts))):
            errors[str(part.id)] = f"{part.type} cannot be disabled: it protects the birds from heat"  # FR-POULTRY-04
        if not part.is_enabled or not part.channel:
            continue
        button = (part.config or {}).get("button")
        if button:
            if button in seen or button == part.channel or int(button[4:]) not in INPUT_PINS:
                errors[str(part.id)] = f"{button} cannot be used for this push-button"
            seen[button] = "a push-button"
        if part.type in ("temperature", "humidity") or part.channel == "i2c":
            if (part.channel == "i2c") != (part.type in ("temperature", "humidity")):
                errors[str(part.id)] = f"{part.channel} cannot be used for {part.type}"
            for pin in ("gpio21", "gpio22"):  # fixed I2C pins
                seen[pin] = "the air sensor"
            continue
        kind, number = re.match(r"([a-z]+)(\d+)", part.channel).groups()
        if part.type == "water_temp" and any(p.type == "brooder_temp" and p.is_enabled and p.channel not in (None, part.channel) for p in parts):
            errors[str(part.id)] = "Both probes must be on the same pin"  # the firmware reads one 1-Wire line
        shared = part.type in ONE_WIRE and seen.get(part.channel) in ONE_WIRE
        if part.channel in seen and not shared:
            errors[str(part.id)] = f"{part.channel} is already used by {seen[part.channel]}"
        output = part.type in OUTPUTS
        if kind == "gpio":
            # The DS18B20 data line is also driven by the node, so it needs an output pin
            allowed = ADC1_PINS if part.type in ANALOG or part.type == "moisture" else OUTPUT_PINS if output or part.type in ONE_WIRE else INPUT_PINS
            if int(number) not in allowed:
                errors[str(part.id)] = f"{part.channel} cannot be used for {part.type}"
        elif (kind == "adc") != (part.type in ANALOG or part.type == "moisture") or (kind == "exp" and not output) or int(number) > 15:
            errors[str(part.id)] = f"{part.channel} cannot be used for {part.type}"
        seen[part.channel] = part.type
    if errors:
        raise AppError("validation_error", errors)


def node_out(node: Device, parts: List[Device]) -> Dict[str, Any]:
    live = live_out(node.id)
    return {**device_out(node), "raw_name_en": node.name_en, "raw_name_km": node.name_km, **live,
            "children": [device_out(p) for p in parts], "config_applied": live["applied_version"] == node.config_version}


async def _parts(db: AsyncSession, node_id: uuid.UUID) -> List[Device]:
    return list(await db.scalars(select(Device).where(Device.parent_id == node_id, Device.removed_at.is_(None)).order_by(Device.type)))


@router.get("/devices")
async def list_nodes(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Device).where(Device.removed_at.is_(None)).order_by(Device.created_at, Device.type))).all()
    # Last news about new firmware of each node (FR-ADMIN-13)
    nodes = [n for n in rows if n.parent_id is None]
    newest = select(EventLog.device_id, func.max(EventLog.ts).label("ts")).where(
        EventLog.device_id.in_([n.id for n in nodes]), EventLog.event_type.in_([f"{s}.update" for s in ("house", "poultry", "hydro", "irrigation")])).group_by(EventLog.device_id).subquery()
    news = {e.device_id: {"result": e.result, "version": e.details.get("version"), "reason": e.details.get("reason"), "ts": iso(e.ts)}
            for e in await db.scalars(select(EventLog).join(newest, (EventLog.device_id == newest.c.device_id) & (EventLog.ts == newest.c.ts)).where(EventLog.event_type.like("%.update")))}
    return {"items": [{**node_out(n, [p for p in rows if p.parent_id == n.id]), "last_update": news.get(n.id)} for n in nodes],
            "rejected_messages": dict(runtime.rejected)}


@router.post("/devices", status_code=201)
async def register_node(body: NodeIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    """Create the node, its parts and its MQTT login. The password is shown only in this answer."""
    await _check_zone(db, body.type, body.zone_id)
    if await db.scalar(select(Device.id).where(Device.device_uid == body.device_uid)):
        raise AppError("duplicate")
    node = Device(id=uuid.uuid4(), **body.model_dump(), config={}, calibration={})
    db.add(node)
    await db.flush()
    parts = []
    template = {"hydroponic_node": HYDRO_PARTS, "poultry_node": POULTRY_PARTS}.get(body.type, ())
    if template:
        for kind, en, km, channel, unit, safety in template:
            parts.append(Device(id=uuid.uuid4(), parent_id=node.id, zone_id=node.zone_id, name_en=en, name_km=km, type=kind, channel=channel, unit=unit,
                                safety_class=safety, max_runtime_sec=10 if safety == "dosing" else None, config={}, calibration={},
                                is_enabled=kind not in OPTIONAL_PARTS))
        db.add_all(parts)
    log_event(db, "device.registered", current=current, device_id=node.id, zone_id=node.zone_id, details={"device_uid": node.device_uid, "type": node.type})
    password = await link.create_node(node.device_uid)
    await commit_unique(db)
    await runtime.reload()
    await publish_config(db, node.id)
    return {**node_out(node, parts), "mqtt": {"username": node.device_uid, "password": password, "topic_prefix": f"shf/v1/{node.device_uid}/"}}


@router.patch("/devices/{device_id}")
async def update_node(device_id: uuid.UUID, body: NodePatch, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    node = await get_node(db, device_id)
    parts = await _parts(db, node.id)
    changes = body.model_dump(exclude_unset=True, exclude={"parts"}, mode="json")
    if body.zone_id and body.zone_id != node.zone_id:
        await _check_zone(db, node.type, body.zone_id, node.id)
        for row in [node, *parts]:
            row.zone_id = body.zone_id
    for name in ("name_en", "name_km"):
        if name in body.model_fields_set:
            setattr(node, name, getattr(body, name))
    if not node.name_en and not node.name_km:
        raise AppError("validation_error", {"name_en": "Give a name in English or Khmer"})
    by_id = {p.id: p for p in parts}
    for patch in body.parts:
        part = by_id.get(patch.id)
        if part is None:
            raise AppError("not_found")
        values = patch.model_dump(exclude_unset=True, exclude={"id"})
        if part.safety_class != "high_power":
            values.pop("max_runtime_sec", None)  # the 10 s limit of dosing pumps is fixed in the firmware (FR-HYDRO-18)
        elif not 60 <= values.get("max_runtime_sec", 60) <= 7200:
            raise AppError("validation_error", {"max_runtime_sec": "60 to 7200"})
        own = {new: values.pop(name) for name, new in (("restore_last", "restore"), ("button", "button")) if name in values}
        if own and node.type == "house_node" and part.type in ("lamp", "fan"):
            part.config = {**part.config, **own}
        for name, value in values.items():
            if value is not None or name in ("name_en", "name_km", "unit"):
                setattr(part, name, value)
        changes.setdefault("parts", []).append({"type": part.type, **values, **own})
    if node.type == "irrigation_node" and load_irrigation((await get_zone(db, node.zone_id)).settings).source == "pump":
        for part in parts:
            if part.type in ("pump", "float") and not part.is_enabled:
                raise AppError("validation_error", {str(part.id): "The zone takes its water from the pump, which needs the pump and the float switch"})
    check_channels(parts)
    enable = body.is_enabled if body.is_enabled is not None and body.is_enabled != node.is_enabled else None
    if enable is not None:
        node.is_enabled = enable
        await link.enable_node(node.device_uid, enable)
    node.config_version += 1
    log_event(db, "device.changed", current=current, device_id=node.id, zone_id=node.zone_id, details=changes)
    await db.commit()
    if enable is False:
        await engine.drop_device(node.id)
    await runtime.reload()
    await publish_config(db, node.id)
    return node_out(node, parts)


@router.post("/devices/{device_id}/rotate-credentials")
async def rotate_credentials(device_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    node = await get_node(db, device_id)
    password = await link.create_node(node.device_uid)
    if not node.is_enabled:
        await link.enable_node(node.device_uid, False)
    log_event(db, "device.credentials_rotated", current=current, device_id=node.id, zone_id=node.zone_id)
    await db.commit()
    return {"mqtt": {"username": node.device_uid, "password": password, "topic_prefix": f"shf/v1/{node.device_uid}/"}}


@router.delete("/devices/{device_id}", status_code=204)
async def remove_node(device_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    """History stays; the UID becomes free for a replacement node."""
    node = await get_node(db, device_id)
    uid = node.device_uid
    await link.delete_node(uid)
    await link.forget_node(uid)
    parts = await _parts(db, node.id)
    for row in [node, *parts]:
        row.removed_at, row.is_enabled = clock.now(), False
    await _drop_schedules(db, current, parts)
    node.config, node.device_uid = {**node.config, "former_uid": uid}, None
    log_event(db, "device.removed", current=current, device_id=node.id, zone_id=node.zone_id, details={"device_uid": uid})
    await db.commit()
    for row in [node, *parts]:
        await engine.drop_device(row.id)
    await runtime.reload()


async def _drop_schedules(db: AsyncSession, current: Current, parts: List[Device]) -> None:
    """A schedule cannot outlive its device."""
    for schedule in await db.scalars(select(Schedule).where(Schedule.device_id.in_([p.id for p in parts]))):
        log_event(db, "schedule.deleted", current=current, device_id=schedule.device_id, result="device_removed",
                  details={"schedule_id": str(schedule.id), "action": schedule.action, "time_local": schedule.time_local})
        await db.delete(schedule)


async def _own_parts_node(db: AsyncSession, device_id: uuid.UUID) -> Device:
    """A node whose parts the admin chooses: a house or irrigation node."""
    node = await get_node(db, device_id)
    if node.type not in ("house_node", "irrigation_node"):
        raise AppError("validation_error", {"device_id": "The parts of this device type are fixed"})
    return node


def _irrigation_part(node: Device, parts: List[Device], body: PartIn) -> Device:
    """A pump, valve or sensor of an irrigation node (FR-IRR-22). Beds and probes are numbered; the others are one each."""
    if body.type not in IRRIGATION_KINDS:
        raise AppError("validation_error", {"type": "Not a part of an irrigation node"})
    if sum(p.type == body.type for p in parts) >= IRRIGATION_KINDS[body.type]:
        raise AppError("too_many_outputs")
    key, config = body.type, {}
    if body.type in ("bed", "moisture"):
        number = node.config.get(f"next_{body.type}", 1)  # never used twice, so old records stay clear
        node.config = {**node.config, f"next_{body.type}": number + 1}
        key = f"{body.type}_{number}"
    if body.type == "bed":
        config = BedSettings().out()
    return Device(id=uuid.uuid4(), parent_id=node.id, zone_id=node.zone_id, type=body.type, channel=body.channel, safety_class="standard",
                  unit="%" if body.type == "moisture" else None, config={"key": key, **config}, calibration={}, is_enabled=True,
                  name_en=body.name_en, name_km=body.name_km)


async def _parts_changed(db: AsyncSession, node: Device) -> Dict[str, Any]:
    node.config_version += 1
    await db.commit()
    await runtime.reload()
    await publish_config(db, node.id)
    return node_out(node, await _parts(db, node.id))


@router.post("/devices/{device_id}/parts", status_code=201)
async def add_part(device_id: uuid.UUID, body: PartIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    node = await _own_parts_node(db, device_id)
    parts = await _parts(db, node.id)
    if node.type == "irrigation_node":
        part = _irrigation_part(node, parts, body)
        check_channels([*parts, part])
        db.add(part)
        log_event(db, "device.part_added", current=current, device_id=node.id, zone_id=node.zone_id, details=body.model_dump(mode="json"))
        return await _parts_changed(db, node)
    if body.type not in HOUSE_KINDS:
        raise AppError("validation_error", {"type": "Not a part of a house node"})
    if len(parts) >= MAX_HOUSE_OUTPUTS:
        raise AppError("too_many_outputs")
    number = node.config.get("next_output", 1)  # never used twice, so old records stay clear
    strong = body.type == "appliance"
    config = {"key": f"{body.type}_{number}", **({} if strong else {"restore": body.restore_last, "button": body.button})}
    part = Device(id=uuid.uuid4(), parent_id=node.id, zone_id=node.zone_id, type=body.type, channel=body.channel, safety_class=HOUSE_KINDS[body.type],
                  max_runtime_sec=body.max_runtime_sec if strong else None, config=config, calibration={}, is_enabled=True, name_en=body.name_en, name_km=body.name_km)
    check_channels([*parts, part])
    db.add(part)
    node.config = {**node.config, "next_output": number + 1}
    log_event(db, "device.part_added", current=current, device_id=node.id, zone_id=node.zone_id, details=body.model_dump(mode="json"))
    return await _parts_changed(db, node)


@router.delete("/devices/{device_id}/parts/{part_id}")
async def remove_part(device_id: uuid.UUID, part_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    node = await _own_parts_node(db, device_id)
    parts = await _parts(db, node.id)
    part = next((p for p in parts if p.id == part_id), None)
    if part is None:
        raise AppError("not_found")
    if node.type == "irrigation_node":
        await _irrigation_part_removed(db, node, parts, part)
    part.removed_at, part.is_enabled = clock.now(), False
    await _drop_schedules(db, current, [part])
    log_event(db, "device.part_removed", current=current, device_id=part.id, zone_id=node.zone_id, details={"type": part.type, "channel": part.channel})
    answer = await _parts_changed(db, node)
    await engine.drop_device(part.id)
    return answer


async def _irrigation_part_removed(db: AsyncSession, node: Device, parts: List[Device], part: Device) -> None:
    """A pump keeps its dry-run protection (FR-IRR-23); a bed that loses its probe falls back to its timer."""
    zone = await get_zone(db, node.zone_id)
    if part.type in ("pump", "float") and load_irrigation(zone.settings).source == "pump":
        raise AppError("validation_error", {"type": "The zone takes its water from the pump. Change the water source to mains first."})
    if part.type == "moisture":
        key = part.config.get("key")
        for bed in parts:
            if bed.type == "bed" and load_bed(bed).probe == key:
                bed.config = {**bed.config, "probe": None, "mode": "timer"}


@router.post("/devices/{device_id}/maintenance")
async def maintenance(device_id: uuid.UUID, body: MaintenanceIn, current: Current = Depends(require("maintenance")), db: AsyncSession = Depends(get_db)):
    node = await get_node(db, device_id)
    live = runtime.by_id(node.id)
    if live is None:
        raise AppError("device_offline")
    return await send_command(db, current, live, "node", "maintenance", {"duration_sec": body.minutes * 60})


# ---- alert rules ----
class Recipients(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roles: List[Role] = ["admin", "user"]
    user_ids: List[uuid.UUID] = Field([], max_length=20)
    groups: bool = True


class RuleIn(RequiredNames):
    metric: Literal["ph", "ec", "solution_temp", "level", "temperature", "humidity", "brooder_temp", "water_temp"]
    operator: Literal[">", ">=", "<", "<="]
    threshold: float = Field(allow_inf_nan=False)
    clear_margin: float = Field(0, ge=0, le=1000)
    hold_sec: int = Field(0, ge=0, le=86400)
    severity: Literal["info", "warning", "critical"]
    cooldown_sec: Optional[int] = Field(None, ge=60, le=86400)
    recipients: Recipients = Recipients()
    zone_id: Optional[uuid.UUID] = None
    device_id: Optional[uuid.UUID] = None
    is_enabled: bool = True

    @model_validator(mode="after")
    def _cooldown(self):
        self.cooldown_sec = self.cooldown_sec or (600 if self.severity == "critical" else 1800)
        return self


class RulePatch(Names):
    operator: Optional[Literal[">", ">=", "<", "<="]] = None
    threshold: Optional[float] = Field(None, allow_inf_nan=False)
    clear_margin: Optional[float] = Field(None, ge=0, le=1000)
    hold_sec: Optional[int] = Field(None, ge=0, le=86400)
    severity: Optional[Literal["info", "warning", "critical"]] = None
    cooldown_sec: Optional[int] = Field(None, ge=60, le=86400)
    recipients: Optional[Recipients] = None
    is_enabled: Optional[bool] = None


def rule_out(rule: AlertRule) -> Dict[str, Any]:
    return {"id": str(rule.id), "code": rule.code, **names(rule), "metric": rule.metric, "unit": METRIC_UNITS.get(rule.metric, ""),
            "operator": rule.operator, "threshold": rule.threshold, "threshold_from_zone": (rule.code or "") in ZONE_THRESHOLDS,
            "clear_margin": rule.clear_margin, "hold_sec": rule.hold_sec, "severity": rule.severity, "cooldown_sec": rule.cooldown_sec,
            "recipients": rule.recipients, "zone_id": str(rule.zone_id) if rule.zone_id else None,
            "device_id": str(rule.device_id) if rule.device_id else None, "is_builtin": rule.is_builtin, "is_enabled": rule.is_enabled}


async def get_rule(db: AsyncSession, rule_id: uuid.UUID) -> AlertRule:
    rule = await db.get(AlertRule, rule_id)
    if rule is None:
        raise AppError("not_found")
    return rule


@router.get("/alert-rules")
async def list_rules(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    return [rule_out(r) for r in await db.scalars(select(AlertRule).order_by(AlertRule.is_builtin, AlertRule.code, AlertRule.name_en))]


@router.post("/alert-rules", status_code=201)
async def create_rule(body: RuleIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    if body.zone_id:
        await get_zone(db, body.zone_id)
    if body.device_id:
        await get_node(db, body.device_id)
    rule = AlertRule(id=uuid.uuid4(), **body.model_dump(exclude={"recipients"}), recipients=body.recipients.model_dump(mode="json"), is_builtin=False)
    db.add(rule)
    log_event(db, "rule.created", current=current, details={"rule_id": str(rule.id), **body.model_dump(mode="json")})
    await db.commit()
    await engine.reload()
    return rule_out(rule)


@router.patch("/alert-rules/{rule_id}")
async def update_rule(rule_id: uuid.UUID, body: RulePatch, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    rule = await get_rule(db, rule_id)
    changes = {k: v for k, v in body.model_dump(exclude_unset=True, mode="json").items() if v is not None}
    if rule.code == "node_offline" and not 60 <= changes.get("hold_sec", 60) <= 3600:
        raise AppError("validation_error", {"hold_sec": "60 to 3600"})
    if rule.code == "camera_offline" and not 120 <= changes.get("hold_sec", 120) <= 3600:
        raise AppError("validation_error", {"hold_sec": "120 to 3600"})
    if rule.is_builtin:
        for fixed in ("operator", "name_en", "name_km", *(["threshold"] if rule.operator is None or rule.code in ZONE_THRESHOLDS else [])):
            changes.pop(fixed, None)
    for name, value in changes.items():
        setattr(rule, name, value)
    log_event(db, "rule.changed", current=current, details={"rule_id": str(rule.id), "code": rule.code, "changes": changes})
    await db.commit()
    await engine.reload()
    return rule_out(rule)


@router.delete("/alert-rules/{rule_id}", status_code=204)
async def delete_rule(rule_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    rule = await get_rule(db, rule_id)
    if rule.is_builtin:
        raise AppError("builtin_rule")
    log_event(db, "rule.deleted", current=current, details={"rule_id": str(rule.id), "name": rule.name_en or rule.name_km})
    await db.delete(rule)
    await db.commit()
    await engine.reload()


@router.post("/alert-rules/{rule_id}/test", status_code=202)
async def test_rule(rule_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    from app.core.config import get_settings

    rule = await get_rule(db, rule_id)
    if not get_settings().TELEGRAM_BOT_TOKEN:
        raise AppError("telegram_not_configured")
    if engine.enqueue is None:
        raise AppError("service_unavailable")
    details = {"title_en": rule.name_en or rule.name_km, "title_km": rule.name_km or rule.name_en, "operator": rule.operator, "threshold": rule.threshold,
               "value": rule.threshold, "unit": METRIC_UNITS.get(rule.metric, ""), "names": {}}
    await engine.enqueue("deliver_alert", {"kind": "test", "severity": rule.severity, "details": details, "recipients": rule.recipients, "ts": iso(clock.now())})
    log_event(db, "rule.tested", current=current, details={"rule_id": str(rule.id)})
    await db.commit()
    return {"queued": True}


# ---- audit log ----
class LogFilter:
    def __init__(
        self,
        from_: Optional[datetime] = Query(None, alias="from"),
        to: Optional[datetime] = None,
        user_id: Optional[uuid.UUID] = None,
        device_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = Query(None, max_length=40, description="An exact type, or a group such as auth"),
        result: Optional[str] = Query(None, max_length=40),
    ):
        self.from_, self.to, self.user_id, self.device_id, self.event_type, self.result = from_, to, user_id, device_id, event_type, result

    def apply(self, stmt):
        if self.from_:
            stmt = stmt.where(EventLog.ts >= aware(self.from_))
        if self.to:
            stmt = stmt.where(EventLog.ts < aware(self.to))
        if self.user_id:
            stmt = stmt.where(EventLog.actor_id == self.user_id)
        if self.device_id:
            stmt = stmt.where(EventLog.device_id == self.device_id)
        if self.event_type:
            stmt = stmt.where(or_(EventLog.event_type == self.event_type, EventLog.event_type.startswith(f"{self.event_type}.", autoescape=True)))
        if self.result:
            stmt = stmt.where(EventLog.result == self.result)
        return stmt


async def _log_rows(db: AsyncSession, stmt) -> List[Dict[str, Any]]:
    wrapped = aliased(EventLog, stmt.subquery())
    rows = await db.execute(
        select(wrapped, User.username, Device.name_en, Device.name_km, Zone.name_en, Zone.name_km)
        .outerjoin(User, User.id == wrapped.actor_id).outerjoin(Device, Device.id == wrapped.device_id).outerjoin(Zone, Zone.id == wrapped.zone_id)
        .order_by(wrapped.ts.desc(), wrapped.id)
    )
    return [{"id": str(e.id), "ts": iso(e.ts), "event_type": e.event_type, "severity": e.severity, "actor_type": e.actor_type, "actor": username,
             "source_ip": e.source_ip, "device_en": d_en or d_km, "device_km": d_km or d_en, "zone_en": z_en or z_km, "zone_km": z_km or z_en,
             "result": e.result, "details": e.details} for e, username, d_en, d_km, z_en, z_km in rows]


@router.get("/event-logs")
async def event_logs(filters: LogFilter = Depends(), page: Page = Depends(), _: Current = Admin, db: AsyncSession = Depends(get_db)):
    stmt = filters.apply(select(EventLog)).order_by(EventLog.ts.desc(), EventLog.id)
    _rows, total = await page.run(db, stmt)
    return page.wrap(await _log_rows(db, stmt.offset((page.page - 1) * page.page_size).limit(page.page_size)), total)


def csv_safe(value: Any) -> str:
    """Text starting with = + - @ would run as a formula in a spreadsheet."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/event-logs/export")
async def export_logs(filters: LogFilter = Depends(), current: Current = Admin, db: AsyncSession = Depends(get_db)):
    """CSV in UTF-8 with BOM, so Excel shows Khmer names correctly (FR-ADMIN-08)."""
    rows = await _log_rows(db, filters.apply(select(EventLog)).order_by(EventLog.ts.desc(), EventLog.id).limit(50000))
    out = io.StringIO()
    writer = csv.writer(out)
    columns = ["ts", "event_type", "severity", "actor_type", "actor", "source_ip", "zone_en", "zone_km", "device_en", "device_km", "result", "details"]
    writer.writerow(columns)
    writer.writerows([csv_safe(r[c]) for c in columns] for r in rows)
    log_event(db, "audit.exported", current=current, details={"rows": len(rows)})
    await db.commit()
    return Response("﻿" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="shf-audit-{clock.now():%Y%m%d-%H%M}.csv"'})


# ---- system health ----
@router.get("/system/health")
async def health(_: Current = Admin):
    return await system_health()
