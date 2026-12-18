"""Hydroponics and alerts through the API, with simulated nodes behind a fake broker."""
import json
import time
import uuid
from datetime import timedelta

import pytest
from redis.exceptions import ConnectionError as RedisDown
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import EventLog, SensorReading
from app.services.alerts import engine
from app.services.clock import clock, iso
from app.services.hub import Connection, hub
from app.services.rules import BUILTINS
from app.services.runtime import runtime
from app.services.telegram import render, render_both
from app.worker import summarise

MIN = 60
OFFLINE = b'{"v":1,"status":"offline"}'


async def settings(client, admin, zone, **changes):
    return await client.patch(f"/api/hydroponics/zones/{zone}/settings", headers=admin, json=changes)


async def active(client, headers):
    return {a["details"]["code"]: a for a in (await client.get("/api/alerts", headers=headers)).json()["items"]}


# ---- ingestion and live view ----
async def test_zone_shows_live_values(client, viewer, make_zone):
    zone, _, _ = await make_zone()
    data = (await client.get(f"/api/hydroponics/zones/{zone}", headers=viewer)).json()
    node = data["node"]
    assert node["online"] and node["state"]["circulation"]["on"] and data["settings_applied"]
    assert {"ph", "ec", "solution_temp", "level"} <= set(node["readings"]) and data["level_litres"] > 0
    assert data["calibration"]["ph"]["due"] and data["name_km"] == "ធុង 1"


@pytest.mark.parametrize("topic,payload,reason", [
    ("shf/v1/hydro-1/telemetry", b"{bad", "malformed"),
    ("shf/v1/hydro-1/telemetry", b'{"v":2,"ts":"2026-01-01T00:00:00Z","readings":[]}', "malformed"),
    ("shf/v1/hydro-1/telemetry", b'{"v":1,"ts":"2026-01-01T00:00:00Z","readings":[{"metric":"ph","value":NaN}]}', "malformed"),
    ("shf/v1/hydro-1/state", b"\xff\xfe", "malformed"),
    ("shf/v1/hydro-1/telemetry", b" " * 5000, "too_large"),
    ("shf/v1/hydro-1/other", b"{}", "unknown_topic"),
    ("shf/v1/stranger/telemetry", b"{}", "unknown_node"),
])
async def test_bad_messages_are_counted_and_dropped(make_zone, topic, payload, reason):
    await make_zone()
    before = dict(runtime.nodes["hydro-1"].readings)
    await runtime.handle(topic, payload)
    assert runtime.rejected == {reason: 1} and runtime.nodes["hydro-1"].readings == before


async def test_readings_are_stored_once_per_minute_without_faults(client, viewer, make_zone, env):
    _, node, sim = await make_zone()
    await env.advance(10 * MIN, 5)
    sim.faults = {"ph_sensor"}
    await env.advance(5 * MIN, 5)
    await runtime.flush(everything=True)
    async with SessionLocal() as db:
        rows = await db.execute(select(SensorReading.metric, func.count(), func.count(SensorReading.ts.distinct())).group_by(SensorReading.metric))
        counts = {m: (a, b) for m, a, b in rows}
    assert counts["ec"][0] == counts["ec"][1] >= 14 and counts["ph"][0] <= counts["ec"][0] - 4
    url = f"/api/devices/{node}/readings"
    now = iso(clock.now() + timedelta(minutes=1))
    chart = (await client.get(url, headers=viewer, params={"interval": "5m", "metric": "ph,ec", "to": now})).json()["series"]
    assert set(chart) == {"ph", "ec"} and all(3 < p["value"] < 10 for p in chart["ph"])
    too_long = {"interval": "1m", "from": iso(clock.now() - timedelta(days=9)), "to": now}
    assert (await client.get(url, headers=viewer, params=too_long)).status_code == 422


async def test_hourly_summary_feeds_long_charts(client, viewer, make_zone, env):
    _, node, _ = await make_zone()
    await env.advance(125 * MIN, 10, 60)
    await runtime.flush(everything=True)
    assert await summarise({}) >= 4
    await summarise({})
    params = {"interval": "1h", "metric": "ec", "from": iso(clock.now() - timedelta(days=30)), "to": iso(clock.now() + timedelta(minutes=1))}
    points = (await client.get(f"/api/devices/{node}/readings", headers=viewer, params=params)).json()["series"]["ec"]
    assert len(points) >= 3 and len({p["ts"] for p in points}) == len(points)


