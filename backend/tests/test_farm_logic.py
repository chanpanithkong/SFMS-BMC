"""FR-HOUSE and FR-POULTRY rules of the nodes, checked on the simulated nodes alone.

`make -C firmware/host test` runs the same tests on the C++ logic of the ESP32 firmware as well.
"""
import os
from datetime import datetime, timedelta, timezone

import pytest

from simulator import farm

NODES = [(farm.HouseNode, farm.PoultryNode)]
if os.environ.get("SFMS_FIRMWARE_LIB"):
    from farm_firmware import FirmwareHouse, FirmwarePoultry

    NODES.append((FirmwareHouse, FirmwarePoultry))

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)  # 10:00 in Phnom Penh
CHANNELS = {"fan": "gpio23", "heat_lamp": "gpio25", "lights": "gpio26"}
count = 0


@pytest.fixture(autouse=True, params=NODES, ids=["simulator", "firmware"][:len(NODES)])
def node_classes(request):
    global HouseNode, PoultryNode
    HouseNode, PoultryNode = request.param


def command(node, channel, action, *, retained=False, age=0, cmd_id=None, **params):
    global count
    count += 1
    issued = node.now - timedelta(seconds=age)
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": cmd_id or f"c{count}", "issued_at": issued.isoformat(), "expires_at": (issued + timedelta(seconds=10)).isoformat(),
                     "channel": channel, "action": action, "params": params}, retained)
    acks = [b for t, b in node.outbox if t == "ack"]
    return acks[0]["reason"] or "ok" if acks else None


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


def events(node, kind):
    return [e["data"] for e in node.nvs["events"] if e["type"] == kind]


def send(node, channels=CHANNELS, **settings):
    node.on_config({"v": 1, "version": node.nvs["version"] + 1, "channels": channels, node.section: settings})


# ---------------------------------------------------------------- house
OUTPUTS = {"lamp_1": {"kind": "lamp"}, "lamp_2": {"kind": "lamp", "restore": True}, "fan_1": {"kind": "fan"},
           "cooker": {"kind": "appliance", "max_runtime_sec": 3600}}


def house():
    node = HouseNode("house-t", start=START, seed=1)
    send(node, outputs=OUTPUTS)
    return node


def out(node, key):
    return node.state()["outputs"][key]


def test_everything_is_off_at_the_first_start():
    assert not any(o["on"] for o in house().state()["outputs"].values())


def test_lamp_on_off_and_timer():
    node = house()
    assert command(node, "lamp_1", "on") == "ok" and out(node, "lamp_1") == {"on": True, "source": "command", "remaining_sec": None}
    assert command(node, "lamp_1", "off") == "ok" and not out(node, "lamp_1")["on"]
    command(node, "fan_1", "on", duration_sec=90)
    run(node, 89)
    assert out(node, "fan_1")["on"]
    run(node, 2)
    assert out(node, "fan_1")["source"] == "timer" and not out(node, "fan_1")["on"] and not events(node, "cutoff")


def test_appliance_stops_by_the_node_timer_and_is_never_extended():
    node = house()
    assert command(node, "cooker", "on") == "ok"
    run(node, 1800)
    assert command(node, "cooker", "on", duration_sec=3600) == "ok" and out(node, "cooker")["remaining_sec"] == 1800
    run(node, 1799)
    assert out(node, "cooker")["on"]
    run(node, 1)
    assert out(node, "cooker") == {"on": False, "source": "timer", "remaining_sec": None, "cutoff": True}
    assert events(node, "cutoff") == [{"channel": "cooker", "result": "off", "duration_sec": 3600}]
    command(node, "cooker", "on", duration_sec=60)
    run(node, 61)
    assert not out(node, "cooker")["on"] and not out(node, "cooker")["cutoff"]  # a planned end is no cut-off


@pytest.mark.parametrize("seconds", [0, -5, 3601, "60", True, None])
def test_appliance_duration_limits(seconds):
    assert command(house(), "cooker", "on", duration_sec=seconds) == ("ok" if seconds is None else "duration_out_of_range")


