"""Cameras (SRS section 3.10) with a stand-in for the camera service."""
import asyncio
import contextlib
import json
import uuid
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from arq import Retry
from sqlalchemy import select, update

from app import worker
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.redis import get_redis
from app.models import Camera, CameraPhoto, EventLog, User
from app.services import cameras as module
from app.services.alerts import Subject, engine
from app.services.cameras import CameraError, cameras, check_address, classify, decrypt, encrypt, photo_path, source
from app.services.clock import clock, iso
from app.services.hub import hub
from tests.conftest import login
from tests.test_admin_worker import Jobs

JPEG = b"\xff\xd8picture"
ADDRESS = "rtsp://192.168.1.50:554/main"
SECRET = "Barn:door/@42"


class FakeService:
    def __init__(self):
        self.streams, self.fail, self.up, self.delay = {}, {}, True, 0.0
        self.log, self.pieces = [], asyncio.Queue()

    def _url(self, name):
        if not self.up:
            raise CameraError("service")
        url = self.streams[name]
        for part, reason in self.fail.items():
            if part in url:
                raise CameraError(reason)
        return url

    async def alive(self):
        return self.up

    async def ensure(self, name, url):
        if not self.up:
            raise CameraError("service")
        self.streams[name] = url

    async def forget(self, name):
        self.streams.pop(name, None)

    async def probe(self, name):
        self._url(name)

    async def frame(self, name, width):
        url = self._url(name)
        self.log.append((url, width))
        if self.delay:
            await asyncio.sleep(self.delay)
        return JPEG

    @contextlib.asynccontextmanager
    async def video(self, name):
        self._url(name)
        yield SimpleNamespace(recv=self.pieces.get)


class FakeSocket:
    def __init__(self):
        self.sent, self.closed, self.gone = [], None, asyncio.Event()

    async def send_json(self, data):
        self.sent.append(data)

    async def send_bytes(self, data):
        self.sent.append(data)

    async def receive(self):
        await self.gone.wait()
        return {"type": "websocket.disconnect"}

    async def close(self, code, reason=""):
        self.closed = (code, reason)


@pytest_asyncio.fixture
async def service(env):
    cameras.service = FakeService()
    yield cameras.service
    await settle()


async def settle():
    while cameras.tasks:
        await asyncio.gather(*list(cameras.tasks), return_exceptions=True)


async def add(client, admin, number=50, **fields):
    body = {"name_en": f"Camera {number}", "address": f"rtsp://192.168.1.{number}:554/main", "username": "shf", "password": SECRET, **fields}
    answer = await client.post("/api/admin/cameras", headers=admin, json=body)
    await settle()
    assert answer.status_code == 201, answer.text
    return answer.json()


async def events(kind):
    async with SessionLocal() as db:
        return list(await db.scalars(select(EventLog).where(EventLog.event_type == kind).order_by(EventLog.ts)))


# ---- addresses, passwords and reasons ----
@pytest.mark.parametrize("address", [
    "rtsp://localhost:554/x", "rtsp://camera-service:1984/x", "rtsp://8.8.8.8/x", "rtsp://127.0.0.1/x", "rtsp://169.254.1.1/x", "rtsp://172.18.0.5/x",
    "rtsp://0.0.0.0/x", "http://192.168.1.5/x", "exec:id", "ffmpeg:rtsp://192.168.1.5/x", "rtsp://admin:pw@192.168.1.5/x", "rtsp://192.168.1.5/x#audio=aac",
    "rtsp://192.168.1.5/x y", "rtsp://192.168.1.5/user=a&password=b", "rtsp://192.168.1.5:99999/x", "rtsp://3232235781/x", "rtsp://[::1]/x", "rtsp:///x", "",
    "rtsp://camera-simulator:8554/main",
])
def test_addresses_that_are_refused(address):
    with pytest.raises(AppError) as caught:
        check_address(address)
    assert caught.value.code == "camera_address" and caught.value.status == 422


def test_addresses_that_are_accepted(monkeypatch):
    for host in ("192.168.1.50", "10.4.0.9", "172.16.3.3"):
        assert check_address(f"rtsp://{host}:554/Streaming/Channels/101?transport=tcp") == host
    monkeypatch.setattr(get_settings(), "ALLOWED_ORIGINS", ["https://192.168.1.10:8443"])
    with pytest.raises(AppError):
        check_address("rtsp://192.168.1.10/x")  # the server itself
    monkeypatch.setattr(module, "own_networks", lambda: [module.ipaddress.ip_network("192.168.112.0/20")])
    with pytest.raises(AppError):
        check_address("rtsp://192.168.113.7/x")  # a Docker network of SHF
    monkeypatch.setattr(get_settings(), "CAMERA_SIMULATOR", "camera-simulator:8554")
    assert check_address("rtsp://camera-simulator:8554/main")
    with pytest.raises(AppError):
        check_address("rtsp://camera-simulator:9/main")


