"""House control, poultry settings and their alerts, through the API with simulated nodes."""
import json

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import EventLog
from app.services.runtime import runtime


async def rows(event_type):
    async with SessionLocal() as db:
        return list(await db.scalars(select(EventLog).where(EventLog.event_type == event_type).order_by(EventLog.ts)))


async def outputs(client, headers, zone):
    found = next(z for z in (await client.get("/api/zones", headers=headers)).json() if z["id"] == zone)
    return {o["name_en"]: o for o in found.get("outputs") or found["poultry"]["outputs"]}


def send(client, headers, part, action, **body):
    return client.post(f"/api/devices/{part}/commands", headers=headers, json={"action": action, **body})


async def start(client, headers, part, **body):
    token = (await client.post(f"/api/devices/{part}/confirm", headers=headers)).json()["token"]
    return await send(client, headers, part, "on", token=token, **body)


# ---------------------------------------------------------------- house
async def test_lamp_shows_the_state_of_the_node(client, user, viewer, make_house):
    zone, _, sim, part = await make_house()
    lamp = (await outputs(client, viewer, zone))["Lamp"]
    assert lamp["on"] is False and lamp["online"] and lamp["state_ts"] and lamp["zone_id"] == zone and lamp["name_km"]
    assert (await send(client, user, part["Lamp"], "on")).status_code == 200
    assert (await outputs(client, viewer, zone))["Lamp"]["on"] is True and sim.outputs["lamp_1"]["on"]
    assert (await send(client, user, part["Lamp"], "off")).status_code == 200
    log = await rows("command")
    assert [str(e.device_id) for e in log] == [part["Lamp"]] * 2 and all(e.actor_id and e.source_ip for e in log)


async def test_offline_and_silent_nodes(client, user, make_house, env):
    zone, _, sim, part = await make_house()
    sim.faults = {"no_ack"}
    answer = await send(client, user, part["Lamp"], "on")
    assert answer.status_code == 504 and answer.json()["code"] == "timeout"
    await runtime.handle("shf/v1/house-1/status", json.dumps({"v": 1, "status": "offline"}).encode())
    sent = len(env.sent)
    answer = await send(client, user, part["Fan"], "on")
    assert answer.status_code == 409 and answer.json()["code"] == "device_offline" and len(env.sent) == sent
    assert [e.result for e in await rows("command")] == ["timeout", "device_offline"]


async def test_strong_appliance_needs_a_fresh_confirmation(client, user, admin, make_house, env):
    _, _, sim, part = await make_house()
    cooker = part["Cooker"]
    assert (await send(client, user, cooker, "on")).status_code == 428
    question = (await client.post(f"/api/devices/{cooker}/confirm", headers=user)).json()
    assert question["name_en"] == "Cooker" and question["max_runtime_sec"] == 1800 and 0 < await get_redis().ttl(f"confirm:{question['token']}") <= 30
    assert (await send(client, admin, cooker, "on", token=question["token"])).status_code == 428  # belongs to another person, and is now used
    assert (await send(client, user, cooker, "on", token=question["token"])).status_code == 428
    assert not sim.outputs["appliance_3"]["on"]
    token = (await client.post(f"/api/devices/{cooker}/confirm", headers=user)).json()["token"]
    await get_redis().delete(f"confirm:{token}")  # as after 30 s
    assert (await send(client, user, cooker, "on", token=token)).status_code == 428
    assert (await start(client, user, cooker, duration_sec=1801)).status_code == 422
    assert (await start(client, user, cooker, duration_sec=600)).status_code == 200 and sim.outputs["appliance_3"]["left"] == 600
    assert (await send(client, user, cooker, "off")).status_code == 200 and not sim.outputs["appliance_3"]["on"]
    assert (await client.post(f"/api/devices/{part['Lamp']}/confirm", headers=user)).status_code == 422