def test_firmware_refuses_more_than_two_hours():
    node = house()
    version = node.nvs["version"]
    send(node, outputs={"cooker": {"kind": "appliance", "max_runtime_sec": 7201}})
    assert node.nvs["version"] == version and node.cfg["outputs"]["cooker"]["max_runtime_sec"] == 3600


def test_new_settings_apply_to_running_outputs():
    node = house()
    command(node, "cooker", "on")
    command(node, "lamp_1", "on")
    send(node, outputs={"cooker": {"kind": "appliance", "max_runtime_sec": 120}})
    assert set(node.state()["outputs"]) == {"cooker"}
    run(node, 120)
    assert not out(node, "cooker")["on"]


def test_after_a_power_cut_only_the_chosen_lamp_returns():
    node = house()
    for key in OUTPUTS:
        command(node, key, "on")
    again = node.restart()
    run(again, 2)
    assert [k for k, o in again.state()["outputs"].items() if o["on"]] == ["lamp_2"]
    command(node, "lamp_2", "on", duration_sec=600)
    assert not out(node.restart(), "lamp_2")["on"]  # its timer is lost, so it stays OFF


def test_button_works_and_reports():
    node = house()
    node.outbox.clear()
    node.press("lamp_1")
    assert out(node, "lamp_1")["on"] and [b for t, b in node.outbox if t == "state"][-1]["outputs"]["lamp_1"]["source"] == "button"
    node.press("lamp_1")
    node.press("cooker")
    assert not out(node, "lamp_1")["on"] and not out(node, "cooker")["on"]


def test_bad_commands_change_nothing():
    node = house()
    assert command(node, "lamp_1", "on", retained=True) is None and command(node, "lamp_1", "on", age=11) is None
    assert command(node, "nothing", "on") == "rejected" and command(node, "lamp_1", "blink") == "rejected"
    command(node, "lamp_1", "on", cmd_id="same")
    command(node, "lamp_1", "off")
    assert command(node, "lamp_1", "on", cmd_id="same") is None and not out(node, "lamp_1")["on"]


def test_maintenance_switches_off_and_blocks():
    node = house()
    command(node, "cooker", "on")
    command(node, "lamp_1", "on")
    assert command(node, "node", "maintenance", duration_sec=299) == "duration_out_of_range"
    assert command(node, "node", "maintenance", duration_sec=300) == "ok"
    assert not any(o["on"] for o in node.state()["outputs"].values())
    node.press("lamp_1")
    assert command(node, "lamp_1", "on") == "maintenance_active" and not out(node, "lamp_1")["on"]
    run(node, 301)
    assert command(node, "lamp_1", "on") == "ok"


# ---------------------------------------------------------------- poultry
def put(node, air=None, brooder=None):
    if air is not None:
        node.air["temperature"] = air
    if brooder is not None:
        node.probes[sorted(node.probes)[0]] = brooder


def coop(air=29.0, brooder=32.0, start=START, **settings):
    node = PoultryNode("coop-t", start=start, seed=1)
    node.model = False
    put(node, air, brooder)
    send(node, **settings)
    run(node, 6)
    return node


def test_fan_has_two_limits():
    node = coop(31.9)
    assert not node.on["fan"]
    for air, on in ((32.1, True), (30.5, True), (29.9, False), (31.9, False)):
        put(node, air)
        run(node, 10)
        assert node.on["fan"] is on, air


def test_fan_rule_starts_after_a_restart_with_stored_limits():
    again = coop(29.0, fan_on=28.0, fan_off=27.0).restart(time_valid=False)
    run(again, 10)
    assert again.on["fan"] and again.cfg["fan_on"] == 28.0


def test_fan_off_is_refused_while_hot():
    node = coop(33)
    assert command(node, "fan", "off", duration_sec=600) == "failsafe_active" and node.on["fan"]


def test_heat_beats_a_running_off_command():
    node = coop(29)
    assert command(node, "fan", "off", duration_sec=3600) == "ok"
    put(node, 33)
    run(node, 10)
    assert node.on["fan"] and node.source["fan"] == "hot"


