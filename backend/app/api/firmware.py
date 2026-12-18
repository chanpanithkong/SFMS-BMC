"""New firmware for nodes over the local network (FR-ADMIN-13).

The server only stores and passes on the file. Each node checks the signature, its own type and the version, so a
broken server cannot install anything else. The signing key is not on this server.
"""
import hashlib
import re
import secrets
import uuid
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.api.common import get_node
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.core.redis import get_redis
from app.models import Firmware
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.commands import send_command
from app.services.runtime import runtime

router = APIRouter()
Admin = Depends(require("admin"))
PROJECTS = {"sfms-hydro-node": "hydroponic_node", "sfms-house-node": "house_node", "sfms-poultry-node": "poultry_node", "sfms-irrigation-node": "irrigation_node"}
MAX_IMAGE = 0x1D0000  # firmware/partitions.csv
LINK_SEC = 600


def version_of(text: str) -> Optional[Tuple[int, ...]]:
    return tuple(int(n) for n in text.split(".")) if re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,3}", text) else None


def read_image(data: bytes) -> Tuple[str, str]:
    """Type of node and version from the description that ESP-IDF writes into each image."""
    def text(start: int) -> str:
        return data[start:start + 32].split(b"\0")[0].decode("ascii", "replace")

    kind, version = PROJECTS.get(text(80)), text(48)
    # A signed image ends with the signature: 4 bytes of version 0 and 64 bytes
    if len(data) < 1024 or data[0] != 0xE9 or data[32:36] != b"\x32\x54\xcd\xab" or data[-68:-64] != b"\0\0\0\0" or not kind or not version_of(version):
        raise AppError("firmware_invalid")
    return kind, version


def firmware_out(item: Firmware) -> Dict[str, Any]:
    return {"node_type": item.node_type, "version": item.version, "size": item.size, "sha256": item.sha256, "uploaded_at": iso(item.uploaded_at)}


@router.get("/admin/firmware")
async def list_firmware(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    return [firmware_out(f) for f in await db.scalars(select(Firmware).order_by(Firmware.node_type))]


@router.post("/admin/firmware", status_code=201)
async def upload(request: Request, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    """The file is the request body. It takes the place of the stored file for the same type of node."""
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MAX_IMAGE:
            raise AppError("firmware_invalid")
    image = bytes(data)
    kind, version = read_image(image)
    item = Firmware(node_type=kind, version=version, size=len(image), sha256=hashlib.sha256(image).hexdigest(), data=image, uploaded_at=clock.now())
    item = await db.merge(item)
    log_event(db, "firmware.uploaded", current=current, details={"node_type": kind, "version": version, "sha256": item.sha256})
    await db.commit()
    return firmware_out(item)


@router.delete("/admin/firmware/{node_type}", status_code=204)
async def remove(node_type: str, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    item = await db.get(Firmware, node_type)
    if item is None:
        raise AppError("not_found")
    await db.delete(item)
    log_event(db, "firmware.removed", current=current, details={"node_type": node_type, "version": item.version})
    await db.commit()


@router.post("/admin/devices/{device_id}/firmware")
async def install(device_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    node = await get_node(db, device_id)
    item, live = await db.get(Firmware, node.type), runtime.by_id(node.id)
    if item is None:
        raise AppError("not_found")
    if live is None:
        raise AppError("device_offline")
    running = version_of(live.heartbeat.get("firmware", ""))
    if running and version_of(item.version) <= running:
        raise AppError("older_version")
    token = secrets.token_urlsafe(24)
    await get_redis().set(f"firmware:{token}", node.type, ex=LINK_SEC)
    return await send_command(db, current, live, "node", "update", {"version": item.version, "size": item.size, "port": get_settings().HTTP_PORT, "path": f"/api/node-firmware/{token}"})


@router.get("/node-firmware/{token}")
async def send_image(token: str, db: AsyncSession = Depends(get_db)):
    """For the node, which has no sign-in. The link is random and works for 10 minutes."""
    kind = await get_redis().get(f"firmware:{token}")
    item = await db.get(Firmware, kind, options=[undefer(Firmware.data)]) if kind else None
    if item is None:
        raise AppError("not_found")
    return Response(item.data, media_type="application/octet-stream", headers={"Cache-Control": "no-store"})