async def test_events_are_stored_once_with_original_time(client, viewer, make_zone):
    zone, _, sim = await make_zone()
    sim._event("fault", {"reason": "test"})
    event = sim.nvs["events"].pop()
    event["ts"] = iso(clock.now() - timedelta(hours=2))
    for _ in range(2):
        await runtime.handle("shf/v1/hydro-1/event", json.dumps(event).encode())
    rows = (await client.get(f"/api/hydroponics/zones/{zone}/events?type=fault", headers=viewer)).json()
    assert rows["total"] == 1 and rows["items"][0]["ts"] == event["ts"]


# ---- commands ----
async def test_run_pause_and_refusals(client, user, make_zone, env):
    zone, _, sim = await make_zone()
    url = f"/api/hydroponics/zones/{zone}/circulation"
    assert (await client.post(url + "/pause", headers=user, json={"duration_sec": 600})).status_code == 200
    assert sim.reason == "paused"
    topic, body, qos, retain = env.sent[-1]
    assert topic == "shf/v1/hydro-1/cmd" and qos == 1 and retain is False
    assert {"v", "cmd_id", "issued_at", "expires_at", "channel", "action", "params"} == set(body)
    assert (await client.post(url + "/resume", headers=user)).status_code == 200 and sim.pump
    for path, body in (("/run", {}), ("/run", {"duration_sec": 59}), ("/run", {"duration_sec": 3601}), ("/pause", {"duration_sec": 1801})):
        assert (await client.post(url + path, headers=user, json=body)).status_code == 422
    sim.faults = {"tank_low"}
    sim.tick(1)
    answer = await client.post(url + "/run", headers=user, json={"duration_sec": 600})
    assert answer.status_code == 409 and answer.json()["code"] == "tank_low"


async def test_offline_and_silent_nodes(client, user, make_zone, env):
    zone, _, sim = await make_zone()
    url = f"/api/hydroponics/zones/{zone}/circulation/pause"
    sim.faults = {"no_ack"}
    answer = await client.post(url, headers=user, json={})
    assert answer.status_code == 504 and answer.json()["code"] == "timeout"
    await runtime.handle("shf/v1/hydro-1/status", OFFLINE)
    sent = len(env.sent)
    answer = await client.post(url, headers=user, json={})
    assert answer.status_code == 409 and answer.json()["code"] == "device_offline" and len(env.sent) == sent
    async with SessionLocal() as db:
        rows = (await db.scalars(select(EventLog).where(EventLog.event_type == "command").order_by(EventLog.ts))).all()
    assert [r.result for r in rows] == ["timeout", "device_offline"] and all(r.actor_id for r in rows)


async def test_manual_dose(client, admin, user, make_zone, env):
    zone, _, _ = await make_zone()
    url, body = f"/api/hydroponics/zones/{zone}/dose", {"channel": "ph_down", "duration_sec": 3, "confirmed": True}
    assert (await client.post(url, headers=user, json=body)).status_code == 403
    assert (await client.post(url, headers=admin, json=body)).json()["code"] == "dosing_lockout"
    await env.advance(600, 5)
    assert (await client.post(url, headers=admin, json={**body, "confirmed": False})).status_code == 422
    assert (await client.post(url, headers=admin, json={**body, "duration_sec": 11})).status_code == 422
    assert (await client.post(url, headers=admin, json=body)).status_code == 200
    await env.advance(5)
    event = (await client.get(f"/api/hydroponics/zones/{zone}/events?type=dose", headers=user)).json()["items"][0]["details"]
    assert (event["channel"], event["duration_ms"], event["trigger"]) == ("ph_down", 3000, "manual") and event["ph"]