def test_passwords_are_encrypted_and_kept_safe_in_the_address(monkeypatch):
    saved = encrypt(SECRET)
    assert SECRET not in saved and decrypt(saved) == SECRET and encrypt("") is None and decrypt(None) == ""
    assert source(ADDRESS, "a b", SECRET) == "rtsp://a%20b:Barn%3Adoor%2F%4042@192.168.1.50:554/main#media=video"
    assert source(ADDRESS, "", "") == ADDRESS + "#media=video"
    monkeypatch.setattr(get_settings(), "CAMERA_KEY", "z" * 40)
    assert decrypt(saved) == ""
    monkeypatch.setattr(get_settings(), "CAMERA_KEY", "")
    with pytest.raises(AppError):
        encrypt("x")


def test_reasons_of_the_camera_service():
    """The texts are those of go2rtc 1.11.0."""
    for text, reason in {
        "streams: wrong user/pass": "refused", "streams: codecs not matched: video:H265 => video:H264": "format",
        "streams: dial tcp 192.168.1.9:554: i/o timeout": "unreachable", "mse: streams: dial tcp 192.168.1.9:9: connect: connection refused": "unreachable",
        "streams: wrong response on DESCRIBE": "path", "something else": "no_picture",
    }.items():
        assert classify(text) == reason


# ---- setting up ----
async def test_camera_is_added_and_watched_by_all_roles(client, admin, user, viewer, service):
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "Coop", "type": "poultry"})).json()["id"]
    made = await add(client, admin, zone_id=zone, address_small="rtsp://192.168.1.50:554/small")
    assert made["has_password"] and SECRET not in json.dumps(made) and "password" not in {k for k in made if k != "has_password"}
    async with SessionLocal() as db:
        row = await db.get(Camera, uuid.UUID(made["id"]))
        assert SECRET not in row.password_encrypted
    for role in (admin, user, viewer):
        shown = (await client.get("/api/cameras", headers=role)).json()
        assert [(c["name_km"], c["online"], c["zone"]["id"], c["two_streams"]) for c in shown] == [("Camera 50", True, zone, True)]
        assert "192.168" not in json.dumps(shown)
        photo = await client.get(f"/api/cameras/{made['id']}/photo", headers=role)
        assert photo.content == JPEG and photo.headers["x-photo-time"] == shown[0]["photo_ts"] and "no-store" in photo.headers["cache-control"]
    assert (await client.get(f"/api/cameras?zone_id={uuid.uuid4()}", headers=viewer)).json() == []
    assert service.log[0][0].endswith("/small#media=video")  # stills use the small stream
    assert (await client.delete(f"/api/admin/zones/{zone}", headers=admin)).json()["code"] == "zone_has_cameras"
    assert next(z for z in (await client.get("/api/admin/zones", headers=admin)).json() if z["id"] == zone)["camera_count"] == 1


async def test_seventeenth_camera_is_refused(client, admin, service):
    for number in range(16):
        await add(client, admin, 50 + number)
    answer = await client.post("/api/admin/cameras", headers=admin, json={"name_en": "One more", "address": ADDRESS})
    assert answer.status_code == 422 and answer.json()["code"] == "camera_limit"
    listed = (await client.get("/api/admin/cameras", headers=admin)).json()
    assert [c["sort_order"] for c in listed["items"]] == list(range(1, 17)) and listed["service"] is True


