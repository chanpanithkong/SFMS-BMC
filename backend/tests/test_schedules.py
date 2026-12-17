"""FR-SCHED: the worker side (`find_due`) and the backend side (`take_due`) together, with simulated nodes."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import EventLog
from app.services import schedules
from app.services.alerts import engine
from app.services.clock import clock, iso
from app.services.health import system_health, watch_health
from app.services.runtime import runtime
from app.services.schedules import LOCAL, find_due, occurrences, take_due

EVERY_DAY = [1, 2, 3, 4, 5, 6, 7]


async def run_once():
    """One second of both services."""
    found = await find_due()
    await take_due()
    await asyncio.gather(*schedules.running)
    return found


def at(minutes):
    """A set time some minutes from now, and the seconds until then."""
    now = clock.now().astimezone(LOCAL)
    due = now.replace(second=0, microsecond=0) + timedelta(minutes=minutes)
    return due.strftime("%H:%M"), (due - now).total_seconds()


async def create(client, headers, part, minutes=2, status=201, **body):
    time_local, wait = at(minutes)
    answer = await client.post("/api/schedules", headers=headers, json={"device_id": part, "action": "on", "days_of_week": EVERY_DAY, "time_local": time_local, **body})
    assert answer.status_code == status, answer.text
    return answer.json(), wait


async def results():
    async with SessionLocal() as db:
        return list(await db.scalars(select(EventLog).where(EventLog.event_type == "schedule.result").order_by(EventLog.ts)))


def shift(seconds):
    clock.shift += timedelta(seconds=seconds)


# ---- times ----
def plan(time_local, *days):
    return SimpleNamespace(time_local=time_local, days_of_week=list(days))


def test_next_times_cross_the_week():
    after = datetime(2026, 12, 18, 0, 0, tzinfo=timezone.utc)  # Friday 07:00 in Phnom Penh
    times = occurrences(plan("06:30", 1, 5, 7), after)
    assert [next(times).astimezone(LOCAL).strftime("%a %d %H:%M") for _ in range(5)] == ["Sun 20 06:30", "Mon 21 06:30", "Fri 25 06:30", "Sun 27 06:30", "Mon 28 06:30"]
    assert next(occurrences(plan("07:00", 5), after)) == after + timedelta(days=7)  # exactly now is in the past
    assert next(occurrences(plan("07:01", 5), after)) == after + timedelta(minutes=1)


# ---- create, change, delete ----
async def test_validation(client, user, admin, make_house, make_zone, make_coop):
    _, _, _, part = await make_house()
    _, _, _, coop = await make_coop()
    for bad, field in (({"days_of_week": []}, "days_of_week"), ({"days_of_week": [0]}, "days_of_week"), ({"days_of_week": [8]}, "days_of_week"),
                       ({"time_local": "24:00"}, "time_local"), ({"time_local": "7:00"}, "time_local"), ({"action": "blink"}, "action"),
                       ({"duration_sec": 5}, "duration_sec"), ({"action": "auto"}, "action"), ({"params": {"x": 1}}, "params")):
        answer, _ = await create(client, user, part["Lamp"], status=422, **bad)
        assert field in answer["details"], answer
    assert (await client.post("/api/schedules", headers=user, json={})).status_code == 422
    hydro = (await client.get(f"/api/devices/{(await make_zone())[1]}", headers=admin)).json()["children"]
    for child in hydro:
        await create(client, admin, child["id"], status=422)
    for bad in ({}, {"duration_sec": 1801}):  # high power: mandatory, and within the device limit
        answer, _ = await create(client, admin, part["Cooker"], status=422, accept_unattended=True, **bad)
        assert "duration_sec" in answer["details"]
    made, _ = await create(client, user, coop["Exhaust fan"])
    assert made["duration_sec"] == 3600  # the default override time


async def test_strong_appliances_are_for_admins_who_accept_the_warning(client, user, admin, make_house):
    _, _, _, part = await make_house()
    body = {"duration_sec": 600}
    await create(client, user, part["Cooker"], status=403, accept_unattended=True, **body)
    answer, _ = await create(client, admin, part["Cooker"], status=428, **body)
    assert answer["code"] == "unattended_warning"
    made, _ = await create(client, admin, part["Cooker"], accept_unattended=True, **body)
    url = f"/api/schedules/{made['id']}"
    assert (await client.patch(url, headers=user, json={"is_enabled": False})).status_code == 403
    assert (await client.delete(url, headers=user)).status_code == 403
    assert (await client.patch(url, headers=admin, json={"is_enabled": False})).json()["next"] == []
    async with SessionLocal() as db:
        row = await db.scalar(select(EventLog).where(EventLog.event_type == "schedule.created"))
    assert row.details["unattended_accepted"] and row.actor_id and row.source_ip


async def test_conflict_is_named_and_can_be_accepted(client, user, make_house):
    _, _, _, part = await make_house()
    base = {"device_id": part["Lamp"], "days_of_week": [1], "time_local": "00:00", "action": "on"}
    first = (await client.post("/api/schedules", headers=user, json=base)).json()

    async def other(**body):
        return await client.post("/api/schedules", headers=user, json={**base, "action": "off", **body})

    answer = await other(days_of_week=[7], time_local="23:59")  # across midnight and the week
    assert answer.status_code == 409 and answer.json()["details"]["schedule_id"] == first["id"] and answer.json()["details"]["time_local"] == "00:00"
    assert (await other(time_local="00:02")).status_code == 201 and (await other(days_of_week=[2])).status_code == 201
    assert (await other(device_id=part["Fan"])).status_code == 201 and (await other(action="on", time_local="00:01", accept_conflict=True)).status_code == 201
    answer = await other(time_local="00:01", is_enabled=False)
    assert answer.status_code == 201
    assert (await client.patch(f"/api/schedules/{answer.json()['id']}", headers=user, json={"is_enabled": True})).status_code == 409


async def test_change_and_delete(client, user, viewer, make_house):
    _, _, _, part = await make_house()
    made, _ = await create(client, user, part["Lamp"])
    assert len(made["next"]) == 5 and made["last"] is None
    url = f"/api/schedules/{made['id']}"
    changed = (await client.patch(url, headers=user, json={"time_local": "06:15", "days_of_week": [3, 1, 3], "duration_sec": 900})).json()
    assert (changed["time_local"], changed["days_of_week"], changed["duration_sec"], changed["action"]) == ("06:15", [1, 3], 900, "on")
    assert (await client.patch(url, headers=user, json={"time_local": None})).status_code == 422
    assert [s["id"] for s in (await client.get("/api/schedules", headers=viewer)).json()] == [made["id"]]
    assert (await client.delete(url, headers=user)).status_code == 204 and (await client.get("/api/schedules", headers=viewer)).json() == []
    async with SessionLocal() as db:
        kinds = [e.event_type for e in await db.scalars(select(EventLog).where(EventLog.event_type.like("schedule.%")).order_by(EventLog.ts))]
    assert kinds == ["schedule.created", "schedule.changed", "schedule.deleted"]


async def test_schedules_go_with_their_device(client, user, admin, make_house):
    _, node, _, part = await make_house()
    await create(client, user, part["Lamp"])
    await create(client, user, part["Fan"])
    assert (await client.delete(f"/api/admin/devices/{node}/parts/{part['Lamp']}", headers=admin)).status_code == 200
    assert len((await client.get("/api/schedules", headers=user)).json()) == 1
    assert (await client.delete(f"/api/admin/devices/{node}", headers=admin)).status_code == 204
    assert (await client.get("/api/schedules", headers=user)).json() == []


# ---- execution ----
async def test_runs_on_time_once_and_ends_by_itself(client, user, make_house, env):
    _, _, sim, part = await make_house()
    made, wait = await create(client, user, part["Lamp"], duration_sec=90)
    await run_once()
    shift(wait - 4)  # real time also passes while this test runs, so both checks keep some seconds free
    assert await run_once() == 0 and not sim.outputs["lamp_1"]["on"]
    shift(4)
    assert await run_once() == 1 and sim.outputs["lamp_1"]["on"]
    assert await run_once() == 0
    row, = await results()
    assert row.result == "success" and row.details["schedule_id"] == made["id"] and row.actor_type == "schedule"
    late = row.ts - datetime.fromisoformat(row.details["due"].replace("Z", "+00:00"))
    assert timedelta(0) <= late <= timedelta(seconds=5)
    await env.advance(91)  # no second command is needed
    assert not sim.outputs["lamp_1"]["on"]
    listed = (await client.get("/api/schedules", headers=user)).json()[0]
    assert listed["last"]["result"] == "success"


async def test_twenty_worker_restarts_give_one_command(client, user, make_house, env):
    _, _, _, part = await make_house()
    _, wait = await create(client, user, part["Lamp"])
    await run_once()
    old = await get_redis().get(schedules.CURSOR)
    await env.advance(wait + 1)
    before = sum(t.endswith("/cmd") for t, *_ in env.sent)
    for _ in range(20):
        await find_due()
        await get_redis().set(schedules.CURSOR, old)  # the worker stopped before it could save its position
    await run_once()
    assert sum(t.endswith("/cmd") for t, *_ in env.sent) == before + 1 and len(await results()) == 1


async def test_lost_redis_data_does_not_repeat_a_command(client, user, make_house, env):
    _, _, _, part = await make_house()
    _, wait = await create(client, user, part["Lamp"])
    await run_once()
    old = await get_redis().get(schedules.CURSOR)
    await env.advance(wait + 1)
    await run_once()
    await get_redis().flushall()
    await get_redis().set(schedules.CURSOR, old)
    assert await run_once() == 1 and len(await results()) == 1


async def test_late_occurrences_are_missed(client, user, make_house, env):
    _, _, sim, part = await make_house()
    _, wait = await create(client, user, part["Lamp"])
    await create(client, user, part["Fan"], minutes=9)
    await run_once()
    await env.advance(wait + 480, step=10)  # both services were stopped; the fan was due 60 s ago
    await run_once()
    assert {str(r.device_id): r.result for r in await results()} == {part["Lamp"]: "missed", part["Fan"]: "success"}
    assert not sim.outputs["lamp_1"]["on"]


async def test_a_new_or_changed_schedule_never_runs_for_the_past(client, user, make_house, env):
    _, _, _, part = await make_house()
    await run_once()
    await env.advance(70)
    made, _ = await create(client, user, part["Lamp"], minutes=0)
    later, wait = await create(client, user, part["Fan"], minutes=3)
    await run_once()
    assert (await client.patch(f"/api/schedules/{later['id']}", headers=user, json={"is_enabled": False})).status_code == 200
    await env.advance(wait + 5)
    assert (await client.patch(f"/api/schedules/{later['id']}", headers=user, json={"is_enabled": True})).status_code == 200
    await run_once()
    assert await results() == []


@pytest.mark.parametrize("situation,expected", [("offline", "device_offline"), ("silent", "timeout"), ("maintenance", "skipped"), ("hot", "rejected"), ("disabled", "skipped")])
async def test_each_result_and_its_alert(client, user, admin, make_coop, env, titles, situation, expected):
    _, node, sim, part = await make_coop()
    sim.model = False
    _, wait = await create(client, user, part["Exhaust fan"], action="off")
    await run_once()
    if situation == "hot":
        sim.air["temperature"] = 33
    elif situation == "maintenance":
        await client.post(f"/api/admin/devices/{node}/maintenance", headers=admin, json={"minutes": 30})
    elif situation == "disabled":
        await client.patch(f"/api/admin/devices/{node}", headers=admin, json={"is_enabled": False})
    await env.advance(wait + 1)
    if situation == "silent":
        sim.faults = {"no_ack"}
    elif situation == "offline":
        await runtime.handle("shf/v1/coop-1/status", json.dumps({"v": 1, "status": "offline"}).encode())
    await run_once()
    row, = await results()
    assert row.result == expected
    assert titles().count("Scheduled action failed") == (0 if expected == "skipped" else 1)
    if situation == "hot":
        assert row.details["reason"] == "failsafe_active"


async def test_failure_of_a_lamp_gives_no_alert_and_success_closes_one(client, user, admin, make_house, env, titles):
    _, _, sim, part = await make_house()
    _, wait = await create(client, user, part["Lamp"])
    await create(client, admin, part["Cooker"], duration_sec=600, accept_unattended=True)
    await create(client, admin, part["Cooker"], minutes=5, duration_sec=600, accept_unattended=True)
    await run_once()
    await env.advance(wait + 1)
    sim.faults = {"no_ack"}
    await run_once()
    assert titles() == ["Scheduled action failed"] and [a.subject.names["device_en"] for a in engine.active.values()] == ["Cooker"]
    sim.faults = set()
    await env.advance(180)
    await run_once()
    assert titles("recovery") == ["Scheduled action failed"]


async def test_no_schedules_while_the_clock_is_not_set(client, user, make_house, env, titles, monkeypatch):
    _, _, _, part = await make_house()
    _, wait = await create(client, user, part["Lamp"])
    await run_once()
    await get_redis().delete("clock:synced")  # the Pi started again without Internet
    monkeypatch.setattr(schedules, "kernel_synchronised", lambda: False)
    await env.advance(wait + 5)
    assert await run_once() == 0 and await results() == []
    assert (await system_health())["services"]["clock"]["status"] == "critical"
    await watch_health(clock.now())
    assert "Server clock is not set" in titles()
    monkeypatch.setattr(get_settings(), "CLOCK_TRUSTED", True)
    assert await run_once() == 1
    monkeypatch.setattr(get_settings(), "CLOCK_TRUSTED", False)
    monkeypatch.setattr(schedules, "kernel_synchronised", lambda: True)
    await run_once()
    monkeypatch.setattr(schedules, "kernel_synchronised", lambda: False)  # Internet lost later: the clock is still good
    await run_once()
    assert (await system_health())["services"]["clock"]["status"] == "ok"
    await watch_health(clock.now())
    assert "Server clock is not set" in titles("recovery")


async def test_100_occurrences_start_within_five_seconds(client, user, make_house, env):
    _, _, _, part = await make_house()
    for minutes in range(2, 12):
        for _ in range(5):
            await create(client, user, part["Lamp"], minutes=minutes)
            await create(client, user, part["Fan"], minutes=minutes)
    for _ in range(13 * 60):
        shift(1)
        await run_once()
        runtime.nodes["house-1"].last_seen = clock.now()
        env.nodes["house-1"].tick(1)
    rows = await results()
    late = [(r.ts - datetime.fromisoformat(r.details["due"].replace("Z", "+00:00"))).total_seconds() for r in rows]
    assert len(rows) == 100 and all(0 <= x <= 5 for x in late) and iso(rows[0].ts)