async def test_runtime_cutoff_raises_an_alert_until_the_next_command(client, user, admin, make_house, env, titles):
    zone, _, _, part = await make_house()
    await start(client, user, part["Cooker"])
    await env.advance(600)
    assert 1170 <= (await outputs(client, user, zone))["Cooker"]["remaining_sec"] <= 1800
    await start(client, user, part["Cooker"])  # never extends
    await env.advance(1210)
    cooker = (await outputs(client, user, zone))["Cooker"]
    assert not cooker["on"] and cooker["cutoff"] and titles() == ["Appliance stopped at its time limit"]
    alert = (await client.get("/api/alerts", headers=user)).json()["items"][0]
    assert alert["device_id"] == part["Cooker"] and alert["details"]["names"]["device_en"] == "Cooker"
    assert (await client.post(f"/api/alerts/{alert['id']}/ack", headers=user)).status_code == 200
    assert (await client.get("/api/alerts", headers=user)).json()["items"] == []  # it was about one event
    await start(client, user, part["Cooker"])
    await env.advance(1810)
    await start(client, user, part["Cooker"], duration_sec=60)
    assert (await client.get("/api/alerts", headers=user)).json()["items"] == []
    await env.advance(70)
    assert len(titles()) == 1  # a chosen duration is no cut-off; the second cut-off came within the cooldown


async def test_all_off_names_the_devices_that_failed(client, user, admin, make_house, make_coop, env):
    zone, _, sim, part = await make_house()
    coop, _, bird, _ = await make_coop(2)
    for name in ("Lamp", "Fan"):
        await send(client, user, part[name], "on")
    await start(client, user, part["Cooker"])
    answer = (await client.post(f"/api/zones/{zone}/all-off", headers=user)).json()
    assert {r["name_en"]: r["result"] for r in answer["results"]} == {"Lamp": "ok", "Fan": "ok"} and answer["failed"] == []
    assert sim.outputs["appliance_3"]["on"]  # only lamps and fans
    sim.faults = {"no_ack"}
    assert [r["result"] for r in (await client.post(f"/api/zones/{zone}/all-off", headers=user)).json()["failed"]] == ["timeout"] * 2
    assert (await client.post(f"/api/zones/{coop}/all-off", headers=user)).status_code == 404


async def test_admin_adds_changes_and_removes_outputs(client, admin, make_house, env):
    zone, node, sim, part = await make_house()
    url = f"/api/admin/devices/{node}/parts"
    good = {"type": "lamp", "name_en": "Porch", "channel": "gpio16"}
    for bad in ({"channel": "gpio34"}, {"channel": "gpio23"}, {"channel": "gpio6"}, {"channel": "i2c"}, {"button": "gpio23"}, {"button": "gpio16"},
                {"type": "ac"}, {"type": "appliance", "max_runtime_sec": 7201}, {"type": "appliance", "max_runtime_sec": 59}, {"name_en": ""}):
        assert (await client.post(url, headers=admin, json={**good, **bad})).status_code == 422, bad
    answer = await client.post(url, headers=admin, json={**good, "restore_last": True, "button": "gpio34"})
    assert answer.status_code == 201 and answer.json()["config_applied"]
    porch = next(c for c in answer.json()["children"] if c["name_en"] == "Porch")
    assert porch["restore_last"] and porch["button"] == "gpio34" and porch["safety_class"] == "standard"
    assert sim.cfg["outputs"]["lamp_4"] == {"kind": "lamp", "restore": True, "button": "gpio34"}

    async def patch(**values):
        return (await client.patch(f"/api/admin/devices/{node}", headers=admin, json={"parts": [values]})).status_code

    assert await patch(id=part["Cooker"], max_runtime_sec=7200) == 200 and sim.cfg["outputs"]["appliance_3"]["max_runtime_sec"] == 7200
    assert await patch(id=part["Cooker"], max_runtime_sec=30) == 422
    assert await patch(id=porch["id"], restore_last=False, button=None) == 200 and sim.cfg["outputs"]["lamp_4"] == {"kind": "lamp"}
    assert await patch(id=porch["id"], channel="gpio23") == 422
    assert (await client.delete(f"{url}/{porch['id']}", headers=admin)).status_code == 200 and "lamp_4" not in sim.outputs
    assert (await client.delete(f"{url}/{porch['id']}", headers=admin)).status_code == 404
    body = (await client.post(url, headers=admin, json=good)).json()
    assert "lamp_5" in sim.outputs and len(body["children"]) == 4  # a used name never returns
    for pin in (13, 14, 17, 18, 19, 21, 22, 26, 27, 32):
        assert (await client.post(url, headers=admin, json={**good, "channel": f"gpio{pin}"})).status_code == 201
    assert (await client.post(url, headers=admin, json={**good, "channel": "gpio33"})).json()["code"] == "too_many_outputs"
    config = next(b for t, b, *_ in reversed(env.sent) if t.endswith("/config"))
    assert len(json.dumps(config)) < 4096