def test_lost_air_sensor_starts_the_fan_and_spares_the_rest():
    node = coop(29, 30)
    assert node.on["heat_lamp"] and node.on["lights"]
    node.faults = {"ambient_sensor"}
    run(node, 55)
    assert not node.on["fan"]
    run(node, 15)
    assert node.on["fan"] and node.failsafes == ["air_sensor"] and node.on["heat_lamp"] and node.on["lights"]
    assert command(node, "fan", "off", duration_sec=600) == "failsafe_active"
    put(node, brooder=33.1)
    run(node, 10)
    assert not node.on["heat_lamp"]
    node.faults = set()
    run(node, 10)
    assert not node.on["fan"] and not node.failsafes


def test_fan_on_a_lost_sensor_can_be_switched_off():
    node = coop(29, fan_on_fault=False)
    node.faults = {"ambient_sensor"}
    run(node, 90)
    assert not node.on["fan"] and node.failsafes == ["air_sensor"]


def test_short_sensor_gap_keeps_the_fan():
    node = coop(33)
    node.faults = {"ambient_sensor"}
    run(node, 30)
    assert node.on["fan"] and node.source["fan"] == "hot"


def test_heat_lamp_has_two_limits():
    node = coop(27, 32)
    assert not node.on["heat_lamp"]
    for brooder, on in ((31.0, True), (32.9, True), (33.0, False), (31.1, False), (30.9, True)):
        put(node, brooder=brooder)
        run(node, 10)
        assert node.on["heat_lamp"] is on, brooder


@pytest.mark.parametrize("fault,change,failsafe", [
    ("brooder_probe", {}, "brooder_probe"), ("brooder_85", {}, "brooder_probe"), (None, {"brooder": 38.1}, "brooder_hot"), (None, {"air": 32.1}, "air_hot"),
])
def test_heat_lamp_is_forced_off(fault, change, failsafe):
    node = coop(27, 30)
    command(node, "heat_lamp", "on", duration_sec=3600)
    assert node.on["heat_lamp"]
    node.faults = {fault} if fault else set()
    put(node, **change)
    run(node, 10)
    assert not node.on["heat_lamp"] and failsafe in node.failsafes
    assert command(node, "heat_lamp", "on", duration_sec=600) == "failsafe_active" and not node.on["heat_lamp"]
    assert {"channel": failsafe, "result": "started"} in events(node, "failsafe")


def test_lost_brooder_probe_does_not_change_the_fan():
    node = coop(27, 30)
    node.faults = {"brooder_probe"}
    run(node, 120)
    assert not node.on["fan"]
    put(node, 32.5)
    run(node, 10)
    assert node.on["fan"]


def test_fault_values_are_never_published():
    node = coop()
    node.faults = {"brooder_85"}
    run(node, 5)
    node.outbox.clear()
    run(node, 60)
    values = [r for t, b in node.outbox if t == "telemetry" for r in b["readings"] if r["metric"] == "brooder_temp"]
    assert len(values) == 2 and all(r == {"metric": "brooder_temp", "value": None, "quality": "fault"} for r in values)


def at(hour, minute=0, second=0):
    return datetime(2026, 12, 17, hour, minute, second, tzinfo=timezone.utc) - timedelta(hours=7)


@pytest.mark.parametrize("hour,minute,on", [(4, 59, False), (5, 1, True), (20, 59, True), (21, 1, False)])
def test_default_light_hours(hour, minute, on):
    assert coop(start=at(hour, minute)).on["lights"] is on


def test_light_hours_over_midnight_none_and_all_day():
    assert coop(start=at(1), lights_on="20:00", light_hours=8).on["lights"] and not coop(start=at(5), lights_on="20:00", light_hours=8).on["lights"]
    assert not any(coop(start=at(h), light_hours=0).on["lights"] for h in (0, 5, 12))
    assert all(coop(start=at(h), light_hours=24).on["lights"] for h in (0, 5, 12))


