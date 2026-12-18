"""Administration, system health, Telegram delivery and retention."""
import uuid
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
from arq import Retry
from sqlalchemy import func, select, update

from app import worker
from app.api.admin import csv_safe
from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import EventLog, User
from app.services.clock import clock, iso
from app.services.health import grade, system_health, watch_health
from app.services.telegram import LOCAL, quiet_now, summaries
from app.services.runtime import runtime


# ---- administration ----
async def test_node_registration_and_removal(client, admin, make_zone, env):
    zone, node, _ = await make_zone()
    body = {"device_uid": "hydro-9", "type": "hydroponic_node", "zone_id": zone, "name_en": "Second"}
    assert (await client.post("/api/admin/devices", headers=admin, json=body)).json()["code"] == "zone_has_node"
    house = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "House", "type": "house"})).json()["id"]
    assert (await client.post("/api/admin/devices", headers=admin, json={**body, "zone_id": house})).status_code == 422
    for uid in ("UPPER", "a/b", "shf-backend", "x" * 40, "+"):
        assert (await client.post("/api/admin/devices", headers=admin, json={**body, "device_uid": uid})).status_code == 422
    assert "password" not in (await client.get("/api/admin/devices", headers=admin)).text
    assert (await client.delete(f"/api/admin/zones/{zone}", headers=admin)).json()["code"] == "zone_not_empty"
    old = env.clients["hydro-1"]["password"]
    new = (await client.post(f"/api/admin/devices/{node}/rotate-credentials", headers=admin)).json()["mqtt"]["password"]
    assert new != old and env.clients["hydro-1"]["password"] == new
    assert (await client.delete(f"/api/admin/devices/{node}", headers=admin)).status_code == 204
    assert "hydro-1" not in env.clients and "hydro-1" not in runtime.nodes
    assert (await client.delete(f"/api/admin/zones/{zone}", headers=admin)).status_code == 204
    assert [z["id"] for z in (await client.get("/api/zones", headers=admin)).json()] == [house]
    assert (await client.get(f"/api/devices/{node}/readings", headers=admin)).status_code == 200


async def test_channels_are_checked(client, admin, make_zone):
    _, node, _ = await make_zone()
    parts = {p["type"]: p for p in (await client.get(f"/api/devices/{node}", headers=admin)).json()["children"]}

    async def set_channel(kind, channel):
        body = {"parts": [{"id": parts[kind]["id"], "channel": channel}]}
        return (await client.patch(f"/api/admin/devices/{node}", headers=admin, json=body)).status_code

    assert await set_channel("ph", "gpio25") == 422  # not an ADC1 pin
    assert await set_channel("ph_up", "gpio34") == 422  # input only
    assert await set_channel("ph_up", parts["ph_down"]["channel"]) == 422
    assert await set_channel("solution_temp", "gpio34") == 422  # the node also drives this line
    assert await set_channel("ph_up", "exp3") == 200
    assert await set_channel("ph", "adc0") == 200
    off = {"parts": [{"id": parts["float"]["id"], "is_enabled": False}]}  # no pump without dry-run protection
    assert (await client.patch(f"/api/admin/devices/{node}", headers=admin, json=off)).status_code == 422


async def test_zone_needs_one_name(client, admin):
    assert (await client.post("/api/admin/zones", headers=admin, json={"name_en": " ", "type": "house"})).status_code == 422
    zone = (await client.post("/api/admin/zones", headers=admin, json={"name_km": "ផ្ទះ", "type": "house"})).json()
    assert zone["name_en"] == "ផ្ទះ"
    assert (await client.patch(f"/api/admin/zones/{zone['id']}", headers=admin, json={"name_km": ""})).status_code == 422


async def test_audit_log_filters_and_export(client, admin, make_zone):
    _, node, _ = await make_zone()
    page = (await client.get("/api/admin/event-logs?event_type=device&page_size=5", headers=admin)).json()
    assert page["total"] == 1 and page["items"][0]["actor"] == "admin1" and page["items"][0]["device_en"] == "Node 1"
    assert (await client.get("/api/admin/event-logs?page_size=101", headers=admin)).status_code == 422
    assert (await client.get(f"/api/admin/event-logs?device_id={node}&event_type=device.registered", headers=admin)).json()["total"] == 1
    export = await client.get("/api/admin/event-logs/export", headers=admin)
    assert export.content.startswith(b"\xef\xbb\xbf") and "ធុង 1" in export.text
    assert (await client.get("/api/admin/event-logs?event_type=audit.exported", headers=admin)).json()["total"] == 1
    assert (await client.delete("/api/admin/event-logs", headers=admin)).status_code == 405