async def test_calibration_stores_date_and_resets_reminder(client, admin, make_zone):
    zone, _, sim = await make_zone()
    url = f"/api/hydroponics/zones/{zone}/calibrate"

    async def step(point, probe="ph"):
        return await client.post(url, headers=admin, json={"probe": probe, "point": point})

    async def due():
        return (await client.get(f"/api/hydroponics/zones/{zone}", headers=admin)).json()["calibration"]["ph"]["due"]

    assert (await step("dry")).status_code == 422
    assert (await step("ph7")).json()["data"]["complete"] is False
    sim.faults = {"same_buffer"}
    assert (await step("ph4")).json()["code"] == "calibration_points_too_close"
    sim.faults = set()
    assert (await step("ph4")).json()["data"]["complete"]
    assert not await due()
    clock.shift += timedelta(days=29)
    assert not await due()
    clock.shift += timedelta(days=1, minutes=1)
    assert await due()


async def test_settings_are_versioned_sent_and_checked(client, admin, make_zone, env):
    zone, _, sim = await make_zone()
    answer = await settings(client, admin, zone, ph_min=5.8, programme_mode="interval")
    assert answer.status_code == 200 and answer.json()["settings_applied"] and sim.cfg["ph_min"] == 5.8
    assert env.sent[-1][0].endswith("/config") and env.sent[-1][3] is True
    version = sim.nvs["version"]
    for bad in ({"ph_min": 6.5}, {"ec_min": 2.0}, {"lockout_min": 4}, {"pulse_sec": 11}, {"night_on_min": 5}, {"unknown": 1}, {"max_interruption_min": 31}):
        assert (await settings(client, admin, zone, **bad)).status_code == 422, bad
    assert sim.nvs["version"] == version


async def test_enabling_dosing_again_clears_the_stop(client, admin, make_zone, env, titles):
    zone, _, sim = await make_zone()
    await settings(client, admin, zone, auto_ph=True, lockout_min=5)
    sim.nvs["no_effect"]["ph"] = 5
    await env.advance(40)
    assert "Dosing has no effect" in titles()
    await settings(client, admin, zone, auto_ph=True)
    assert sim.nvs["no_effect"]["ph"] == 0
    await env.advance(40)
    assert "Dosing has no effect" in titles("recovery")


# ---- alerts ----
@pytest.mark.parametrize("fault,title,hint", [
    ("ph_low", "pH too low", ""), ("ph_high", "pH too high", ""), ("ec_low", "EC too low", ""), ("ec_high", "EC too high", "Add water")])
async def test_range_warnings_after_ten_minutes(make_zone, env, titles, fault, title, hint):
    _, _, sim = await make_zone()
    sim.faults = {fault}
    await env.advance(9 * MIN, 5)
    assert title not in titles()
    await env.advance(2 * MIN, 5)
    assert titles().count(title) == 1
    alert = next(a for a in env.alerts if a["details"]["title_en"] == title)
    assert hint in render(alert, "en") and alert["severity"] == "warning"


@pytest.mark.parametrize("fault,title,severity", [
    ("tank_low", "Water tank low", "critical"), ("pump", "Pump is on but no flow", "critical"), ("battery_low", "Backup battery low", "critical"),
    ("battery_disconnected", "Backup battery disconnected", "critical"), ("ec_sensor", "Sensor fault", "warning"),
    ("temp_high", "Solution is too hot", "critical")])
async def test_faults_raise_and_recover(make_zone, env, titles, fault, title, severity):
    _, _, sim = await make_zone()
    sim.faults = {fault}
    await env.advance(60)
    assert next(a for a in env.alerts if a["details"]["title_en"] == title)["severity"] == severity
    sim.faults = set()
    await env.advance(80)
    assert titles("recovery").count(title) == 1


async def test_mains_loss_warns_after_a_minute(make_zone, env, titles):
    _, _, sim = await make_zone()
    sim.faults = {"mains_loss"}
    await env.advance(50)
    assert not titles()
    await env.advance(250)
    assert titles() == ["Mains power lost"]
    sim.faults = set()
    await env.advance(10)
    assert titles("recovery") == ["Mains power lost"] and sim.pump


