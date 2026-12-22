"""Cameras (SRS section 3.10): all roles may watch, admins set them up."""
import asyncio
import base64
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.common import Names, RequiredNames, get_zone, names, zone_out
from app.core.database import get_db
from app.core.deps import Current, require
from app.core.errors import AppError
from app.models import Camera, CameraPhoto, Zone
from app.services.audit import log_event
from app.services.cameras import MAX_CAMERAS, VIEW_SEC, CameraError, Item, cameras, check_address, decrypt, encrypt, photo_path
from app.services.clock import clock, iso

router = APIRouter()
Watch = Depends(require("view"))
Admin = Depends(require("admin"))
PRIVATE = {"Cache-Control": "private, no-store"}


# ---- watching ----
def camera_out(item: Item) -> Dict[str, Any]:
    return {"id": str(item.camera.id), **names(item.camera), "zone": zone_out(item.zone) if item.zone else None, "online": item.online, "reason": item.reason,
            "last_seen_at": iso(item.camera.last_seen_at), "photo_ts": iso(item.photo_ts), "two_streams": bool(item.camera.address_small)}


def get_item(camera_id: uuid.UUID) -> Item:
    item = cameras.items.get(camera_id)
    if item is None:
        raise AppError("not_found")
    return item


@router.get("/cameras")
async def list_cameras(zone_id: Optional[uuid.UUID] = None, _: Current = Watch):
    return [camera_out(i) for i in cameras.items.values() if zone_id is None or i.camera.zone_id == zone_id]


@router.get("/cameras/{camera_id}/photo")
async def still_photo(camera_id: uuid.UUID, _: Current = Watch):
    item = get_item(camera_id)
    if item.photo is None:
        raise AppError("not_found")
    return Response(item.photo, media_type="image/jpeg", headers={**PRIVATE, "X-Photo-Time": iso(item.photo_ts)})


class LiveIn(BaseModel):
    large: bool = False


@router.post("/cameras/{camera_id}/live")
async def start_live(camera_id: uuid.UUID, body: LiveIn = LiveIn(), current: Current = Watch, db: AsyncSession = Depends(get_db)):
    """A ticket for /camera-live, valid once and for 30 s. Changing between the small and the large picture is one view (FR-CAM-13)."""
    item = get_item(camera_id)
    ticket, continued = cameras.open(item, current.user.id, current.family, body.large)
    if not continued:
        log_event(db, "camera.viewed", current=current, zone_id=item.camera.zone_id, details={"camera_id": str(camera_id), **names(item.camera)})
        await db.commit()
    return {"ticket": ticket, "seconds": VIEW_SEC}


@router.get("/camera-photos/{photo_id}")
async def alert_photo(photo_id: uuid.UUID, _: Current = Watch, db: AsyncSession = Depends(get_db)):
    photo = await db.get(CameraPhoto, photo_id)
    if photo is None:
        raise AppError("not_found")
    try:
        data = await asyncio.to_thread(photo_path(photo.file).read_bytes)
    except OSError:
        raise AppError("not_found")
    return Response(data, media_type="image/jpeg", headers=PRIVATE)


# ---- setting up ----
class Connection(BaseModel):
    address: str = Field(max_length=300)
    address_small: Optional[str] = Field(None, max_length=300)
    username: str = Field("", max_length=64)
    password: Optional[str] = Field(None, max_length=128)

    @field_validator("address", "address_small", "username")
    @classmethod
    def _trim(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value else value


class CameraIn(RequiredNames, Connection):
    zone_id: Optional[uuid.UUID] = None
    alert_photos: bool = True
    telegram_photos: bool = True
    sort_order: Optional[int] = Field(None, ge=0, le=999)
    is_enabled: bool = True


class CameraPatch(Names):
    """A field that is left out stays as it is."""

    address: Optional[str] = Field(None, max_length=300)
    address_small: Optional[str] = Field(None, max_length=300)
    username: Optional[str] = Field(None, max_length=64)
    password: Optional[str] = Field(None, max_length=128)
    zone_id: Optional[uuid.UUID] = None
    alert_photos: Optional[bool] = None
    telegram_photos: Optional[bool] = None
    sort_order: Optional[int] = Field(None, ge=0, le=999)
    is_enabled: Optional[bool] = None

    @field_validator("address", "address_small", "username")
    @classmethod
    def _trim(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value else value


class TestIn(Connection):
    camera_id: Optional[uuid.UUID] = None  # use the saved password of this camera when none is given


async def get_camera(db: AsyncSession, camera_id: uuid.UUID) -> Camera:
    camera = await db.get(Camera, camera_id)
    if camera is None or camera.removed_at:
        raise AppError("not_found")
    return camera


def check_addresses(address: str, small: Optional[str]) -> str:
    """Both streams are on the same camera. Returns its host."""
    host = check_address(address)
    if small and check_address(small) != host:
        raise AppError("camera_address")
    return host


def same_host(camera: Camera, host: str) -> bool:
    """A saved password never goes to another device."""
    try:
        return check_address(camera.address) == host
    except AppError:
        return False


def admin_out(camera: Camera, zone: Optional[Zone]) -> Dict[str, Any]:
    """Never the password, only whether one is saved (NFR-SEC-16)."""
    item = cameras.items.get(camera.id)
    return {"id": str(camera.id), **names(camera), "raw_name_en": camera.name_en, "raw_name_km": camera.name_km, "zone": zone_out(zone) if zone else None,
            "address": camera.address, "address_small": camera.address_small, "username": camera.username, "has_password": bool(camera.password_encrypted),
            "alert_photos": camera.alert_photos, "telegram_photos": camera.telegram_photos, "sort_order": camera.sort_order, "is_enabled": camera.is_enabled,
            "last_seen_at": iso(camera.last_seen_at), "online": item.online if item else None, "reason": item.reason if item else None}


def record(db: AsyncSession, event: str, current: Current, camera: Camera, **details: Any) -> None:
    """Never an address: some cameras carry secrets in it (FR-CAM-13)."""
    log_event(db, event, current=current, zone_id=camera.zone_id, details={"camera_id": str(camera.id), **names(camera), **details})


@router.get("/admin/cameras")
async def all_cameras(_: Current = Admin, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Camera, Zone).outerjoin(Zone, Zone.id == Camera.zone_id).where(Camera.removed_at.is_(None))
                             .order_by(Camera.sort_order, Camera.created_at))).all()
    return {"items": [admin_out(c, z) for c, z in rows], "limit": MAX_CAMERAS, "service": await cameras.service.alive()}