def test_csv_text_cannot_start_a_formula():
    assert csv_safe("=1+1") == "'=1+1" and csv_safe("ok") == "ok"


async def test_health_lists_every_item_even_when_redis_is_down(client, admin, monkeypatch):
    data = (await client.get("/api/admin/system/health", headers=admin)).json()
    assert set(data["host"]) == {"cpu", "cpu_temp", "ram", "disk"} and set(data["services"]) == {"postgres", "redis", "mqtt", "worker", "clock"}
    assert data["services"]["worker"]["status"] == "critical" and data["backup"]["status"] == "critical"

    async def down(*_a, **_k):
        raise ConnectionError("down")

    monkeypatch.setattr(get_redis(), "ping", down)
    assert (await system_health())["services"]["redis"]["status"] == "critical"
    assert [grade("cpu_temp", v) for v in (74, 75, 80)] == ["ok", "warning", "critical"]


async def test_server_limits_raise_alerts(env, titles, monkeypatch):
    values = {"cpu": 1, "cpu_temp": 81, "ram": 90, "disk": 85}
    monkeypatch.setattr("app.services.health.host_values", lambda: values)
    started = clock.now()
    await watch_health(started)
    assert set(titles()) == {"Server is warm", "Server is too hot", "Server disk is filling"}
    clock.shift += timedelta(minutes=5, seconds=1)
    await watch_health(started)
    assert {"Server memory is high", "Background worker stopped"} <= set(titles())


async def test_test_message_is_marked(client, admin, env):
    rule = (await client.get("/api/admin/alert-rules", headers=admin)).json()[0]
    assert (await client.post(f"/api/admin/alert-rules/{rule['id']}/test", headers=admin)).status_code == 202
    assert env.alerts[-1]["kind"] == "test"


# ---- Telegram ----
class Jobs:
    def __init__(self):
        self.jobs = []

    async def enqueue_job(self, *args, **_kw):
        self.jobs.append(args)

    def __getattr__(self, name):  # everything else goes to the test Redis
        return getattr(get_redis(), name)


@pytest.fixture
def telegram(monkeypatch):
    box = SimpleNamespace(sent=[], status=200, error=None)

    async def call(_http, _method, **body):
        if box.error:
            raise box.error
        box.sent.append(body)
        return httpx.Response(box.status, json={"parameters": {"retry_after": 7}})

    monkeypatch.setattr(worker, "call", call)
    return box


async def test_each_recipient_gets_the_right_language(env):
    async with SessionLocal() as db:
        for name, chat, lang in (("admin1", "1", "en"), ("user1", "2", "km"), ("viewer1", "3", "en")):
            await db.execute(update(User).where(User.username == name).values(telegram_chat_id=chat, preferred_lang=lang))
        await db.commit()
    jobs = Jobs()
    payload = {"kind": "alert", "severity": "critical", "ts": iso(clock.now()), "recipients": {"roles": ["admin", "user"], "groups": True},
               "details": {"title_en": "Water tank low", "title_km": "ទឹកក្នុងធុងជិតអស់", "names": {}}}
    assert await worker.deliver_alert({"redis": jobs}, payload) == 3
    texts = {job[1]: job[2] for job in jobs.jobs}
    assert "Water tank low" in texts["1"] and "ទឹក" not in texts["1"]
    assert "ទឹក" in texts["2"] and "Water" not in texts["2"]
    assert "Water" in texts["-100200"] and "ទឹក" in texts["-100200"]


