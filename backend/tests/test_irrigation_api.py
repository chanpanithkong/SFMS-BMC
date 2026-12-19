"""Irrigation zones through the API, with a simulated node (SRS section 3.9)."""
import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Device, EventLog
from app.services.clock import clock
from simulator.irrigation import IrrigationNode

PARTS = (
    {"type": "pump", "name_en": "Pump", "channel": "gpio23"},
    {"type": "main_valve", "name_en": "Main valve", "channel": "gpio22"},
    {"type": "float", "name_en": "Tank float", "channel": "gpio33"},
    {"type": "flow", "name_en": "Flow", "channel": "gpio26"},
    {"type": "moisture", "name_en": "Probe 1", "channel": "gpio34"},
    {"type": "moisture", "name_en": "Probe 2", "channel": "gpio35"},
    {"type": "bed", "name_en": "Tomatoes", "name_km": "ប៉េងប៉ោះ", "channel": "gpio16"},
    {"type": "bed", "name_en": "Beans", "channel": "gpio17"},
)


@pytest.fixture
def make_garden(client, admin, env):
    async def make(parts=PARTS, source="pump", number=1):
        zone = (await client.post("/api/admin/zones", headers=admin, json={"name_en": f"Garden {number}", "type": "irrigation"})).json()
        uid = f"garden-{number}"
        sim = env.nodes[uid] = IrrigationNode(uid, start=clock.now(), seed=number)
        answer = await client.post("/api/admin/devices", headers=admin,
                                   json={"device_uid": uid, "type": "irrigation_node", "zone_id": zone["id"], "name_en": "Garden node"})
        assert answer.status_code == 201, answer.text
        node = answer.json()
        for part in parts:
            added = await client.post(f"/api/admin/devices/{node['id']}/parts", headers=admin, json=part)
            assert added.status_code == 201, added.text
        if source == "pump":
            assert (await client.patch(f"/api/irrigation/zones/{zone['id']}/settings", headers=admin, json={"source": "pump"})).status_code == 200
        await env.advance(35)
        garden = (await client.get(f"/api/irrigation/zones/{zone['id']}", headers=admin)).json()
        return zone["id"], node["id"], sim, garden

    return make


def beds(garden):
    return {b["name_en"]: b for b in garden["beds"]}


async def garden_now(client, headers, zone):
    return (await client.get(f"/api/irrigation/zones/{zone}", headers=headers)).json()


async def records(kind="irrigation.irrigation"):
    async with SessionLocal() as db:
        return [e.details for e in await db.scalars(select(EventLog).where(EventLog.event_type == kind).order_by(EventLog.ts))]


async def test_garden_is_configured_by_settings(client, admin, viewer, make_garden):
    zone, _, sim, garden = await make_garden()
    assert garden["settings_applied"] and garden["settings"]["source"] == "pump" and sim.cfg["source"] == "pump"
    assert set(sim.channels) == {"pump", "main_valve", "float", "flow", "moisture_1", "moisture_2", "bed_1", "bed_2"}
    assert [b["key"] for b in garden["beds"]] == ["bed_1", "bed_2"] and garden["beds"][0]["name_km"] == "ប៉េងប៉ោះ"
    tomatoes = beds(garden)["Tomatoes"]["id"]
    change = {"beds": {tomatoes: {"mode": "moisture", "probe": "moisture_1", "start_pct": 30, "stop_pct": 50}}}
    answer = await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json=change)
    assert answer.status_code == 200, answer.text
    assert beds(answer.json())["Tomatoes"]["probe"]["key"] == "moisture_1"
    assert sim.cfg["beds"]["bed_1"]["mode"] == "moisture" and sim.cfg["beds"]["bed_1"]["probe"] == "moisture_1"
    listed = next(z for z in (await client.get("/api/zones", headers=viewer)).json() if z["id"] == zone)
    assert listed["type"] == "irrigation" and len(listed["irrigation"]["beds"]) == 2
    assert (await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=viewer, json={"rain_hold_h": 2})).status_code == 403


@pytest.mark.parametrize("change,field", [
    ({"beds": {"BEAN": {"mode": "moisture"}}}, None),  # a moisture mode needs a probe (FR-IRR-24)
    ({"beds": {"BEAN": {"probe": "moisture_9"}}}, None),  # not fitted
    ({"beds": {"BEAN": {"run_limit_min": 50, "daily_limit_min": 40}}}, None),
    ({"beds": {"BEAN": {"run_limit_min": 121}}}, None),
    ({"rain_hold_h": 49}, None),
])
async def test_wrong_settings_are_refused(client, admin, make_garden, change, field):
    zone, _, _, garden = await make_garden()
    bean = beds(garden)["Beans"]["id"]
    body = {k: ({bean: v["BEAN"]} if k == "beds" else v) for k, v in change.items()}
    assert (await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json=body)).status_code == 422