def test_lights_switch_on_time_for_three_days_and_wait_for_the_clock():
    node, changes, before = coop(start=at(4, 30)), [], False
    for _ in range(3 * 86400 // 20):
        node.tick(20)
        if node.on["lights"] != before:
            before = node.on["lights"]
            changes.append((node.now + timedelta(hours=7)).strftime("%H:%M"))
    assert changes == ["05:00", "21:00"] * 3
    dark = coop(start=at(12)).restart(time_valid=False)
    run(dark, 60)
    assert not dark.on["lights"] and dark.source["lights"] == "no_time" and not dark.state()["time_valid"]
    dark.time_valid = True
    run(dark, 1)
    assert dark.on["lights"]


def test_override_ends_by_timer_auto_or_restart():
    node = coop(29, start=at(12))
    assert command(node, "lights", "off", duration_sec=600) == "ok" and not node.on["lights"]
    run(node, 595)
    assert not node.on["lights"] and node.state()["outputs"]["lights"]["remaining_sec"] == 5
    run(node, 6)
    assert node.on["lights"] and node.source["lights"] == "auto"
    command(node, "fan", "on", duration_sec=3600)
    assert node.on["fan"] and command(node, "fan", "auto") == "ok" and not node.on["fan"]
    command(node, "fan", "on", duration_sec=3600)
    again = node.restart()
    run(again, 5)
    assert not again.on["fan"]


@pytest.mark.parametrize("seconds", [None, 59, 43201])
def test_override_needs_a_duration(seconds):
    assert command(coop(), "fan", "on", duration_sec=seconds) == "duration_out_of_range"


def test_settings_survive_and_bad_ones_are_refused():
    node = coop()
    version = node.nvs["version"]
    send(node, fan_on=31.0, fan_off=30.6)
    assert node.nvs["version"] == version
    send(node, fan_on=31.0, fan_off=30.5)
    assert node.restart().cfg["fan_on"] == 31.0 and node.restart().nvs["version"] == version + 1


def test_maintenance_keeps_the_safety_rules():
    node = coop(27, 30)
    command(node, "fan", "on", duration_sec=3600)
    assert command(node, "node", "maintenance", duration_sec=600) == "ok" and not node.on["fan"]
    assert command(node, "fan", "on", duration_sec=600) == "maintenance_active" and node.on["heat_lamp"]
    put(node, 33)
    run(node, 10)
    assert node.on["fan"] and not node.on["heat_lamp"]


def test_brooding_programme_follows_the_age():
    steps = [{"day": 1, "setpoint": 34.0}, {"day": 8, "setpoint": 31.0}]
    node = coop(start=at(23, 59, 30) + timedelta(days=6), brooding_enabled=True, brooding_start="2026-12-17", brooding_steps=steps)
    assert node.setpoint() == 34.0
    run(node, 60)
    assert node.setpoint() == 31.0 and events(node, "setpoint")[-1] == {"result": "changed", "from": 34.0, "to": 31.0, "day": 8}
    assert node.restart(time_valid=False).setpoint() == 31.0


def test_probes_can_change_their_jobs():
    node = coop()
    first, second = sorted(node.probes)
    node.probes.update({first: 25.0, second: 33.5})
    send(node, brooder_probe=second, water_probe=first)
    run(node, 6)
    assert node.readings["brooder_temp"] == 33.5 and node.readings["water_temp"] == 25.0


def test_water_probe_never_takes_over_the_heat_lamp():
    node = coop(27, 34)
    brooder, water = sorted(node.probes)
    node.probes[water] = 22.0
    del node.probes[brooder]  # it breaks during a power cut
    again = node.restart()
    run(again, 30)
    assert again.state()["probes"] == [water] and again.readings == {"temperature": 27, "humidity": 70.0, "brooder_temp": None, "water_temp": 22.0}
    assert not again.on["heat_lamp"] and again.failsafes == ["brooder_probe"]
    send(again, brooder_probe=water)  # only a person can give the probe another job
    run(again, 10)
    assert again.on["heat_lamp"] and again.readings["water_temp"] is None


def test_disabled_heat_lamp_stays_off():
    node = coop(27, 30)
    send(node, channels={"fan": "gpio23"})
    run(node, 10)
    assert not node.on["heat_lamp"] and command(node, "heat_lamp", "on", duration_sec=600) == "rejected"
