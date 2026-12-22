"""FR-AUTH-01 to FR-AUTH-09."""
import asyncio

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.core.rbac import ROLES
from app.core.redis import get_redis
from app.main import app
from app.models import EventLog, User
from app.services import sessions
from app.services.hub import Connection, hub
from tests.conftest import PASSWORD, login

BAD = {"username": "user1", "password": "wrong-password-1"}


async def test_login_gives_same_answer_for_unknown_user_and_wrong_password(client):
    one = await client.post("/api/auth/login", json=BAD)
    two = await client.post("/api/auth/login", json={**BAD, "username": "nobody"})
    assert one.status_code == two.status_code == 401 and one.json() == two.json()
    assert set(one.json()) == {"code", "message_en", "message_km", "details"}


async def test_refresh_token_only_in_protected_cookie(client):
    answer = await client.post("/api/auth/login", json={"username": "user1", "password": PASSWORD})
    cookie = answer.headers["set-cookie"]
    for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api/auth", "Max-Age=604800"):
        assert part in cookie
    assert "refresh" not in answer.text


async def test_reused_refresh_token_revokes_the_family(client):
    headers = await login(client, "user1")
    old = client.cookies["shf_refresh"]
    assert (await client.post("/api/auth/refresh")).status_code == 200
    new = client.cookies["shf_refresh"]
    assert new != old
    client.cookies.clear()
    assert (await client.post("/api/auth/refresh", cookies={"shf_refresh": old})).status_code == 401
    client.cookies.clear()
    assert (await client.post("/api/auth/refresh", cookies={"shf_refresh": new})).status_code == 401
    assert (await client.get("/api/me", headers=headers)).status_code == 401


async def test_login_limit_per_user_and_address(client):
    for _ in range(5):
        assert (await client.post("/api/auth/login", json=BAD)).status_code == 401
    blocked = await client.post("/api/auth/login", json={**BAD, "password": PASSWORD})
    assert blocked.status_code == 429 and 0 < int(blocked.headers["retry-after"]) <= 900
    other = await client.post("/api/auth/login", json={**BAD, "password": PASSWORD}, headers={"X-Real-IP": "10.0.0.9"})
    assert other.status_code == 200
    await get_redis().delete("auth:fail:user1:127.0.0.1")
    assert (await client.post("/api/auth/login", json={**BAD, "password": PASSWORD})).status_code == 200


async def test_login_limit_per_address(client):
    for n in range(20):
        assert (await client.post("/api/auth/login", json={**BAD, "username": f"name{n}"})).status_code == 401
    assert (await client.post("/api/auth/login", json={"username": "user1", "password": PASSWORD})).status_code == 429


async def test_parallel_guesses_do_not_pass_the_limit(client):
    codes = [a.status_code for a in await asyncio.gather(*(client.post("/api/auth/login", json=BAD) for _ in range(12)))]
    assert codes.count(401) == 5 and codes.count(429) == 7


async def test_logout_ends_only_this_session(client):
    one = await login(client, "user1")
    cookie = client.cookies["shf_refresh"]
    two = await login(client, "user1")
    assert (await client.post("/api/auth/logout", headers=one)).status_code == 204
    assert (await client.get("/api/me", headers=one)).status_code == 401
    assert (await client.get("/api/me", headers=two)).status_code == 200
    client.cookies.clear()
    assert (await client.post("/api/auth/refresh", cookies={"shf_refresh": cookie})).status_code == 401


@pytest.mark.parametrize("action", ["role", "disable", "revoke", "reset"])
async def test_admin_actions_end_all_sessions_and_sockets(client, admin, action):
    headers = await login(client, "user1")
    cookie = client.cookies["shf_refresh"]
    user_id = (await client.get("/api/me", headers=headers)).json()["id"]
    import uuid

    conn = Connection(None, uuid.UUID(user_id), "x")
    hub.connections.add(conn)
    url = f"/api/admin/users/{user_id}"
    answer = {
        "role": lambda: client.patch(url, headers=admin, json={"role": "viewer"}),
        "disable": lambda: client.patch(url, headers=admin, json={"is_active": False}),
        "revoke": lambda: client.post(url + "/revoke-sessions", headers=admin),
        "reset": lambda: client.post(url + "/reset-password", headers=admin, json={"password": "another-Long-one-5"}),
    }[action]
    assert (await answer()).status_code == 200
    assert (await client.get("/api/me", headers=headers)).status_code == 401
    client.cookies.clear()
    assert (await client.post("/api/auth/refresh", cookies={"shf_refresh": cookie})).status_code == 401
    assert conn not in hub.connections and conn.queue.get_nowait() is None


@pytest.mark.parametrize("password", ["short-pass1", "010203040506", "x" * 129])
async def test_weak_passwords_are_refused(client, user, password):
    answer = await client.post("/api/auth/change-password", headers=user, json={"current_password": PASSWORD, "new_password": password})
    assert answer.status_code == 422 and answer.json()["message_km"]


async def test_first_admin_must_change_password(client):
    headers = await login(client, "admin", "first-Start-4821")
    for path in ("/api/me", "/api/zones", "/api/admin/users"):
        answer = await client.get(path, headers=headers)
        assert answer.status_code == 403 and answer.json()["code"] == "password_change_required"
    changed = await client.post("/api/auth/change-password", headers=headers, json={"current_password": "first-Start-4821", "new_password": "a-Better-one-9920"})
    assert changed.status_code == 200
    assert (await client.get("/api/me", headers=headers)).status_code == 401
    assert (await client.get("/api/me", headers={"Authorization": f"Bearer {changed.json()['access_token']}"})).status_code == 200