async def test_change_switch_off_and_remove(client, admin, viewer, service):
    camera = await add(client, admin)
    url = f"/api/admin/cameras/{camera['id']}"
    checks = len(service.log)
    assert (await client.patch(url, headers=admin, json={"name_km": "ទ្រុង", "sort_order": 4})).json()["name_km"] == "ទ្រុង"
    await settle()
    assert len(service.log) == checks  # a new name does not need a new connection
    moved = {"address": "rtsp://192.168.1.99/main"}
    assert (await client.patch(url, headers=admin, json=moved)).json()["code"] == "camera_password_again"
    assert (await client.patch(url, headers=admin, json={**moved, "password": "Other-1"})).status_code == 200
    await settle()
    assert "Other-1@192.168.1.99" in service.log[-1][0]
    assert (await client.patch(url, headers=admin, json={"name_en": "", "name_km": ""})).status_code == 422
    assert (await client.patch(url, headers=admin, json={"address_small": "rtsp://192.168.1.7/s"})).json()["code"] == "camera_address"
    await client.patch(url, headers=admin, json={"is_enabled": False})
    assert (await client.get("/api/cameras", headers=viewer)).json() == [] and not service.streams
    assert (await client.get(f"/api/cameras/{camera['id']}/photo", headers=viewer)).status_code == 404
    await client.patch(url, headers=admin, json={"is_enabled": True})
    await settle()
    assert (await client.delete(url, headers=admin)).status_code == 204
    assert (await client.delete(url, headers=admin)).status_code == 404
    async with SessionLocal() as db:
        row = await db.get(Camera, uuid.UUID(camera["id"]))
        assert (row.address, row.username, row.password_encrypted) == ("", "", None) and row.name_en
        log = [e for e in await db.scalars(select(EventLog).where(EventLog.event_type.like("camera.%")).order_by(EventLog.ts))]
    assert [e.event_type for e in log] == ["camera.created", "camera.changed", "camera.changed", "camera.disabled", "camera.enabled", "camera.removed"]
    assert log[2].details["fields"] == ["address", "password"]
    text = json.dumps([e.details for e in log])
    assert all(word not in text for word in (SECRET, "Other-1", "rtsp", "192.168"))


async def test_connection_test_gives_a_photo_or_the_reason(client, admin, service):
    body = {"address": ADDRESS, "username": "shf", "password": SECRET}
    good = (await client.post("/api/admin/cameras/test", headers=admin, json=body)).json()
    assert good["ok"] and good["photo"].startswith("data:image/jpeg;base64,") and not service.streams
    for reason in ("unreachable", "refused", "format", "path", "no_picture"):
        service.fail = {"192.168.1.50": reason}
        answer = (await client.post("/api/admin/cameras/test", headers=admin, json=body)).json()
        assert answer == {"ok": False, "reason": reason, "photo": None} and not service.streams
    service.fail = {}
    saved = await add(client, admin)
    again = {"address": ADDRESS, "username": "shf", "camera_id": saved["id"]}
    assert (await client.post("/api/admin/cameras/test", headers=admin, json=again)).json()["ok"]
    other = {**again, "address": "rtsp://192.168.1.66/x"}
    assert (await client.post("/api/admin/cameras/test", headers=admin, json=other)).json()["code"] == "camera_password_again"
    service.up = False
    assert (await client.post("/api/admin/cameras/test", headers=admin, json=body)).status_code == 503


async def test_slow_connection_test_ends_in_time(client, admin, service, monkeypatch):
    monkeypatch.setattr(module, "PHOTO_SEC", 1.1)
    service.delay = 5
    answer = await client.post("/api/admin/cameras/test", headers=admin, json={"address": ADDRESS})
    assert answer.json()["reason"] == "unreachable" and not service.streams


# ---- live views ----
async def ticket(client, role, camera, large=False):
    return await client.post(f"/api/cameras/{camera['id']}/live", headers=role, json={"large": large})


async def watch(service, value):
    socket, view = FakeSocket(), cameras.use(value)
    assert view is not None
    service.pieces.put_nowait(json.dumps({"type": "mse", "value": 'video/mp4; codecs="avc1.42001F"'}))
    service.pieces.put_nowait(b"one")
    task = asyncio.create_task(cameras.serve(socket, view))
    for _ in range(100):
        if len(socket.sent) == 2:
            break
        await asyncio.sleep(0.01)
    assert socket.sent == [{"type": "format", "value": 'video/mp4; codecs="avc1.42001F"'}, b"one"]
    return socket, task