async def test_one_probe_for_one_bed(client, admin, make_garden):
    zone, _, _, garden = await make_garden()
    both = {b["id"]: {"probe": "moisture_1"} for b in garden["beds"]}
    answer = await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json={"beds": both})
    assert answer.status_code == 422 and "probe" in answer.json()["details"]


async def test_pump_needs_its_float(client, admin, make_garden):
    without = tuple(p for p in PARTS if p["type"] != "float")
    zone, node, _, _ = await make_garden(without, source="mains")
    answer = await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json={"source": "pump"})
    assert answer.status_code == 422 and "source" in answer.json()["details"]  # FR-IRR-23


async def test_parts_of_a_pump_zone_stay(client, admin, make_garden):
    zone, node, _, _ = await make_garden()
    found = (await client.get("/api/admin/devices", headers=admin)).json()["items"][0]["children"]
    float_id = next(p["id"] for p in found if p["type"] == "float")
    assert (await client.delete(f"/api/admin/devices/{node}/parts/{float_id}", headers=admin)).status_code == 422
    assert (await client.patch(f"/api/admin/devices/{node}", headers=admin, json={"parts": [{"id": float_id, "is_enabled": False}]})).status_code == 422


@pytest.mark.parametrize("part,code", [
    ({"type": "moisture", "name_en": "Probe", "channel": "gpio23"}, "validation_error"),  # pin already used
    ({"type": "moisture", "name_en": "Probe", "channel": "gpio16"}, "validation_error"),  # not an ADC1 pin (C-06)
    ({"type": "pump", "name_en": "Second pump", "channel": "gpio25"}, "too_many_outputs"),
    ({"type": "lamp", "name_en": "Lamp", "channel": "gpio25"}, "validation_error"),
])
async def test_wrong_parts_are_refused(client, admin, make_garden, part, code):
    _, node, _, _ = await make_garden()
    answer = await client.post(f"/api/admin/devices/{node}/parts", headers=admin, json=part)
    assert answer.json()["code"] == code