@pytest.mark.parametrize("cause", ["tank_low", "offline", "pause", "maintenance"])
async def test_stopped_circulation_is_critical_after_15_minutes(client, admin, make_zone, env, titles, cause):
    zone, node, sim = await make_zone()
    if cause == "pause":
        await client.post(f"/api/hydroponics/zones/{zone}/circulation/pause", headers=admin, json={"duration_sec": 1800})
    elif cause == "maintenance":
        assert (await client.post(f"/api/admin/devices/{node}/maintenance", headers=admin, json={"minutes": 30})).status_code == 200
    else:
        sim.faults = {cause}
    await env.advance(14.8 * MIN, 5)
    assert "Circulation stopped too long" not in titles()
    await env.advance(2 * MIN, 5)
    assert titles().count("Circulation stopped too long") == 1


async def test_interval_off_time_is_not_an_interruption(client, admin, make_zone, env, titles):
    zone, _, _ = await make_zone()
    await settings(client, admin, zone, programme_mode="interval", day_on_min=1, day_off_min=30)
    await env.advance(90 * MIN, 5)
    assert not titles()


async def test_repeats_follow_the_cooldown_and_stop_after_ack(client, make_zone, env, titles):
    from tests.conftest import login

    _, _, sim = await make_zone()
    redis = get_redis()

    async def wait(minutes):
        """Expire the Redis cooldown keys together with the test clock."""
        for _ in range(minutes):
            await env.advance(60, 5)
            for key in await redis.keys("alert:cooldown:*"):
                left = await redis.ttl(key) - 60
                await (redis.expire(key, left) if left > 0 else redis.delete(key))

    sim.faults = {"tank_low", "ec_sensor"}
    await wait(35)
    assert titles().count("Water tank low") == 4 and titles().count("Sensor fault") == 2
    user = await login(client, "user1")
    item = (await active(client, user))["tank_low"]
    assert (await client.post(f"/api/alerts/{item['id']}/ack", headers=user)).status_code == 200
    await wait(15)
    assert titles().count("Water tank low") == 4
    assert (await active(client, user))["tank_low"]["acked_by"] == "User"
    sim.faults = set()
    await wait(3)
    assert "tank_low" not in await active(client, user)
    past = (await client.get("/api/alerts?status=past", headers=user)).json()["items"]
    assert any(a["details"]["code"] == "tank_low" and a["cleared_at"] for a in past)


async def test_offline_alert_after_two_minutes(client, viewer, make_zone, env, titles):
    _, node, sim = await make_zone()
    sim.faults = {"offline"}
    await runtime.handle("shf/v1/hydro-1/status", OFFLINE)
    assert (await client.get(f"/api/devices/{node}", headers=viewer)).json()["online"] is False
    await env.advance(100)
    assert not titles()
    await env.advance(50)
    assert titles() == ["Device offline"]
    sim.faults = set()
    await env.advance(30)
    assert titles("recovery") == ["Device offline"]


async def test_silent_node_becomes_offline(make_zone, env):
    _, _, sim = await make_zone()
    sim.faults = {"offline"}
    await env.advance(100)
    assert runtime.nodes["hydro-1"].online
    await env.advance(30)
    assert not runtime.nodes["hydro-1"].online


async def test_five_lost_nodes_give_one_message(make_zone, env, titles):
    sims = [(await make_zone(n, online=False))[2] for n in range(1, 7)]
    await env.advance(35)
    for n, sim in enumerate(sims[:5], 1):
        sim.faults = {"offline"}
        await runtime.handle(f"shf/v1/hydro-{n}/status", OFFLINE)
        await env.advance(8)
    await env.advance(6 * MIN, 5)
    assert titles() == ["Several devices offline"] and env.alerts[0]["details"]["count"] == 5
    for sim in sims:
        sim.faults = set()
    await env.advance(40)
    assert titles("recovery") == ["Several devices offline"]


async def test_losses_spread_over_time_are_reported_one_by_one(make_zone, env, titles):
    sims = [(await make_zone(n, online=False))[2] for n in range(1, 6)]
    await env.advance(35)
    for n, sim in enumerate(sims, 1):
        sim.faults = {"offline"}
        await runtime.handle(f"shf/v1/hydro-{n}/status", OFFLINE)
        await env.advance(30)
    await env.advance(5 * MIN, 5)
    assert titles().count("Device offline") == 5 and "Several devices offline" not in titles()