async def test_button_press_reaches_the_web_app(client, viewer, make_house, env):
    zone, _, sim, _ = await make_house()
    sim.press("lamp_1")
    await env.deliver("house-1")
    lamp = (await outputs(client, viewer, zone))["Lamp"]
    assert lamp["on"] and lamp["source"] == "button" and [e.result for e in await rows("house.output")] == ["on"]


async def test_wrong_targets(client, user, make_house, make_coop, make_zone):
    _, node, _, part = await make_house()
    hydro = (await client.get(f"/api/devices/{(await make_zone())[1]}", headers=user)).json()["children"]
    assert (await send(client, user, node, "on")).status_code == 404
    for child in hydro:
        assert (await send(client, user, child["id"], "on")).status_code == 422
    assert (await send(client, user, part["Lamp"], "auto")).status_code == 422
    assert (await send(client, user, part["Lamp"], "on", duration_sec=59)).status_code == 422


# ---------------------------------------------------------------- poultry
async def test_coop_view_and_settings(client, admin, viewer, make_coop, env):
    zone, node, sim, _ = await make_coop()
    data = (await client.get(f"/api/poultry/zones/{zone}", headers=viewer)).json()
    assert set(data["node"]["readings"]) == {"temperature", "humidity", "brooder_temp", "water_temp"} and data["settings_applied"]
    assert [o["type"] for o in data["outputs"]] == ["fan", "heat_lamp", "lights"] and len(data["node"]["state"]["probes"]) == 2
    url = f"/api/poultry/zones/{zone}/settings"
    for bad in ({"fan_on": 25.9}, {"fan_on": 38.1}, {"fan_off": 31.6}, {"lamp_setpoint": 35.5}, {"light_hours": 24.5}, {"light_hours": -1}, {"lights_on": "5:00"},
                {"brooder_probe": "nonsense"}, {"brooding_enabled": True}, {"unknown": 1},
                {"brooding_steps": [{"day": 1, "setpoint": 33}, {"day": 1, "setpoint": 32}]}):
        assert (await client.patch(url, headers=admin, json=bad)).status_code == 422, bad
    for hours in (0, 24, 12.5):
        assert (await client.patch(url, headers=admin, json={"light_hours": hours})).json()["settings"]["light_hours"] == hours
    steps = [{"day": 8, "setpoint": 30}, {"day": 1, "setpoint": 33}]
    body = {"fan_on": 31, "fan_off": 30.5, "brooding_enabled": True, "brooding_start": "2026-12-01", "brooding_steps": steps}
    data = (await client.patch(url, headers=admin, json=body)).json()
    assert data["settings_applied"] and sim.cfg["fan_on"] == 31 and sim.cfg["brooding_steps"][0]["day"] == 1 and data["flock_day"] > 1
    assert sim.restart().cfg["fan_on"] == 31
    changes = (await rows("poultry.settings_changed"))[-1].details["changes"]
    assert changes["fan_on"] == {"from": 32.0, "to": 31.0}
    events = (await client.get(f"/api/poultry/zones/{zone}/events", headers=viewer)).json()
    assert events["items"] and {"settings_changed", "boot"} <= {e["type"] for e in events["items"]}