async def test_live_view_ends_for_every_reason(client, admin, viewer, user, service, monkeypatch):
    camera = await add(client, admin)
    first = (await ticket(client, viewer, camera)).json()["ticket"]
    socket, task = await watch(service, first)
    assert cameras.use(first) is None  # once only
    bigger = (await ticket(client, viewer, camera, large=True)).json()["ticket"]
    await task
    assert socket.closed[0] == module.REPLACED and len(await events("camera.viewed")) == 1  # full screen is the same view

    socket, task = await watch(service, bigger)
    await client.post("/api/auth/logout", headers=viewer)
    await task
    assert socket.closed[0] == module.SIGNED_OUT

    socket, task = await watch(service, (await ticket(client, user, camera)).json()["ticket"])
    user_id = next(u["id"] for u in (await client.get("/api/admin/users", headers=admin)).json() if u["username"] == "user1")
    await client.patch(f"/api/admin/users/{user_id}", headers=admin, json={"is_active": False})
    await task
    assert socket.closed[0] == module.SIGNED_OUT

    socket, task = await watch(service, (await ticket(client, admin, camera)).json()["ticket"])
    await client.patch(f"/api/admin/cameras/{camera['id']}", headers=admin, json={"is_enabled": False})
    await task
    assert socket.closed[0] == module.SWITCHED_OFF
    await client.patch(f"/api/admin/cameras/{camera['id']}", headers=admin, json={"is_enabled": True})

    socket, task = await watch(service, (await ticket(client, admin, camera)).json()["ticket"])
    socket.gone.set()  # the page was closed
    await task
    assert socket.closed is None

    monkeypatch.setattr(module, "SILENCE_SEC", 0.1)
    socket, task = await watch(service, (await ticket(client, admin, camera)).json()["ticket"])
    await task
    assert socket.closed[0] == module.SILENT

    monkeypatch.setattr(module, "SILENCE_SEC", 12)
    monkeypatch.setattr(module, "VIEW_SEC", 0.2)
    socket, task = await watch(service, (await ticket(client, admin, camera)).json()["ticket"])
    await task
    assert socket.closed[0] == module.TIME_OVER and not cameras.views and not cameras.tickets


async def test_live_view_says_why_there_is_no_video(client, admin, service):
    camera = await add(client, admin)
    service.fail = {"192.168.1.50": "refused"}
    socket = FakeSocket()
    await cameras.serve(socket, cameras.use((await ticket(client, admin, camera)).json()["ticket"]))
    assert socket.closed == (module.FAILED, "refused")
    service.fail = {}
    service.pieces.put_nowait(json.dumps({"type": "error", "value": "mse: streams: codecs not matched: video:H265 => video:H264"}))
    socket = FakeSocket()
    await cameras.serve(socket, cameras.use((await ticket(client, admin, camera)).json()["ticket"]))
    assert socket.closed == (module.FAILED, "format")


async def test_ninth_view_is_refused(client, admin, service, monkeypatch):
    camera = await add(client, admin)
    sessions = [await login(client, "viewer1") for _ in range(9)]
    assert [(await ticket(client, s, camera)).status_code for s in sessions[:8]] == [200] * 8
    refused = await ticket(client, sessions[8], camera)
    assert refused.status_code == 409 and refused.json()["code"] == "camera_views_full" and refused.json()["message_km"]
    assert (await ticket(client, sessions[0], camera, large=True)).status_code == 200  # an open view may change its size
    later = module.time.monotonic() + 31
    monkeypatch.setattr(module.time, "monotonic", lambda: later)  # unused tickets end
    assert (await ticket(client, sessions[8], camera)).status_code == 200


# ---- photos with alerts ----
async def raise_alert(zone, severity="critical", code=None):
    rule = next(r for r in engine.rules if (r.code == code if code else r.severity == severity and r.metric == "condition"))
    await engine.condition(rule.code, True, Subject(None, uuid.UUID(zone), {"zone_en": "Coop"}), since=clock.now() - timedelta(days=1))
    return next(a for a in engine.active.values() if a.rule_id == rule.id)


async def test_alert_gets_two_photos_after_its_text(client, admin, viewer, service, env):
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "Coop", "type": "poultry"})).json()["id"]
    await add(client, admin, 51, zone_id=zone, alert_photos=False)
    await add(client, admin, 52, zone_id=zone, telegram_photos=False)
    await add(client, admin, 53, zone_id=zone)
    await add(client, admin, 54, zone_id=zone)
    await add(client, admin, 55)
    service.delay = 0.3
    active = await raise_alert(zone)
    assert len(env.alerts) == 1 and not env.photos  # the text did not wait
    await settle()
    shown = (await client.get("/api/alerts", headers=viewer)).json()["items"][0]["photos"]
    assert [p["name_en"] for p in shown] == ["Camera 52", "Camera 53"] and all(p["ts"] and not p["expired"] for p in shown)
    assert (await client.get(f"/api/camera-photos/{shown[0]['id']}", headers=viewer)).content == JPEG
    assert (await client.get(f"/api/camera-photos/{uuid.uuid4()}", headers=viewer)).status_code == 404
    assert [p["camera"]["name_en"] for p in env.photos] == ["Camera 53"] and env.photos[0]["recipients"] == env.alerts[0]["recipients"]
    assert service.log[-1][1] == 1280

    async for key in get_redis().scan_iter(match="alert:cooldown:*"):
        await get_redis().delete(key)
    await engine.tick()  # the repeat and the recovery take no photo
    await engine.condition(active.details["code"], False, active.subject)
    await settle()
    assert len(env.alerts) == 3 and len(env.photos) == 1 and len(await events("alert.photos")) == 1