async def test_broker_loss_gives_one_message(make_zone, env, titles):
    sims = [(await make_zone(n, online=False))[2] for n in range(1, 7)]
    await env.advance(35)
    runtime.broker(False)
    for sim in sims:
        sim.faults = {"offline"}
    await env.advance(10 * MIN, 5)
    assert titles() == ["Message broker not available"]
    runtime.broker(True)
    for sim in sims:
        sim.faults = set()
    await env.advance(60)
    assert titles() == ["Message broker not available"]


async def test_zones_are_independent(client, admin, make_zone, env):
    zones = [await make_zone(n) for n in range(1, 5)]
    sims = [z[2] for z in zones]
    await env.advance(600, 5)
    sims[0].faults, sims[1].faults = {"tank_low"}, {"ph_sensor"}
    await client.post(f"/api/hydroponics/zones/{zones[2][0]}/circulation/pause", headers=admin, json={})
    await env.advance(35)
    assert [s.pump for s in sims] == [False, True, False, True]
    dose = {"channel": "ph_up", "duration_sec": 2, "confirmed": True}
    assert (await client.post(f"/api/hydroponics/zones/{zones[3][0]}/dose", headers=admin, json=dose)).status_code == 200
    await env.advance(5)
    assert [s.nvs["used_ms"]["ph_up"] for s in sims] == [0, 0, 0, 2000]
    overview = (await client.get("/api/zones?type=hydroponic", headers=admin)).json()
    assert [z["hydro"]["node"]["state"]["tank"] for z in overview] == ["low", "ok", "ok", "ok"]


async def test_open_alerts_survive_a_backend_restart(make_zone, env, titles):
    _, _, sim = await make_zone()
    sim.faults = {"tank_low"}
    await env.advance(10)
    enqueue = engine.enqueue
    engine.__init__()
    engine.enqueue = enqueue
    await engine.start()
    assert len(engine.active) == 1
    sim.faults = set()
    await env.advance(70)
    assert titles() == ["Water tank low"] and titles("recovery") == ["Water tank low"]


async def test_alerts_work_without_redis_and_are_sent_later(client, user, make_zone, env, titles, monkeypatch):
    _, _, sim = await make_zone()
    real, enqueue = get_redis().set, engine.enqueue

    async def down(*_a, **_k):
        raise RedisDown("down")

    monkeypatch.setattr(get_redis(), "set", down)
    engine.enqueue = down
    sim.faults = {"tank_low"}
    await env.advance(60)
    assert "tank_low" in await active(client, user) and not titles()
    monkeypatch.setattr(get_redis(), "set", real)
    engine.enqueue = enqueue
    await env.advance(10)
    assert "Water tank low" in titles()


async def test_threshold_rule_hold_margin_and_delete(client, admin, make_zone, env, titles):
    zone, _, sim = await make_zone()
    sim.random.gauss = lambda *_: 0.0
    body = {"name_km": "កម្រិតទឹកទាប", "metric": "level", "operator": "<", "threshold": 50, "clear_margin": 5, "hold_sec": 60, "severity": "info", "zone_id": zone}
    rule = (await client.post("/api/admin/alert-rules", headers=admin, json=body)).json()
    assert rule["name_en"] == "កម្រិតទឹកទាប" and rule["cooldown_sec"] == 1800

    async def level(value, seconds):
        sim.water["level"] = value
        await env.advance(seconds)

    await level(45, 45)
    await level(60, 60)
    assert not titles()
    await level(45, 100)
    assert len(titles()) == 1
    await level(52, 60)
    assert not titles("recovery")
    await level(56, 60)
    assert len(titles("recovery")) == 1
    assert (await client.delete(f"/api/admin/alert-rules/{rule['id']}", headers=admin)).status_code == 204


