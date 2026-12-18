"""Send a command and wait for the node's own answer (FR-HOUSE-03). Commands are never queued."""
import asyncio
import logging
import time
import uuid
from datetime import timedelta
from typing import Any, Dict, NamedTuple, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.deps import Current
from app.core.errors import AppError
from app.models import Device, Zone
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.farm import house_config, load_poultry, output_key
from app.services.hub import hub
from app.services.hydro import load_settings
from app.services.irrigation import irrigation_config
from app.services.mqtt import envelope, link
from app.services.runtime import Node, runtime

log = logging.getLogger("shf.commands")


class Outcome(NamedTuple):
    cmd_id: str
    reason: Optional[str]  # None when the node confirmed the command
    data: Dict[str, Any]


async def transmit(node: Node, channel: str, action: str, params: Dict[str, Any]) -> Outcome:
    """Send one command and wait for the answer. Writes nothing to the database."""
    cmd_id, started = uuid.uuid4().hex, time.perf_counter()
    reason, data = None, {}
    if not node.online or not runtime.broker_connected:
        reason = "device_offline"
    else:
        key = f"{node.uid}:{cmd_id}"
        future = runtime.acks[key] = asyncio.get_running_loop().create_future()
        now = clock.now()
        try:
            await link.publish(
                f"shf/v1/{node.uid}/cmd",
                {"v": 1, "cmd_id": cmd_id, "issued_at": iso(now), "expires_at": iso(now + timedelta(seconds=10)),
                 "channel": channel, "action": action, "params": params},
            )
            ack = await asyncio.wait_for(future, get_settings().COMMAND_TIMEOUT_SEC)
            data = ack.data
            if ack.result == "rejected":
                reason = ack.reason or "rejected"
        except asyncio.TimeoutError:
            reason = "timeout"
        except AppError as exc:
            reason = exc.code
        finally:
            runtime.acks.pop(key, None)
    log.info("command finished", extra={"cmd_id": cmd_id, "uid": node.uid, "result": reason or "ok",
                                        "ms": round((time.perf_counter() - started) * 1000)})
    result = "ok" if reason is None else reason if reason in ("device_offline", "timeout", "broker_unavailable") else "rejected"
    hub.broadcast("command.result", {"cmd_id": cmd_id, "result": result, "reason": reason})
    return Outcome(cmd_id, reason, data)


def log_command(db: AsyncSession, current: Current, node: Node, outcome: Outcome, channel: str, action: str, params: Dict[str, Any],
                part_id: Optional[uuid.UUID] = None) -> None:
    log_event(db, "command", current=current, device_id=part_id or node.id, zone_id=node.zone_id, result=outcome.reason or "ok",
              details={"cmd_id": outcome.cmd_id, "channel": channel, "action": action, "params": params})


async def send_command(db: AsyncSession, current: Current, node: Node, channel: str, action: str, params: Dict[str, Any],
                       part_id: Optional[uuid.UUID] = None) -> Dict[str, Any]:
    outcome = await transmit(node, channel, action, params)
    log_command(db, current, node, outcome, channel, action, params, part_id)
    await db.commit()
    if outcome.reason:
        raise AppError(outcome.reason, {"cmd_id": outcome.cmd_id})
    return {"cmd_id": outcome.cmd_id, "result": "ok", "data": outcome.data}


async def publish_config(db: AsyncSession, node_id: uuid.UUID) -> bool:
    """Publish the retained configuration. Returns False when it has to wait for the broker."""
    row = (await db.execute(select(Device, Zone).join(Zone, Zone.id == Device.zone_id).where(Device.id == node_id))).first()
    if row is None:
        return False
    node, zone = row
    parts = list(await db.scalars(select(Device).where(Device.parent_id == node.id, Device.removed_at.is_(None))))
    body = envelope(version=node.config_version, type=node.type, channels={output_key(p): p.channel for p in parts if p.is_enabled})
    if node.type == "hydroponic_node":
        body["hydro"] = {**load_settings(zone.settings).model_dump(),
                         "ph_reset": node.config.get("ph_reset", 0), "ec_reset": node.config.get("ec_reset", 0),
                         "topup_reset": node.config.get("topup_reset", 0)}
    elif node.type == "poultry_node":
        body["poultry"] = load_poultry(zone.settings).model_dump(mode="json")
    elif node.type == "irrigation_node":
        body["irrigation"] = irrigation_config(zone, parts, output_key)
    else:
        body["house"] = house_config(parts)
    try:
        await link.publish(f"shf/v1/{node.device_uid}/config", body, retain=True)
        return True
    except AppError:
        return False  # sent again at the next broker connection


async def publish_all_configs() -> None:
    async with SessionLocal() as db:
        for node in list(runtime.nodes.values()):
            await publish_config(db, node.id)
