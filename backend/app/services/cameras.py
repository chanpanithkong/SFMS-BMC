"""Cameras (SRS section 3.10): the link to the camera service, checks, still photos, live views and photos with alerts.

A camera is only for looking (C-10): control, readings, schedules and the text of an alert never wait for anything here.
"""
import asyncio
import base64
import contextlib
import hashlib
import ipaddress
import json
import logging
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Coroutine, Dict, List, Optional, Set
from urllib.parse import quote, urlsplit

import httpx
import psutil
import websockets
from cryptography.fernet import Fernet, InvalidToken
from fastapi import WebSocket
from sqlalchemy import delete, func, select, update

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.models import Camera, CameraPhoto, Zone
from app.services.alerts import Active, Subject, engine
from app.services.audit import log_event
from app.services.clock import clock, iso
from app.services.hub import hub

log = logging.getLogger("shf.cameras")

MAX_CAMERAS = 16  # FR-CAM-01
MAX_VIEWS = 8  # NFR-PERF-07
VIEW_SEC = 600  # FR-CAM-06
TICKET_SEC = 30
CHECK_SEC = 50  # with the time of the check itself, a still photo stays under 60 s old (FR-CAM-04, FR-CAM-12)
PHOTO_SEC = 10  # FR-CAM-11
SILENCE_SEC = 12  # the page itself says "not live" after 10 s without frames (FR-CAM-07)
PHOTOS_PER_ALERT = 2  # FR-CAM-09
KEEP_DAYS, KEEP_BYTES = 30, 1024**3
CODECS = "avc1.640029,avc1.64002A,avc1.640033"  # H.264 only, and no sound (FR-CAM-08)
PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
# The range from which Docker takes its networks first
DOCKER = list(ipaddress.summarize_address_range(ipaddress.IPv4Address("172.17.0.0"), ipaddress.IPv4Address("172.31.255.255")))


class CameraError(Exception):
    """reason: unreachable, refused, format, path, no_picture, or service (the camera service itself)"""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def classify(text: str) -> str:
    """The reason behind an error text of the camera service."""
    low = text.lower()
    if "wrong user/pass" in low or "unauthorized" in low or "401" in low:
        return "refused"
    if "codecs not matched" in low:
        return "format"
    if "describe" in low or "404" in low:
        return "path"
    if any(word in low for word in ("dial tcp", "timeout", "refused", "no route", "unreachable", "eof", "reset")):
        return "unreachable"
    return "no_picture"


# ---- addresses and passwords ----
def check_address(address: str) -> str:
    """Only private IPv4 addresses that SHF itself does not use (NFR-SEC-17). Returns the host."""
    cfg = get_settings()
    try:
        url = urlsplit(address)
        port = url.port
    except ValueError:
        raise AppError("camera_address")
    if (url.scheme != "rtsp" or not url.hostname or "@" in url.netloc or port == 0 or not re.fullmatch(r"[!-~]{8,300}", address)
            or any(c in address for c in "#\"'`\\{}$") or re.search(r"(pass(word|wd)?|pwd)=", address, re.I)):
        raise AppError("camera_address")
    if cfg.CAMERA_SIMULATOR and url.netloc == cfg.CAMERA_SIMULATOR:  # tests only (NFR-OPS-13)
        return url.netloc
    try:
        ip = ipaddress.IPv4Address(url.hostname)
    except ValueError:
        raise AppError("camera_address")
    own = {urlsplit(o).hostname for o in cfg.ALLOWED_ORIGINS}
    if not any(ip in net for net in PRIVATE) or any(ip in net for net in [*DOCKER, *own_networks()]) or str(ip) in own:
        raise AppError("camera_address")
    return str(ip)


def own_networks() -> List[ipaddress.IPv4Network]:
    """The Docker networks that this container is part of."""
    return [ipaddress.IPv4Network(f"{item.address}/{item.netmask}", strict=False)
            for items in psutil.net_if_addrs().values() for item in items
            if item.family.name == "AF_INET" and item.netmask and not item.address.startswith("127.")]


def _cipher() -> Fernet:
    key = get_settings().CAMERA_KEY
    if not key:
        raise AppError("camera_key_missing")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))


def encrypt(password: str) -> Optional[str]:
    return _cipher().encrypt(password.encode()).decode() if password else None