@router.post("/admin/cameras", status_code=201)
async def add_camera(body: CameraIn, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    check_addresses(body.address, body.address_small)
    zone = await get_zone(db, body.zone_id) if body.zone_id else None
    count, last = (await db.execute(select(func.count(), func.max(Camera.sort_order)).where(Camera.removed_at.is_(None)))).one()
    if count >= MAX_CAMERAS:
        raise AppError("camera_limit")
    camera = Camera(id=uuid.uuid4(), **body.model_dump(exclude={"password"}), password_encrypted=encrypt(body.password or ""))
    camera.address_small = body.address_small or None
    if body.sort_order is None:
        camera.sort_order = min((last or 0) + 1, 999)
    db.add(camera)
    record(db, "camera.created", current, camera)
    await db.commit()
    await cameras.changed(camera.id)
    return admin_out(camera, zone)


@router.patch("/admin/cameras/{camera_id}")
async def change_camera(camera_id: uuid.UUID, body: CameraPatch, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    camera = await get_camera(db, camera_id)
    given = body.model_dump(exclude_unset=True)
    password = given.pop("password", None)
    empty = {"zone_id", "address_small", "name_en", "name_km"}  # these may become empty
    given = {k: (v or None) if k in empty else v for k, v in given.items() if v is not None or k in empty}
    if given.get("zone_id"):
        await get_zone(db, given["zone_id"])
    if "address" in given or "address_small" in given:
        host = check_addresses(given.get("address", camera.address), given.get("address_small", camera.address_small))
        if camera.password_encrypted and password is None and not same_host(camera, host):
            raise AppError("camera_password_again")
    changes = {k: v for k, v in given.items() if getattr(camera, k) != v}
    for name, value in changes.items():
        setattr(camera, name, value)
    if not camera.name_en and not camera.name_km:
        raise AppError("validation_error", {"name_en": "Give a name in English or Khmer"})
    if password is not None:
        camera.password_encrypted = encrypt(password)
        changes["password"] = None  # only the name of the field is recorded
    if "is_enabled" in changes:
        record(db, "camera.enabled" if camera.is_enabled else "camera.disabled", current, camera)
    if fields := sorted(set(changes) - {"is_enabled"}):
        record(db, "camera.changed", current, camera, fields=fields)
    await db.commit()
    if changes:
        await cameras.changed(camera.id)
    return admin_out(camera, await db.get(Zone, camera.zone_id) if camera.zone_id else None)


@router.delete("/admin/cameras/{camera_id}", status_code=204)
async def remove_camera(camera_id: uuid.UUID, current: Current = Admin, db: AsyncSession = Depends(get_db)):
    """The name stays for the photos of earlier alerts; the address and the sign-in are deleted."""
    camera = await get_camera(db, camera_id)
    camera.removed_at, camera.is_enabled = clock.now(), False
    camera.address, camera.address_small, camera.username, camera.password_encrypted = "", None, "", None
    record(db, "camera.removed", current, camera)
    await db.commit()
    await cameras.changed(camera.id)


@router.post("/admin/cameras/test")
async def test_camera(body: TestIn, _: Current = Admin, db: AsyncSession = Depends(get_db)):
    """A photo, or the reason why there is none (FR-CAM-02)."""
    host, password = check_addresses(body.address, body.address_small), body.password
    if password is None and body.camera_id:
        camera = await get_camera(db, body.camera_id)
        if camera.password_encrypted and not same_host(camera, host):
            raise AppError("camera_password_again")
        password = decrypt(camera.password_encrypted)
    try:
        photo = await cameras.test(body.address, body.address_small or None, body.username, password or "")
    except CameraError as exc:
        if exc.reason == "service":
            raise AppError("camera_service_down")
        return {"ok": False, "reason": exc.reason, "photo": None}
    return {"ok": True, "reason": None, "photo": "data:image/jpeg;base64," + base64.b64encode(photo).decode()}