async def test_alert_says_when_there_is_no_photo(client, admin, service, env, monkeypatch):
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "Coop", "type": "poultry"})).json()["id"]
    await add(client, admin, 51, zone_id=zone)
    await add(client, admin, 52, zone_id=zone)
    service.fail = {"192.168.1.51": "unreachable"}
    monkeypatch.setattr(module, "PHOTO_SEC", 0.1)
    service.delay = 1  # camera 52 is too slow
    await raise_alert(zone)
    await settle()
    photos = (await client.get("/api/alerts", headers=admin)).json()["items"][0]["photos"]
    assert [(p["id"], p["expired"]) for p in photos] == [(None, False)] * 2 and len(env.alerts) == 1 and not env.photos


async def test_no_photo_for_info_server_and_camera_alerts(client, admin, service, env):
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "Coop", "type": "poultry"})).json()["id"]
    camera = await add(client, admin, 51, zone_id=zone)
    await engine.condition("worker_down", True, Subject())
    await engine.condition("camera_offline", True, cameras.items[uuid.UUID(camera["id"])].subject, since=clock.now() - timedelta(hours=1))
    await settle()
    assert len(env.alerts) == 2 and not await events("alert.photos")


async def test_photos_are_kept_for_30_days_and_up_to_the_limit(client, admin, service, env, monkeypatch):
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "Coop", "type": "poultry"})).json()["id"]
    camera = await add(client, admin, 51, zone_id=zone)
    await raise_alert(zone)
    await settle()
    alert = uuid.UUID((await client.get("/api/alerts", headers=admin)).json()["items"][0]["id"])
    async with SessionLocal() as db:
        for days, size in ((31, 5), (3, 600), (2, 600)):
            photo = CameraPhoto(id=uuid.uuid4(), camera_id=uuid.UUID(camera["id"]), alert_id=alert, ts=clock.now() - timedelta(days=days), file=f"{days}.jpg", size=size)
            photo_path(photo.file).write_bytes(JPEG)
            db.add(photo)
        await db.commit()
    assert await cameras.prune() == 1 and not photo_path("31.jpg").exists()
    monkeypatch.setattr(module, "KEEP_BYTES", 700)
    assert await cameras.prune() == 1 and not photo_path("3.jpg").exists() and photo_path("2.jpg").exists()
    clock.shift += timedelta(days=31)
    assert await cameras.prune() == 2
    assert (await client.get("/api/alerts", headers=await login(client, "viewer1"))).json()["items"][0]["photos"][0]["expired"] is True


# ---- checks ----
async def test_one_alert_when_a_camera_stops_answering(client, admin, service, titles):
    camera = await add(client, admin)
    service.fail = {"192.168.1.50": "unreachable"}

    async def pass_time(minutes):
        for _ in range(minutes):
            clock.shift += timedelta(minutes=1)
            await cameras.watch()

    await pass_time(4)
    assert titles() == [] and (await client.get("/api/cameras", headers=admin)).json()[0]["online"] is False
    await pass_time(3)
    assert titles() == ["Camera does not answer"]
    assert (await client.get("/api/alerts", headers=admin)).json()["items"][0]["details"]["names"]["device_en"] == "Camera 50"
    before = engine.active
    engine.__init__()
    engine.enqueue = None
    await engine.start()  # a restart keeps the alert of this camera
    assert set(engine.active) == set(before)
    service.fail = {}
    await pass_time(1)
    assert not engine.active
    async with SessionLocal() as db:
        assert (await db.get(Camera, uuid.UUID(camera["id"]))).last_seen_at


async def test_one_alert_for_the_camera_service(client, admin, service, titles):
    await add(client, admin, 51)
    await add(client, admin, 52)
    service.up = False
    for _ in range(8):
        clock.shift += timedelta(minutes=1)
        await cameras.watch()
    assert titles() == ["Camera does not answer"]
    assert (await client.get("/api/admin/system/health", headers=admin)).json()["services"]["cameras"]["status"] == "critical"
    service.up = True
    await cameras.watch()
    assert not engine.active