async def test_builtin_rules_can_be_changed_not_deleted(client, admin):
    rules = {r["code"]: r for r in (await client.get("/api/admin/alert-rules", headers=admin)).json()}
    url = f"/api/admin/alert-rules/{rules['ph_low']['id']}"
    assert (await client.delete(url, headers=admin)).json()["code"] == "builtin_rule"
    changed = (await client.patch(url, headers=admin, json={"hold_sec": 300, "operator": ">", "threshold": 2})).json()
    assert (changed["hold_sec"], changed["operator"], changed["threshold"]) == (300, "<", None)
    offline = f"/api/admin/alert-rules/{rules['node_offline']['id']}"
    assert (await client.patch(offline, headers=admin, json={"hold_sec": 30})).status_code == 422


def test_every_template_has_all_fields_in_both_languages():
    names = {"zone_en": "Tank <1>", "zone_km": "ធុង ១", "device_en": "Node", "device_km": "ឧបករណ៍"}
    for rule in BUILTINS:
        details = {"title_en": rule.name_en, "title_km": rule.name_km, "hint_en": rule.hint_en, "hint_km": rule.hint_km, "names": names,
                   "value": 7.1, "threshold": 6.5, "unit": "pH", "operator": ">"}
        payload = {"kind": "alert", "severity": rule.severity, "ts": "2026-12-17T01:30:00Z", "details": details}
        en, km = render(payload, "en"), render(payload, "km")
        for part in (rule.name_en, "Tank &lt;1&gt;", "7.1 pH", "6.5 pH", "08:30 (GMT+7)"):
            assert part in en
        for part in (rule.name_km, "ធុង ១", "7.1 pH", "6.5 pH", "08:30 (GMT+7)"):
            assert part in km
        assert en in render_both(payload) and km in render_both(payload)


# ---- live events and load ----
async def test_live_events_reach_open_sockets(make_zone, env):
    conn = Connection(None, uuid.uuid4(), "f")
    hub.connections.add(conn)
    _, _, sim = await make_zone()
    sim.faults = {"tank_low"}
    await env.advance(5)
    seen = {json.loads(conn.queue.get_nowait())["event"] for _ in range(conn.queue.qsize())}
    assert {"device.status", "device.state", "sensor.reading", "hydro.circulation", "alert.raised"} <= seen


async def test_message_burst(make_zone):
    """1,000 messages without loss, well above 50 per second (short form of NFR-PERF-04)."""
    await make_zone()
    start = time.perf_counter()
    for n in range(1000):
        body = {"v": 1, "ts": iso(clock.now()), "readings": [{"metric": "ph", "value": 6.0 + n % 10 / 100}]}
        await runtime.handle("shf/v1/hydro-1/telemetry", json.dumps(body).encode())
    assert 1000 / (time.perf_counter() - start) > 100 and not runtime.rejected


async def test_topup_parts_start_disabled_and_a_timeout_raises_a_critical_alert(client, admin, user, make_zone, env):
    zone, node, sim = await make_zone()
    parts = {p["type"]: p for p in next(d for d in (await client.get("/api/admin/devices", headers=admin)).json()["items"] if d["id"] == node)["children"]}
    assert not parts["topup_valve"]["is_enabled"] and not parts["high_level"]["is_enabled"]
    assert (await client.patch(f"/api/hydroponics/zones/{zone}/settings", headers=admin, json={"auto_topup": True})).status_code == 200
    await env.advance(2)
    assert sim.cfg["auto_topup"] and sim.topup_state() == "off"  # not fitted yet
    body = {"parts": [{"id": parts[k]["id"], "is_enabled": True} for k in ("topup_valve", "high_level")]}
    assert (await client.patch(f"/api/admin/devices/{node}", headers=admin, json=body)).status_code == 200
    await env.advance(2)
    assert sim.topup_state() == "waiting"

    sim.nvs["topup_fault"] = True  # a fill reached 600 s
    await env.advance(35)
    assert "topup_fault" in await active(client, user)
    reset = sim.cfg["topup_reset"]
    assert (await client.patch(f"/api/hydroponics/zones/{zone}/settings", headers=admin, json={"auto_topup": True})).status_code == 200
    await env.advance(35)
    assert sim.cfg["topup_reset"] == reset + 1 and sim.topup_state() == "waiting"
    assert "topup_fault" not in await active(client, user)
