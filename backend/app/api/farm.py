"""Control of house and poultry outputs (FR-HOUSE, FR-POULTRY)."""
import asyncio
import secrets
import uuid
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.common import Page, event_page, get_zone, names, poultry_out
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.core.redis import get_redis
from app.models import Device, Zone
from app.services.audit import log_event
from app.services.commands import log_command, publish_config, send_command, transmit
from app.services.farm import CONTROLS, DEFAULT_OVERRIDE_SEC, DEFAULT_RUNTIME_SEC, OVERRIDE_SEC, TIMER_SEC, PoultrySettings, load_poultry, output_key
from app.services.runtime import Node, runtime
from app.services.schedules import settle

router = APIRouter()
CONFIRM_SEC = 30


async def get_output(db: AsyncSession, device_id: uuid.UUID) -> Tuple[Device, Device]:
    """(output, its node). Hydroponic pumps are refused: their node controls them (section 3.4)."""
    part = await db.get(Device, device_id)
    if part is None or part.removed_at or part.parent_id is None:
        raise AppError("not_found")
    node = await db.get(Device, part.parent_id)
    if part.type not in CONTROLS.get(node.type, set()):
        raise AppError("validation_error", {"device_id": "This device cannot be switched"})
    return part, node


def check_action(part: Device, node_type: str, action: str, duration: Optional[int]) -> Optional[int]:
    """Check the action and duration for this output, and return the duration to send."""
    if node_type == "irrigation_node":  # a bed: always with a duration, which the node ends by itself (FR-IRR-40, FR-IRR-41)
        if action == "off":
            return None
        if action != "on" or duration is None or not 60 <= duration <= 3600:
            raise AppError("validation_error", {"duration_sec": "A bed runs for 60 to 3600 s"})
        return duration
    poultry = node_type == "poultry_node"
    if action == "auto" and not poultry:
        raise AppError("validation_error", {"action": "auto is only for the poultry coop"})
    if action == "auto" or (action == "off" and not poultry):
        return None
    if poultry:
        (low, high), duration = OVERRIDE_SEC, duration or DEFAULT_OVERRIDE_SEC
    else:
        low, high = (60, part.max_runtime_sec or DEFAULT_RUNTIME_SEC) if part.safety_class == "high_power" else TIMER_SEC
    if duration is not None and not low <= duration <= high:
        raise AppError("validation_error", {"duration_sec": f"{low} to {high}"})
    return duration


def live_node(part: Device) -> Node:
    node = runtime.by_id(part.parent_id)
    if node is None or not part.is_enabled:
        raise AppError("device_offline")
    return node


class CommandIn(BaseModel):
    action: Literal["on", "off", "auto"]
    duration_sec: Optional[int] = Field(None, ge=1)
    token: Optional[str] = Field(None, max_length=64, description="From /confirm; needed to switch a high-power device ON")


@router.post("/devices/{device_id}/confirm")
async def confirm(device_id: uuid.UUID, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    """A single-use token for switching one high-power device ON (FR-HOUSE-08)."""
    part, _ = await get_output(db, device_id)
    if part.safety_class != "high_power":
        raise AppError("validation_error", {"device_id": "Only high-power devices need a confirmation"})
    token = secrets.token_urlsafe(24)
    await get_redis().set(f"confirm:{token}", f"{current.user.id}:{part.id}", ex=CONFIRM_SEC)
    return {"token": token, "expires_in": CONFIRM_SEC, **names(part), "max_runtime_sec": part.max_runtime_sec or DEFAULT_RUNTIME_SEC}


@router.post("/devices/{device_id}/commands")
async def command(device_id: uuid.UUID, body: CommandIn, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    part, node = await get_output(db, device_id)
    duration = check_action(part, node.type, body.action, body.duration_sec)
    live = live_node(part)
    if part.safety_class == "high_power" and body.action == "on":
        used = await get_redis().getdel(f"confirm:{body.token}") if body.token else None
        if used != f"{current.user.id}:{part.id}":
            raise AppError("confirmation_required")
    result = await send_command(db, current, live, output_key(part), body.action, {"duration_sec": duration} if duration else {}, part.id)
    await settle(part.id)
    return result


@router.post("/zones/{zone_id}/all-off")
async def all_off(zone_id: uuid.UUID, current: Current = Depends(require("control")), db: AsyncSession = Depends(get_db)):
    """Switch OFF all lamps and fans of a house zone and say which ones failed (FR-HOUSE-13)."""
    await get_zone(db, zone_id, "house")
    parts: List[Device] = list(await db.scalars(
        select(Device).where(Device.zone_id == zone_id, Device.parent_id.is_not(None), Device.removed_at.is_(None), Device.is_enabled.is_(True),
                             Device.type.in_(["lamp", "fan"])).order_by(Device.created_at)))
    pairs = [(p, n) for p in parts if (n := runtime.by_id(p.parent_id))]
    outcomes = await asyncio.gather(*(transmit(n, output_key(p), "off", {}) for p, n in pairs))
    for (part, node), outcome in zip(pairs, outcomes):
        log_command(db, current, node, outcome, output_key(part), "off", {}, part.id)
    await db.commit()
    results = [{"device_id": str(p.id), **names(p), "result": o.reason or "ok"} for (p, _), o in zip(pairs, outcomes)]
    return {"results": results, "failed": [r for r in results if r["result"] != "ok"]}


# ---- poultry ----
async def _coop(db: AsyncSession, zone_id: uuid.UUID) -> Tuple[Zone, Optional[Device], List[Device]]:
    zone = await get_zone(db, zone_id, "poultry")
    rows = list(await db.scalars(select(Device).where(Device.zone_id == zone.id, Device.removed_at.is_(None)).order_by(Device.created_at)))
    return zone, next((d for d in rows if d.parent_id is None), None), rows


@router.get("/poultry/zones/{zone_id}")
async def poultry_zone(zone_id: uuid.UUID, _: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    return poultry_out(*await _coop(db, zone_id))


@router.get("/poultry/zones/{zone_id}/events")
async def poultry_events(zone_id: uuid.UUID, page: Page = Depends(), _: Current = Depends(require("view")), db: AsyncSession = Depends(get_db)):
    await get_zone(db, zone_id, "poultry")
    return await event_page(db, zone_id, "poultry", page)


@router.patch("/poultry/zones/{zone_id}/settings")
async def poultry_settings(zone_id: uuid.UUID, body: Dict[str, Any], current: Current = Depends(require("settings")), db: AsyncSession = Depends(get_db)):
    zone, node, rows = await _coop(db, zone_id)
    before = load_poultry(zone.settings).model_dump(mode="json")
    after = PoultrySettings(**{**before, **body}).model_dump(mode="json")
    changes = {k: {"from": before[k], "to": v} for k, v in after.items() if v != before[k]}
    if changes:
        zone.settings = after
        if node:
            node.config_version += 1
        log_event(db, "poultry.settings_changed", current=current, zone_id=zone.id, device_id=node.id if node else None, details={"changes": changes})
        await db.commit()
        await runtime.reload()
        if node:
            await publish_config(db, node.id)
    return poultry_out(zone, node, rows)