def decrypt(value: Optional[str]) -> str:
    """Empty when the key in .env has changed: the camera then refuses the sign-in, and an admin enters the password again."""
    if not value:
        return ""
    try:
        return _cipher().decrypt(value.encode()).decode()
    except (InvalidToken, AppError):
        log.error("a camera password cannot be read: CAMERA_KEY is missing or has changed")
        return ""


def source(address: str, username: str, password: str) -> str:
    """The address for the camera service, with the sign-in, and for the picture only."""
    login = f"{quote(username, safe='')}:{quote(password, safe='')}@" if username else ""
    return address.replace("rtsp://", f"rtsp://{login}", 1) + "#media=video"


# ---- the camera service (go2rtc) ----
class Service:
    def __init__(self) -> None:
        self._http: Optional[httpx.AsyncClient] = None
        self._known: Dict[str, str] = {}

    async def _call(self, method: str, path: str, limit: float = 5, **params: Any) -> httpx.Response:
        if self._http is None:
            self._http = httpx.AsyncClient(base_url=get_settings().CAMERA_SERVICE_URL, trust_env=False)
        try:
            return await self._http.request(method, path, params=params, timeout=httpx.Timeout(limit, connect=3))
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise CameraError("service")
        except httpx.HTTPError:
            raise CameraError("unreachable")

    async def alive(self) -> bool:
        try:
            return (await self._call("GET", "/api", 3)).status_code == 200
        except CameraError:
            return False

    async def ensure(self, name: str, url: str) -> None:
        """Tell the service about a stream. It forgets everything when it restarts."""
        if self._known.get(name) == url and (await self._call("GET", "/api/streams", src=name)).status_code == 200:
            return
        if name in self._known:
            await self.forget(name)
        answer = await self._call("PATCH", "/api/streams", name=name, src=url)
        if answer.status_code != 200:
            raise CameraError("no_picture")
        self._known[name] = url

    async def forget(self, name: str) -> None:
        self._known.pop(name, None)
        with contextlib.suppress(CameraError):
            await self._call("DELETE", "/api/streams", src=name)

    async def probe(self, name: str) -> None:
        """Connect and look for H.264 video."""
        answer = await self._call("GET", "/api/streams", PHOTO_SEC, src=name, video="h264")
        if answer.status_code != 200:
            raise CameraError(classify(answer.text))

    async def frame(self, name: str, width: int) -> bytes:
        answer = await self._call("GET", "/api/frame.jpeg", PHOTO_SEC, src=name, w=width)
        if answer.status_code != 200 or not answer.content.startswith(b"\xff\xd8"):
            await self.probe(name)  # this answer gives no reason, but the next one does
            raise CameraError("no_picture")
        return answer.content

    @contextlib.asynccontextmanager
    async def video(self, name: str):
        """Live video as it comes from the camera: first its format as text, then pieces of MP4."""
        url = get_settings().CAMERA_SERVICE_URL.replace("http", "ws", 1) + f"/api/ws?src={quote(name, safe='')}"
        try:
            link = await websockets.connect(url, max_size=None, compression=None, proxy=None, open_timeout=5, close_timeout=1)
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException):
            raise CameraError("service")
        try:
            await link.send(json.dumps({"type": "mse", "value": CODECS}))
            yield link
        finally:
            await link.close()


# ---- cameras in memory ----
@dataclass(eq=False)
class Item:
    camera: Camera
    zone: Optional[Zone]
    online: Optional[bool] = None  # None: not checked yet
    reason: Optional[str] = None
    good: datetime = field(default_factory=lambda: clock.now())  # it counts as answering until this time
    photo: Optional[bytes] = None
    photo_ts: Optional[datetime] = None

    @property
    def subject(self) -> Subject:
        names = {"device_en": self.camera.name_en or self.camera.name_km, "device_km": self.camera.name_km or self.camera.name_en}
        if self.zone:
            names |= {"zone_en": self.zone.name_en or self.zone.name_km, "zone_km": self.zone.name_km or self.zone.name_en}
        return Subject(None, self.camera.zone_id, names, self.camera.id)


@dataclass(eq=False)
class View:
    """One open live view, or a ticket that was not used yet."""

    camera_id: uuid.UUID
    user_id: uuid.UUID
    family: str
    large: bool
    until: float = 0.0  # of the ticket
    ended: asyncio.Event = field(default_factory=asyncio.Event)
    code: int = 1000