async def test_override_and_failsafe(client, user, make_coop, env, titles):
    zone, _, sim, part = await make_coop()
    sim.model = False
    assert (await send(client, user, part["Exhaust fan"], "on")).status_code == 200
    fan = (await outputs(client, user, zone))["Exhaust fan"]
    assert fan["on"] and fan["source"] == "override" and fan["remaining_sec"] == 3600
    assert (await send(client, user, part["Exhaust fan"], "auto")).status_code == 200 and not (await outputs(client, user, zone))["Exhaust fan"]["on"]
    for seconds in (59, 43201):
        assert (await send(client, user, part["Coop lights"], "off", duration_sec=seconds)).status_code == 422
    sim.air["temperature"] = 33
    await env.advance(40)
    answer = await send(client, user, part["Exhaust fan"], "off")
    assert answer.status_code == 409 and answer.json()["code"] == "failsafe_active" and answer.json()["message_km"]
    assert (await send(client, user, part["Heat lamp"], "on")).json()["code"] == "failsafe_active"
    assert titles() == ["Coop is too hot"]
    sim.air["temperature"] = 29
    await env.advance(40)
    assert titles("recovery") == ["Coop is too hot"]


@pytest.mark.parametrize("fault,title,metric", [
    ("ambient_sensor", "Coop air sensor not working", "temperature"), ("brooder_probe", "Brooder probe not working", "brooder_temp"),
    ("water_probe", "Sensor fault", "water_temp"),
])
async def test_each_sensor_fault_gives_one_alert(client, user, make_coop, env, titles, fault, title, metric):
    zone, node, sim, _ = await make_coop()
    sim.model, sim.faults = False, {fault}
    await env.advance(110)
    assert titles() == [title]
    data = (await client.get(f"/api/poultry/zones/{zone}", headers=user)).json()
    assert data["node"]["readings"][metric]["quality"] == "fault" and data["node"]["readings"][metric]["value"] is None
    sim.faults = set()
    await env.advance(40)
    assert titles("recovery") == [title]
    assert [e.result for e in await rows("poultry.failsafe")] == ([] if fault == "water_probe" else ["started", "ended"])


async def test_hot_brooder_and_missing_time(client, user, make_coop, env, titles):
    _, _, sim, _ = await make_coop()
    sim.model = False
    sim.probes[sorted(sim.probes)[0]] = 38.5
    await env.advance(40)
    assert titles() == ["Brooder is too hot"] and env.alerts[0]["severity"] == "critical"
    sim.time_valid = False
    await env.advance(140)
    assert titles()[-1] == "Device has no valid time"


async def test_poultry_parts(client, admin, make_coop):
    zone, node, _, _ = await make_coop()
    parts = {p["type"]: p["id"] for p in (await client.get(f"/api/devices/{node}", headers=admin)).json()["children"]}

    async def patch(kind, **values):
        return (await client.patch(f"/api/admin/devices/{node}", headers=admin, json={"parts": [{"id": parts[kind], **values}]})).status_code

    assert await patch("brooder_temp", name_en="Left brooder") == 200  # both probes stay on one line
    assert await patch("fan", channel="gpio4") == 422 and await patch("fan", channel="gpio21") == 422 and await patch("temperature", channel="gpio5") == 422
    assert await patch("water_temp", channel="gpio16") == 422 and await patch("brooder_temp", channel="gpio16") == 422  # the node reads both on one pin
    both = [{"id": parts[kind], "channel": "gpio16"} for kind in ("brooder_temp", "water_temp")]
    assert (await client.patch(f"/api/admin/devices/{node}", headers=admin, json={"parts": both})).status_code == 200
    assert await patch("temperature", is_enabled=False) == 422 and await patch("fan", is_enabled=False) == 422
    assert await patch("heat_lamp", is_enabled=False) == 200
    assert (await client.post(f"/api/admin/devices/{node}/parts", headers=admin, json={"type": "lamp", "name_en": "x", "channel": "gpio16"})).status_code == 422
    second = {"device_uid": "coop-9", "type": "poultry_node", "zone_id": zone, "name_en": "Second"}
    assert (await client.post("/api/admin/devices", headers=admin, json=second)).json()["code"] == "zone_has_node"


async def test_maintenance_blocks_commands_but_not_the_fan_rule(client, admin, make_coop, env):
    _, node, sim, part = await make_coop()
    sim.model = False
    assert (await client.post(f"/api/admin/devices/{node}/maintenance", headers=admin, json={"minutes": 30})).status_code == 200
    assert (await send(client, admin, part["Coop lights"], "on")).json()["code"] == "maintenance_active"
    sim.air["temperature"] = 33
    await env.advance(15)
    assert sim.on["fan"]