async def test_last_active_admin_is_protected(client, admin):
    users = {u["username"]: u["id"] for u in (await client.get("/api/admin/users", headers=admin)).json()}
    assert (await client.patch(f"/api/admin/users/{users['admin']}", headers=admin, json={"is_active": False})).status_code == 200
    for change in ({"is_active": False}, {"role": "user"}):
        answer = await client.patch(f"/api/admin/users/{users['admin1']}", headers=admin, json=change)
        assert answer.status_code == 409 and answer.json()["code"] == "last_admin"
    assert (await client.get("/api/me", headers=admin)).json()["role"] == "admin"


def operations():
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            yield method.upper(), path


OPEN = {"/api/health", "/api/health/{service}", "/api/auth/login", "/api/auth/refresh", "/api/node-firmware/{token}"}  # the last one has its own random link; nginx keeps /api/health/ inside the Pi
USER = {"/circulation/run", "/circulation/pause", "/circulation/resume", "/ack", "/confirm", "/commands", "/all-off", "/run", "/stop", "/stop-all"}
ADMIN = {"/settings", "/dose", "/calibrate", "/totp/setup", "/totp/enable"}  # two-factor sign-in is for admins (FR-AUTH-10)


@pytest.mark.parametrize("method,path", sorted(operations()))
async def test_permission_matrix(client, viewer, user, method, path):
    """Every endpoint needs a session, and each role gets 403 exactly where section 2.3 says so (FR-AUTH-04)."""
    if path in OPEN:
        return
    url = path
    for name in ("zone_id", "device_id", "alert_id", "user_id", "rule_id", "part_id", "schedule_id", "bed_id", "camera_id", "photo_id"):
        url = url.replace("{" + name + "}", "00000000-0000-0000-0000-000000000001")
    assert (await client.request(method, url)).status_code == 401
    admin_only = path.startswith("/api/admin") or any(path.endswith(s) for s in ADMIN)
    user_up = any(path.endswith(s) for s in USER) or (path.startswith("/api/schedules") and method != "GET")
    if path == "/api/auth/logout":
        return
    assert ((await client.request(method, url, headers=viewer)).status_code == 403) == (admin_only or user_up)
    assert ((await client.request(method, url, headers=user)).status_code == 403) == admin_only


def test_roles_grow_by_level():
    assert ROLES["viewer"] < ROLES["user"] < ROLES["admin"]


async def test_session_check_works_while_redis_is_down(client, env, monkeypatch):
    from redis.exceptions import ConnectionError

    one, two = await login(client, "user1"), await login(client, "user1")
    await client.post("/api/auth/logout", headers=one)

    async def down(*_a, **_k):
        raise ConnectionError("down")

    monkeypatch.setattr(get_redis(), "exists", down)
    assert (await client.get("/api/alerts", headers=two)).status_code == 200
    assert (await client.get("/api/alerts", headers=one)).status_code == 401


async def test_login_results_are_logged_without_secrets(client, env):
    await client.post("/api/auth/login", json=BAD)
    await login(client, "user1")
    async with SessionLocal() as db:
        rows = (await db.scalars(select(EventLog).where(EventLog.event_type == "auth.login").order_by(EventLog.ts))).all()
    assert [r.result for r in rows] == ["invalid_credentials", "ok"]
    assert all(r.source_ip for r in rows) and BAD["password"] not in str([r.details for r in rows])


async def test_ws_ticket_works_once(client, user):
    ticket = (await client.post("/api/auth/ws-ticket", headers=user)).json()["ticket"]
    assert await sessions.use_ws_ticket(ticket)
    assert await sessions.use_ws_ticket(ticket) is None


def test_example_secrets_and_wildcard_origin_stop_the_start():
    good = dict(JWT_SECRET="k" * 40, ADMIN_PASSWORD="first-Start-4821", MQTT_PASSWORD="broker-Login-1", DATABASE_URL="x", ALLOWED_ORIGINS=["https://a"])
    Settings(**good).check()
    for bad in ({"JWT_SECRET": ""}, {"JWT_SECRET": "change-me-" * 5}, {"ADMIN_PASSWORD": ""}, {"MQTT_PASSWORD": "short"}, {"ALLOWED_ORIGINS": ["*"]}, {"ALLOWED_ORIGINS": []}):
        with pytest.raises(RuntimeError):
            Settings(**{**good, **bad}).check()


async def test_unknown_address_uses_the_error_format(client):
    answer = await client.get("/api/nothing")
    assert answer.status_code == 404 and answer.json()["code"] == "not_found"


def test_unknown_node_reason_is_kept():
    assert AppError("odd_reason").details == {"reason": "odd_reason"}


async def test_user_names_are_unique(client, admin):
    body = {"username": "user1", "role": "user", "password": "Some-long-pass-11"}
    assert (await client.post("/api/admin/users", headers=admin, json=body)).status_code == 409
    async with SessionLocal() as db:
        assert len((await db.scalars(select(User).where(User.username == "user1"))).all()) == 1