# Why a live view ended. The page has a text for each code.
TIME_OVER, SIGNED_OUT, SWITCHED_OFF, SILENT, REPLACED, FAILED = 4000, 4401, 4404, 4408, 4409, 4502


class Cameras:
    def __init__(self) -> None:
        self.service = Service()
        self.items: Dict[uuid.UUID, Item] = {}
        self.service_up: Optional[bool] = None
        self.tickets: Dict[str, View] = {}
        self.views: Set[View] = set()
        self.tasks: Set[asyncio.Task] = set()
        self._checks = asyncio.Semaphore(2)  # reading a picture needs memory and CPU time
        self._photos = asyncio.Semaphore(2)

    def background(self, job: Coroutine) -> None:
        task = asyncio.create_task(job)
        self.tasks.add(task)
        task.add_done_callback(self._finished)

    def _finished(self, task: asyncio.Task) -> None:
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            log.error("camera task failed", exc_info=task.exception())

    async def reload(self) -> None:
        """Read the cameras that are switched on, and keep what is known about those with the same connection."""
        async with SessionLocal() as db:
            rows = (await db.execute(select(Camera, Zone).outerjoin(Zone, Zone.id == Camera.zone_id)
                                     .where(Camera.removed_at.is_(None), Camera.is_enabled.is_(True)).order_by(Camera.sort_order, Camera.created_at))).all()
        fresh: Dict[uuid.UUID, Item] = {}
        for camera, zone in rows:
            old = self.items.get(camera.id)
            if old and _connection(old.camera) == _connection(camera):
                old.camera, old.zone = camera, zone
                fresh[camera.id] = old
            else:
                fresh[camera.id] = Item(camera, zone)
        self.items = fresh

    async def changed(self, camera_id: uuid.UUID) -> None:
        """After a camera was added, changed, switched off or removed (FR-CAM-01)."""
        before = self.items.get(camera_id)
        await self.reload()
        now = self.items.get(camera_id)
        if now is not before:
            self.end_views(camera_id)
            for size in ("main", "small"):
                await self.service.forget(f"{camera_id}.{size}")
            await engine.drop_device(camera_id)
            if now:
                self.background(self.check(now))
        hub.broadcast("camera.changed", {"id": str(camera_id)})

    async def stream(self, camera: Camera, large: bool) -> str:
        """The name of the stream in the camera service. A camera with one stream uses it for both sizes (FR-CAM-03)."""
        small = not large and bool(camera.address_small)
        name = f"{camera.id}.{'small' if small else 'main'}"
        address = camera.address_small if small and camera.address_small else camera.address
        await self.service.ensure(name, source(address, camera.username, decrypt(camera.password_encrypted)))
        return name

    # ---- checks (FR-CAM-12) ----
    async def run(self) -> None:
        """Check all cameras at a fixed rate, however long one round takes."""
        while True:
            started = time.monotonic()
            try:
                await self.watch()
            except Exception:  # keep the loop alive; the next round tries again
                log.exception("camera check failed")
            await asyncio.sleep(max(5.0, CHECK_SEC - (time.monotonic() - started)))

    async def watch(self) -> None:
        if self.items:
            self.service_up = await self.service.alive()
        else:
            self.service_up = None
        # One alert for the service, not one for each camera behind it
        await engine.condition("camera_offline", self.service_up is False, SERVICE)
        await asyncio.gather(*(self.check(item) for item in list(self.items.values())))
        seen = [(i.camera.id, i.good) for i in self.items.values() if i.online]
        if seen:
            async with SessionLocal() as db:
                for camera_id, ts in seen:
                    await db.execute(update(Camera).where(Camera.id == camera_id).values(last_seen_at=ts))
                await db.commit()

    async def check(self, item: Item) -> None:
        """Take a still photo: it shows that the camera answers, and pages show it first."""
        photo, reason = None, None
        async with self._checks:
            try:
                photo = await asyncio.wait_for(self._picture(item.camera, False), PHOTO_SEC)
            except CameraError as exc:
                reason = exc.reason
            except asyncio.TimeoutError:
                reason = "unreachable"
        if self.items.get(item.camera.id) is not item:
            return  # changed or removed meanwhile
        before = item.online
        item.online, item.reason = photo is not None, reason
        if photo:
            # The time of the picture itself: a camera can need some seconds before its first one
            item.photo_ts = item.camera.last_seen_at = item.good = clock.now()
            item.photo = photo
        if reason == "service":
            item.good = clock.now()  # nothing is known about the camera itself
        else:
            await engine.condition("camera_offline", not item.online, item.subject, since=item.good)
        if before != item.online or photo:
            hub.broadcast("camera.state", {"id": str(item.camera.id), "online": item.online})

    async def _picture(self, camera: Camera, large: bool) -> bytes:
        return await self.service.frame(await self.stream(camera, large), 1280 if large else 640)

    async def test(self, address: str, address_small: Optional[str], username: str, password: str) -> bytes:
        """Try a connection before it is saved (FR-CAM-02)."""

        async def one(url: str, photo: bool) -> bytes:
            name = f"test.{uuid.uuid4().hex}"
            try:
                await self.service.ensure(name, source(url, username, password))
                await self.service.probe(name)
                return await self.service.frame(name, 640) if photo else b""
            finally:
                await self.service.forget(name)

        try:
            both = asyncio.gather(one(address, True), *([one(address_small, False)] if address_small else []))
            return (await asyncio.wait_for(both, PHOTO_SEC - 1))[0]
        except asyncio.TimeoutError:
            raise CameraError("unreachable")

    # ---- live views (FR-CAM-06) ----
    def open(self, item: Item, user_id: uuid.UUID, family: str, large: bool) -> tuple[str, bool]:
        """A ticket for one live view, and whether it continues one that this session has open."""
        now = time.monotonic()
        self.tickets = {k: v for k, v in self.tickets.items() if v.until > now}
        own = [v for v in self._all() if v.camera_id == item.camera.id and v.family == family]
        if len(self._all()) - len(own) >= MAX_VIEWS:
            raise AppError("camera_views_full")
        self._end(own, REPLACED)
        ticket = secrets.token_urlsafe(32)
        self.tickets[ticket] = View(item.camera.id, user_id, family, large, now + TICKET_SEC)
        return ticket, bool(own)

    def _all(self) -> List[View]:
        return [*self.views, *self.tickets.values()]

    def _end(self, chosen: List[View], code: int) -> None:
        for view in chosen:
            view.code = code
            view.ended.set()
            self.views.discard(view)
        self.tickets = {k: v for k, v in self.tickets.items() if v not in chosen}

    def end_views(self, camera_id: uuid.UUID) -> None:
        self._end([v for v in self._all() if v.camera_id == camera_id], SWITCHED_OFF)

    def end_session(self, user_id: uuid.UUID, family: Optional[str]) -> None:
        self._end([v for v in self._all() if v.user_id == user_id and (family is None or v.family == family)], SIGNED_OUT)

    def use(self, ticket: str) -> Optional[View]:
        view = self.tickets.pop(ticket, None)
        if view is None or view.until <= time.monotonic() or view.camera_id not in self.items:
            return None
        self.views.add(view)
        return view

    async def serve(self, ws: WebSocket, view: View) -> None:
        """Pass the video on until one side ends it or the time is over."""
        pump = asyncio.create_task(self._pump(ws, view))
        left, ended = asyncio.create_task(_left(ws)), asyncio.create_task(view.ended.wait())
        tasks = {pump, left, ended}
        code, reason, gone = TIME_OVER, "", False
        try:
            done, _ = await asyncio.wait(tasks, timeout=VIEW_SEC, return_when=asyncio.FIRST_COMPLETED)
            if left in done:
                gone = True
            elif ended in done:
                code = view.code
            elif pump in done:
                error = pump.exception()
                code, reason = (FAILED, error.reason) if isinstance(error, CameraError) else (SILENT, "")
        finally:
            self.views.discard(view)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        if not gone:
            with contextlib.suppress(Exception):
                await ws.close(code, reason)

    async def _pump(self, ws: WebSocket, view: View) -> None:
        name = await self.stream(self.items[view.camera_id].camera, view.large)
        async with self.service.video(name) as link:
            first = json.loads(await asyncio.wait_for(link.recv(), PHOTO_SEC))
            if first.get("type") != "mse":
                raise CameraError(classify(str(first.get("value"))))
            await ws.send_json({"type": "format", "value": first["value"]})
            item = self.items.get(view.camera_id)
            if item and item.online is False:
                self.background(self.check(item))  # it is back: do not wait for the next round
            while True:
                data = await asyncio.wait_for(link.recv(), SILENCE_SEC)
                if isinstance(data, bytes):
                    await asyncio.wait_for(ws.send_bytes(data), SILENCE_SEC)  # a connection that is much too slow ends here

    # ---- photos with alerts (FR-CAM-09 to -11) ----
    def alert_raised(self, active: Active, message: Dict[str, Any]) -> None:
        """Called when an alert starts. Returns at once, so the text never waits for a photo."""
        if active.severity == "info" or active.subject.zone_id is None or active.subject.camera_id:
            return
        chosen = [i for i in self.items.values() if i.camera.zone_id == active.subject.zone_id and i.camera.alert_photos][:PHOTOS_PER_ALERT]
        if chosen:
            self.background(self._take(chosen, active, message))

    async def _take(self, chosen: List[Item], active: Active, message: Dict[str, Any]) -> None:
        photos = await asyncio.gather(*(self._photo(i, active.alert_id) for i in chosen))
        async with SessionLocal() as db:
            db.add_all([p for p in photos if p])
            log_event(db, "alert.photos", ref_id=active.alert_id, zone_id=active.subject.zone_id, result="ok" if all(photos) else "missing",
                      details={"cameras": [{"camera_id": str(i.camera.id), **_names(i.camera), "photo_id": str(p.id) if p else None}
                                           for i, p in zip(chosen, photos)]})
            await db.commit()
        hub.broadcast("alert.photos", {"alert_id": str(active.alert_id)})
        for item, photo in zip(chosen, photos):
            if photo and item.camera.telegram_photos and active.sent:  # without a text there is no photo either
                await engine.send({**message, "kind": "photo", "ts": iso(photo.ts), "file": photo.file, "camera": _names(item.camera)}, "deliver_photo")
        await self.prune()

    async def _photo(self, item: Item, alert_id: uuid.UUID) -> Optional[CameraPhoto]:
        try:
            async with self._photos:  # never more than two at a time, so this does not wait for other cameras of the alert
                data = await asyncio.wait_for(self._picture(item.camera, True), PHOTO_SEC)
            photo = CameraPhoto(id=uuid.uuid4(), camera_id=item.camera.id, alert_id=alert_id, ts=clock.now(), size=len(data))
            photo.file = f"{photo.id}.jpg"
            await asyncio.to_thread(photo_path(photo.file).write_bytes, data)
            return photo
        except (CameraError, asyncio.TimeoutError, OSError) as exc:
            log.warning("no photo for an alert: %s", getattr(exc, "reason", type(exc).__name__))
            return None

    async def prune(self) -> int:
        """Keep photos for 30 days and at most 1 GB; the oldest go first (section 6.3)."""
        limit = clock.now() - timedelta(days=KEEP_DAYS)
        async with SessionLocal() as db:
            size = await db.scalar(select(func.coalesce(func.sum(CameraPhoto.size), 0)))
            stmt = select(CameraPhoto).order_by(CameraPhoto.ts)
            old = []
            for photo in await db.scalars(stmt if size > KEEP_BYTES else stmt.where(CameraPhoto.ts < limit)):
                if photo.ts >= limit and size <= KEEP_BYTES:
                    break
                old.append(photo)
                size -= photo.size
            for photo in old:
                await asyncio.to_thread(photo_path(photo.file).unlink, missing_ok=True)
            if old:
                await db.execute(delete(CameraPhoto).where(CameraPhoto.id.in_([p.id for p in old])))
                await db.commit()
        return len(old)


async def _left(ws: WebSocket) -> None:
    """Ends when the browser closes the view."""
    with contextlib.suppress(Exception):
        while (await ws.receive())["type"] != "websocket.disconnect":
            pass


def _connection(camera: Camera) -> tuple:
    return camera.address, camera.address_small, camera.username, camera.password_encrypted


def _names(camera: Camera) -> Dict[str, Optional[str]]:
    return {"name_en": camera.name_en or camera.name_km, "name_km": camera.name_km or camera.name_en}


def photo_path(file: str) -> Path:
    return Path(get_settings().PHOTO_DIR) / file


SERVICE = Subject(None, None, {"device_en": "Camera service", "device_km": "សេវាកាមេរ៉ា"}, uuid.UUID(int=0))
cameras = Cameras()
engine.on_raised = lambda active, message: cameras.alert_raised(active, message)
hub.closers.append(lambda user_id, family: cameras.end_session(user_id, family))
