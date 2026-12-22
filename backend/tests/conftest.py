"""Tests run on a temporary SQLite file, an in-memory Redis and a fake broker that carries real node logic."""
import json
import os
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

_dir = Path(tempfile.mkdtemp(prefix="shf-test-"))
os.environ.update(
    DATABASE_URL=f"sqlite+aiosqlite:///{(_dir / 'test.db').as_posix()}",
    JWT_SECRET=uuid.uuid4().hex * 2,
    ADMIN_USERNAME="admin",
    ADMIN_PASSWORD="first-Start-4821",
    MQTT_PASSWORD="broker-Login-7313",
    ALLOWED_ORIGINS='["https://shf.test"]',
    TELEGRAM_BOT_TOKEN="000:unit",
    TELEGRAM_GROUP_CHAT_IDS='["-100200"]',
    COMMAND_TIMEOUT_SEC="0.3",
    CAMERA_KEY=uuid.uuid4().hex * 2,
    PHOTO_DIR=str(_dir),
    BACKUP_STATUS_FILE=str(_dir / "status.json"),
)

import fakeredis  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine as db_engine  # noqa: E402
from app.core.redis import get_redis, set_redis  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services.alerts import engine  # noqa: E402
from app.services.cameras import cameras  # noqa: E402
from app.services.clock import clock  # noqa: E402
from app.services.hub import hub  # noqa: E402
from app.services.mqtt import link  # noqa: E402
from app.services.runtime import runtime  # noqa: E402
from app.services.seed import seed  # noqa: E402
from simulator.farm import HouseNode, PoultryNode  # noqa: E402
from simulator.node import HydroNode  # noqa: E402

PASSWORD = "Lettuce-grower-77"
PASSWORD_HASH = hash_password(PASSWORD)


class FakeBroker:
    """Stands in for Mosquitto: keeps retained messages and passes them between the backend and nodes."""

    def __init__(self):
        self.sent, self.nodes, self.clients = [], {}, {}

    async def publish(self, topic, body, *, qos=1, retain=False):
        self.sent.append((topic, body, qos, retain))
        _, _, uid, kind = topic.split("/")
        node = self.nodes.get(uid)
        if node and body:
            getattr(node, {"cmd": "on_command", "config": "on_config"}[kind])(json.loads(json.dumps(body)))
            await self.deliver(uid)

    async def control(self, command, ignore=""):
        name = command.get("username")
        if command["command"] == "createClient":
            self.clients[name] = command
        elif command["command"] == "deleteClient":
            self.clients.pop(name, None)

    async def deliver(self, uid):
        node = self.nodes[uid]
        while node.nvs["events"]:
            await runtime.handle(f"shf/v1/{uid}/event", json.dumps(node.nvs["events"].pop(0)).encode())
        while node.outbox:
            topic, body = node.outbox.popleft()
            await runtime.handle(f"shf/v1/{uid}/{topic}", json.dumps(body).encode())

    async def advance(self, seconds, step=1.0, watch_every=5):
        """Move server and node time together."""
        done = 0.0
        while done < seconds:
            done += step
            clock.shift += timedelta(seconds=step)
            for uid, node in self.nodes.items():
                if "offline" not in node.faults:
                    node.tick(step)
                    await self.deliver(uid)
            if done % watch_every < step:
                await runtime.watch()


@pytest_asyncio.fixture
async def env():
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    set_redis(fakeredis.FakeAsyncRedis(decode_responses=True))
    clock.shift = timedelta(0)
    hub.connections.clear()
    runtime.__init__()
    engine.__init__()
    cameras.__init__()
    broker = FakeBroker()
    link.publish, link.control = broker.publish, broker.control
    broker.alerts, broker.photos = [], []

    async def enqueue(job, payload):
        (broker.alerts if job == "deliver_alert" else broker.photos).append(payload)

    engine.enqueue = enqueue
    await seed()
    await runtime.reload()
    await engine.start()
    runtime.broker(True)
    async with SessionLocal() as db:
        for role in ("admin", "user", "viewer"):
            db.add(User(id=uuid.uuid4(), username=f"{role}1", display_name=role.title(), role=role, password_hash=PASSWORD_HASH, must_change_password=False))
        await db.commit()
    yield broker
    await get_redis().aclose()


@pytest_asyncio.fixture
async def client(env):
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://shf.test") as c:
        yield c


async def login(client, username, password=PASSWORD):
    answer = await client.post("/api/auth/login", json={"username": username, "password": password})
    assert answer.status_code == 200, answer.text
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


@pytest_asyncio.fixture
async def admin(client):
    return await login(client, "admin1")


@pytest_asyncio.fixture
async def user(client):
    return await login(client, "user1")


@pytest_asyncio.fixture
async def viewer(client):
    return await login(client, "viewer1")


async def add_zone(client, admin, broker, number=1, online=True):
    """Register a hydroponic zone with a simulated node. Returns (zone id, node id, simulated node)."""
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": f"Tank {number}", "name_km": f"ធុង {number}", "type": "hydroponic"})).json()
    uid = f"hydro-{number}"
    sim = broker.nodes[uid] = HydroNode(uid, start=clock.now(), seed=number)
    answer = await client.post("/api/admin/devices", headers=admin, json={"device_uid": uid, "type": "hydroponic_node", "zone_id": zone["id"], "name_en": f"Node {number}"})
    assert answer.status_code == 201, answer.text
    if online:
        await broker.advance(35)
    return zone["id"], answer.json()["id"], sim


@pytest.fixture
def make_zone(client, admin, env):
    async def make(number=1, online=True):
        return await add_zone(client, admin, env, number, online)

    return make


async def add_farm(client, admin, broker, kind, number):
    """Register a house or poultry zone with a simulated node. Returns (zone id, node id, simulated node, {output name: id})."""
    make, prefix = {"house": (HouseNode, "house"), "poultry": (PoultryNode, "coop")}[kind]
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": f"{kind} {number}", "type": kind})).json()
    uid = f"{prefix}-{number}"
    sim = broker.nodes[uid] = make(uid, start=clock.now(), seed=number)
    answer = await client.post("/api/admin/devices", headers=admin, json={"device_uid": uid, "type": f"{kind}_node", "zone_id": zone["id"], "name_en": f"Node {uid}"})
    assert answer.status_code == 201, answer.text
    node = answer.json()
    if kind == "house":
        for part in ({"type": "lamp", "name_en": "Lamp", "channel": "gpio23"}, {"type": "fan", "name_en": "Fan", "channel": "gpio25"},
                     {"type": "appliance", "name_en": "Cooker", "channel": "gpio4", "max_runtime_sec": 1800}):
            added = await client.post(f"/api/admin/devices/{node['id']}/parts", headers=admin, json=part)
            assert added.status_code == 201, added.text
        node = added.json()
    await broker.advance(35)
    return zone["id"], node["id"], sim, {c["name_en"]: c["id"] for c in node["children"]}


@pytest.fixture
def make_house(client, admin, env):
    return lambda number=1: add_farm(client, admin, env, "house", number)


@pytest.fixture
def make_coop(client, admin, env):
    return lambda number=1: add_farm(client, admin, env, "poultry", number)


@pytest.fixture
def titles(env):
    """(kind, English title) of every alert sent so far."""
    return lambda kind="alert": [a["details"]["title_en"] for a in env.alerts if a["kind"] == kind]