async def test_removing_a_camera_closes_its_alert_and_the_limit_of_the_rule(client, admin, service, titles):
    camera = await add(client, admin)
    service.fail = {"192.168.1.50": "refused"}
    clock.shift += timedelta(minutes=10)
    await cameras.watch()
    assert len(engine.active) == 1
    await client.delete(f"/api/admin/cameras/{camera['id']}", headers=admin)
    assert not engine.active and titles("recovery") == []
    rule = next(r for r in (await client.get("/api/admin/alert-rules", headers=admin)).json() if r["code"] == "camera_offline")
    url = f"/api/admin/alert-rules/{rule['id']}"
    assert (await client.patch(url, headers=admin, json={"hold_sec": 60})).status_code == 422
    assert (await client.patch(url, headers=admin, json={"hold_sec": 120})).status_code == 200
    assert (await client.delete(url, headers=admin)).status_code == 409


# ---- Telegram ----
async def test_photo_follows_the_text(env, monkeypatch):
    async with SessionLocal() as db:
        await db.execute(update(User).where(User.username == "user1").values(telegram_chat_id="2", preferred_lang="km"))
        await db.commit()
    jobs, sent = Jobs(), []
    photo_path("a.jpg").write_bytes(JPEG)
    base = {"alert_id": "A1", "severity": "critical", "ts": iso(clock.now()), "recipients": {"roles": ["user"], "groups": True},
            "details": {"title_en": "Too <hot>", "title_km": "ក្តៅ", "names": {}}}

    async def call(_http, _method, **body):
        sent.append(("text", body["chat_id"]))
        return httpx.Response(200)

    async def send_photo_file(_http, chat, text, data):
        sent.append(("photo", chat, text, data))
        return httpx.Response(200)

    monkeypatch.setattr(worker, "call", call)
    monkeypatch.setattr(worker, "send_photo_file", send_photo_file)
    ctx = {"http": None, "redis": jobs, "job_try": 1}
    await worker.deliver_alert(ctx, {**base, "kind": "alert"})
    assert await worker.deliver_photo(ctx, {**base, "kind": "photo", "file": "a.jpg", "camera": {"name_en": "Coop", "name_km": "ទ្រុង"}}) == 2
    texts, photos = [j for j in jobs.jobs if j[0] == "send_telegram"], [j for j in jobs.jobs if j[0] == "send_photo"]
    with pytest.raises(Retry):
        await worker.send_photo(ctx, *photos[0][1:])  # the text is not sent yet
    for job in texts:
        assert await worker.send_telegram(ctx, *job[1:]) == "sent"
    for job in photos:
        assert await worker.send_photo(ctx, *job[1:]) == "sent"
    assert [s[0] for s in sent] == ["text", "text", "photo", "photo"]
    personal, group = sent[2], sent[3]
    assert personal[1] == "2" and "ទ្រុង" in personal[2] and personal[3] == JPEG
    assert "Too &lt;hot&gt;" in group[2] and "ក្តៅ" in group[2]
    assert await worker.send_photo(ctx, "2", "gone.jpg", "x", clock.now().timestamp()) == "missing"


async def test_photos_wait_with_the_text_in_quiet_hours(env, monkeypatch):
    async with SessionLocal() as db:
        await db.execute(update(User).where(User.username == "user1").values(telegram_chat_id="2"))
        await db.commit()
    monkeypatch.setattr(worker, "quiet_now", lambda *_a: True)
    jobs = Jobs()
    base = {"alert_id": "A1", "severity": "warning", "ts": iso(clock.now()), "recipients": {"roles": ["user"]}, "details": {"title_en": "pH", "title_km": "pH", "names": {}}}
    await worker.deliver_alert({"redis": jobs}, {**base, "kind": "alert"})
    assert await worker.deliver_photo({"redis": jobs}, {**base, "kind": "photo", "file": "a.jpg", "camera": {"name_en": "C", "name_km": "C"}}) == 0
    assert jobs.jobs == []
    monkeypatch.setattr(worker, "quiet_now", lambda *_a: False)
    assert await worker.flush_quiet({"redis": jobs}) == 1
    assert [j[0] for j in jobs.jobs] == ["send_telegram", "send_photo"] and jobs.jobs[0][4] == jobs.jobs[1][5]  # the photo waits for the summary


def test_closing_a_session_also_reaches_the_cameras():
    assert hub.closers