async def test_quiet_hours_hold_all_but_critical_until_they_end(client, user, env):
    async with SessionLocal() as db:
        await db.execute(update(User).where(User.username == "user1").values(telegram_chat_id="2"))
        await db.commit()
    now = clock.now().astimezone(LOCAL)
    start, end = (now - timedelta(hours=1)).strftime("%H:%M"), (now + timedelta(hours=1)).strftime("%H:%M")
    assert (await client.patch("/api/me/quiet-hours", headers=user, json={"start": start, "end": start})).status_code == 422
    assert (await client.patch("/api/me/quiet-hours", headers=user, json={"start": start})).status_code == 422
    assert (await client.patch("/api/me/quiet-hours", headers=user, json={"start": start, "end": end})).json()["quiet_hours"] == {"start": start, "end": end}
    jobs = Jobs()

    def alert(severity, title):
        return {"kind": "alert", "severity": severity, "ts": iso(clock.now()), "recipients": {"roles": ["user"]},
                "details": {"title_en": title, "title_km": title, "names": {}}}

    for severity, title in (("warning", "pH high"), ("info", "Dose done"), ("critical", "Pump stopped")):
        await worker.deliver_alert({"redis": jobs}, alert(severity, title))
    assert ["Pump stopped" in job[2] for job in jobs.jobs] == [True]
    assert await worker.flush_quiet({"redis": jobs}) == 0  # still quiet

    clock.shift += timedelta(hours=2)
    assert await worker.flush_quiet({"redis": jobs}) == 1
    summary = jobs.jobs[-1][2]
    assert "2 messages" in summary and "pH high" in summary and "Dose done" in summary
    assert await worker.flush_quiet({"redis": jobs}) == 0

    assert (await client.patch("/api/me/quiet-hours", headers=user, json={})).json()["quiet_hours"] is None
    await worker.deliver_alert({"redis": jobs}, alert("info", "Later"))
    assert "Later" in jobs.jobs[-1][2]


def test_quiet_hours_over_midnight_and_long_summaries():
    def at(hour):
        return clock.now().astimezone(LOCAL).replace(hour=hour, minute=0)

    assert [quiet_now("22:00", "06:00", at(h)) for h in (21, 22, 3, 6)] == [False, True, True, False]
    assert not quiet_now(None, None, at(3))
    parts = summaries(["x" * 1500] * 5, "km")
    assert len(parts) == 3 and all(len(p) <= 4096 for p in parts) and "5" in parts[0]


async def test_failed_sends_are_retried_for_a_day(env, telegram):
    ctx, now = {"http": None, "job_try": 1}, clock.now().timestamp()
    telegram.error = httpx.ConnectError("no internet")
    delays = []
    for attempt in (1, 3, 20):
        with pytest.raises(Retry) as caught:
            await worker.send_telegram({**ctx, "job_try": attempt}, "1", "x", now)
        delays.append(caught.value.defer_score / 1000)
    assert delays == [5, 20, 240]
    telegram.error, telegram.status = None, 429
    with pytest.raises(Retry) as caught:
        await worker.send_telegram(ctx, "1", "x", now)
    assert caught.value.defer_score == 8000
    telegram.status = 200
    assert await worker.send_telegram(ctx, "1", "x", now) == "sent"
    assert await worker.send_telegram(ctx, "1", "x", now - 86401) == "expired"


async def test_link_code_works_once_and_strangers_learn_nothing(client, user, telegram):
    ctx = {"http": None, "redis": Jobs()}
    code = (await client.post("/api/me/telegram-link", headers=user)).json()["code"]
    assert 595 <= await get_redis().ttl(f"tg:link:{code}") <= 600

    async def message(text, chat=55):
        telegram.sent.clear()
        await worker.handle_update(ctx, {"update_id": 1, "message": {"text": text, "chat": {"id": chat, "type": "private"}}})
        return [m["text"] for m in telegram.sent]

    assert await message("hello") == [] and await message("/status") == []
    assert "linked" in (await message(f"/start {code}"))[0]
    assert (await client.get("/api/me", headers=user)).json()["telegram_linked"]
    assert "not valid" in (await message(f"/start {code}", 66))[0]
    await client.delete("/api/me/telegram-link", headers=user)
    assert not (await client.get("/api/me", headers=user)).json()["telegram_linked"]


async def test_retention_removes_only_old_entries(env):
    async with SessionLocal() as db:
        for days in (10, 364, 366):
            db.add(EventLog(id=uuid.uuid4(), ts=clock.now() - timedelta(days=days), event_type="old"))
        await db.commit()
    await worker.prune({})
    async with SessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(EventLog).where(EventLog.event_type == "old")) == 2