async def test_run_and_stop_a_bed(client, user, viewer, make_garden, env):
    zone, _, sim, garden = await make_garden()
    tomatoes = beds(garden)["Tomatoes"]["id"]
    assert (await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/run", headers=viewer, json={"duration_sec": 600})).status_code == 403
    assert (await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/run", headers=user, json={"duration_sec": 30})).status_code == 422
    answer = await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/run", headers=user, json={"duration_sec": 600})
    assert answer.status_code == 200, answer.text
    await env.advance(5)
    now = await garden_now(client, viewer, zone)
    assert beds(now)["Tomatoes"]["valve_on"] and beds(now)["Tomatoes"]["state"] == "watering" and now["status"]["pump"]
    assert (await client.post(f"/api/irrigation/zones/{zone}/stop-all", headers=user)).status_code == 200
    await env.advance(5)
    now = await garden_now(client, viewer, zone)
    assert not beds(now)["Tomatoes"]["valve_on"] and not now["status"]["pump"]
    run = (await records())[0]
    assert run["channel"] == "bed_1" and run["result"] == "stopped" and run["trigger"] == "manual"
    events = (await client.get(f"/api/irrigation/zones/{zone}/events", headers=viewer, params={"type": "irrigation"})).json()
    assert events["items"][0]["details"]["channel"] == "bed_1"


async def test_low_tank_and_no_flow_raise_alerts(client, user, make_garden, env, titles):
    zone, _, sim, garden = await make_garden()
    beans = beds(garden)["Beans"]["id"]
    sim.faults.add("no_flow")
    await client.post(f"/api/irrigation/zones/{zone}/beds/{beans}/run", headers=user, json={"duration_sec": 600})
    await env.advance(40)
    assert "No water flow while watering" in titles()
    sim.faults = {"tank_low"}
    await env.advance(10)
    assert "Water tank low" in titles()
    answer = await client.post(f"/api/irrigation/zones/{zone}/beds/{beans}/run", headers=user, json={"duration_sec": 600})
    assert answer.status_code == 409 and answer.json()["code"] == "tank_low"


async def test_a_leak_raises_and_clears_its_alert(client, admin, user, make_garden, env, titles):
    zone, _, sim, _ = await make_garden()
    title = "Water leak: flow while all valves are closed"
    sim.faults.add("leak")
    await env.advance(40)
    assert title not in titles()
    await env.advance(35)
    assert title in titles() and (await garden_now(client, user, zone))["status"]["leak"] is True
    active = {a["details"]["code"]: a for a in (await client.get("/api/alerts", headers=user)).json()["items"]}
    assert active["irrigation_leak"]["severity"] == "critical"
    rule = next(r for r in (await client.get("/api/admin/alert-rules", headers=admin)).json() if r["code"] == "irrigation_leak")
    assert (await client.delete(f"/api/admin/alert-rules/{rule['id']}", headers=admin)).status_code == 409
    sim.faults.clear()
    await env.advance(75)
    now = (await client.get("/api/alerts", headers=user)).json()["items"]
    assert "irrigation_leak" not in {a["details"]["code"] for a in now}
    assert (await garden_now(client, user, zone))["status"]["leak"] is False


async def test_moisture_that_does_not_rise(client, admin, user, make_garden, env, titles):
    zone, _, sim, garden = await make_garden()
    tomatoes = beds(garden)["Tomatoes"]["id"]
    await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin,
                       json={"beds": {tomatoes: {"probe": "moisture_1", "run_limit_min": 2, "daily_limit_min": 10}}})
    sim.faults.add("blocked")
    for _ in range(3):
        assert (await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/run", headers=user, json={"duration_sec": 120})).status_code == 200
        await env.advance(130, step=2.0)
    assert [r["result"] for r in await records()] == ["done"] * 3
    assert "Watering did not raise soil moisture" in titles() and "Bed valve or pipe may be blocked" in titles()
    assert beds(await garden_now(client, admin, zone))["Tomatoes"]["dry_runs"] == 3


async def test_probe_calibration(client, admin, user, make_garden, env):
    zone, _, sim, garden = await make_garden()
    tomatoes = beds(garden)["Tomatoes"]["id"]
    assert (await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/calibrate", headers=admin, json={"point": "dry"})).status_code == 422
    await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json={"beds": {tomatoes: {"probe": "moisture_1"}}})
    url = f"/api/irrigation/zones/{zone}/beds/{tomatoes}/calibrate"
    assert (await client.post(url, headers=user, json={"point": "dry"})).status_code == 403
    sim.soil["moisture_1"] = 0.0
    await env.advance(2)
    assert (await client.post(url, headers=admin, json={"point": "dry"})).status_code == 200
    sim.soil["moisture_1"] = 100.0
    await env.advance(2)
    answer = await client.post(url, headers=admin, json={"point": "wet"})
    assert answer.status_code == 200 and answer.json()["data"]["complete"]
    probe = beds(await garden_now(client, admin, zone))["Tomatoes"]["probe"]
    assert probe["calibrated_at"]
    async with SessionLocal() as db:
        stored = await db.get(Device, __import__("uuid").UUID(probe["id"]))
        assert stored.calibration["dry"] > stored.calibration["wet"]


async def test_beds_can_be_scheduled_but_the_pump_cannot(client, admin, user, make_garden):
    _, node, _, garden = await make_garden()
    tomatoes = beds(garden)["Tomatoes"]["id"]
    pump = next(p["id"] for p in garden["parts"] if p["type"] == "pump")
    body = {"action": "on", "days_of_week": [1, 3, 5], "time_local": "06:00"}
    assert (await client.post("/api/schedules", headers=user, json={**body, "device_id": tomatoes})).status_code == 422  # needs a duration
    assert (await client.post("/api/schedules", headers=user, json={**body, "device_id": tomatoes, "duration_sec": 900})).status_code == 201
    assert (await client.post("/api/schedules", headers=user, json={**body, "device_id": pump, "duration_sec": 900})).status_code == 422


async def test_one_node_per_garden(client, admin, make_garden):
    zone, _, _, _ = await make_garden()
    answer = await client.post("/api/admin/devices", headers=admin, json={"device_uid": "garden-9", "type": "irrigation_node", "zone_id": zone, "name_en": "Second"})
    assert answer.status_code == 409 and answer.json()["code"] == "zone_has_node"  # FR-IRR-21
    house = (await client.post("/api/admin/zones", headers=admin, json={"name_en": "House", "type": "house"})).json()
    answer = await client.post("/api/admin/devices", headers=admin, json={"device_uid": "garden-8", "type": "irrigation_node", "zone_id": house["id"], "name_en": "Wrong"})
    assert answer.status_code == 422


async def test_gardens_do_not_affect_each_other(client, user, viewer, make_garden, env, titles):
    """A low tank in one zone stops only that zone (FR-IRR-44)."""
    gardens = [await make_garden(number=n) for n in (1, 2, 3, 4)]
    for zone, _, _, garden in gardens:
        bed = garden["beds"][0]["id"]
        assert (await client.post(f"/api/irrigation/zones/{zone}/beds/{bed}/run", headers=user, json={"duration_sec": 600})).status_code == 200
    gardens[0][2].faults.add("tank_low")
    await env.advance(10)
    states = [beds(await garden_now(client, viewer, zone))["Tomatoes"]["state"] for zone, *_ in gardens]
    assert states[0] == "idle" and states[1:] == ["watering"] * 3
    assert titles().count("Water tank low") == 1


@pytest.mark.parametrize("situation,expected,reason", [("daily_limit", "rejected", "daily_limit"), ("rain", "skipped", "rain_hold"), ("ok", "success", None)])
async def test_scheduled_bed_runs(client, admin, user, make_garden, env, titles, situation, expected, reason):
    """A schedule waters within the bed's daily limit and waits after rain (FR-IRR-38, FR-IRR-41)."""
    from tests.test_schedules import create, results, run_once

    rain = ({"type": "rain", "name_en": "Rain", "channel": "gpio27"},) if situation == "rain" else ()
    zone, _, sim, garden = await make_garden(PARTS + rain)
    tomatoes = beds(garden)["Tomatoes"]["id"]
    await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json={"beds": {tomatoes: {"run_limit_min": 5, "daily_limit_min": 5}}})
    if situation == "daily_limit":  # today's 5 minutes are used up by hand
        await client.post(f"/api/irrigation/zones/{zone}/beds/{tomatoes}/run", headers=user, json={"duration_sec": 300})
        await env.advance(310, step=2.0)
    if situation == "rain":
        sim.faults.add("rain")
        await env.advance(30)
    _, wait = await create(client, user, tomatoes, minutes=2, duration_sec=300)
    await run_once()
    await env.advance(wait + 1)
    await run_once()
    row, = await results()
    assert row.result == expected and row.details.get("reason") == reason
    assert titles().count("Scheduled action failed") == (1 if expected == "rejected" else 0)
    if expected == "success":
        await env.advance(5)
        assert beds(await garden_now(client, user, zone))["Tomatoes"]["trigger"] == "schedule"


def test_next_timer_starts():
    """The next three starts across days, in Phnom Penh time; none for a moisture bed (FR-IRR-43)."""
    from datetime import datetime, timezone

    from app.services.irrigation import BedSettings, IrrigationSettings, next_runs
    from app.services.schedules import LOCAL

    friday_7 = datetime(2026, 12, 18, 0, 0, tzinfo=timezone.utc)  # Friday 07:00 in Phnom Penh
    bed = BedSettings(times=[{"at": "17:00", "days": [5, 1], "minutes": 5}, {"at": "06:30", "days": [7, 7], "minutes": 10}])
    assert bed.times[1].days == [7]
    assert [t.strftime("%a %H:%M") for t in next_runs(bed, friday_7, LOCAL)] == ["Fri 17:00", "Sun 06:30", "Mon 17:00"]
    assert next_runs(BedSettings(mode="moisture", probe="moisture_1", times=bed.times), friday_7, LOCAL) == []
    fallback = BedSettings(mode="moisture_timer", probe="moisture_1", times=bed.times)
    assert next_runs(fallback, friday_7, LOCAL) == []  # waters by moisture; the timer is only for a faulty probe (FR-IRR-36)
    assert len(next_runs(fallback, friday_7, LOCAL, probe_fault=True)) == 3
    for wrong in ({"at": "06:00", "days": [8], "minutes": 5}, {"at": "25:00", "days": [1], "minutes": 5}):
        with pytest.raises(ValueError):
            BedSettings(times=[wrong])
    with pytest.raises(ValueError):
        IrrigationSettings(source="pump", beds_at_once=2)


async def test_garden_shows_next_starts(client, admin, viewer, make_garden):
    zone, _, _, garden = await make_garden()
    herbs = beds(garden)["Beans"]["id"]
    every_day = {"times": [{"at": "06:00", "days": [1, 2, 3, 4, 5, 6, 7], "minutes": 10}]}
    assert (await client.patch(f"/api/irrigation/zones/{zone}/settings", headers=admin, json={"beds": {herbs: every_day}})).status_code == 200
    assert len(beds(await garden_now(client, viewer, zone))["Beans"]["next"]) == 3
