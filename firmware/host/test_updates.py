"""New firmware over the network (FR-ADMIN-13): what a node accepts, what stays OFF, and when it returns to the old version.

The download and the signature are tested in the emulator (qemu_update.py).
"""
from datetime import datetime, timedelta, timezone

import pytest
from farm_firmware import FirmwareHouse, FirmwarePoultry
from hydro_firmware import FirmwareNode
from library import lib
from test_firmware import CHANNELS

from simulator.node import DEFAULTS

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)
NEXT = {"version": "1.3.0", "path": "/api/node-firmware/abc", "port": 80, "size": 900000}
NONE, RUNNING, PASSED, FAILED = range(4)
count = 0


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


def command(node, channel, action, **params):
    global count
    count += 1
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": f"u{count}", "expires_at": (node.now + timedelta(seconds=10)).isoformat(), "channel": channel, "action": action, "params": params})
    return next((b["reason"] or "ok") for t, b in node.outbox if t == "ack")


def updates(node):
    node._collect()
    return [e["data"] for e in node.events if e["type"] == "update"]


def asked(node):
    found = lib.node_next_update(node.c_node)
    return found and found.decode()


def power(node, version="1.2.0", trial=False):
    """Start again with this firmware."""
    lib.flash_firmware(node.flash, version.encode(), trial)
    again = node.restart()
    for name in ("inputs", "probes"):
        if hasattr(node, name):
            setattr(again, name, getattr(node, name))
    return again


def poultry():
    node = FirmwarePoultry("coop-u", start=START)
    run(node, 30)
    return node


def house():
    node = FirmwareHouse("house-u", start=START)
    node.on_config({"v": 1, "version": 1, "channels": {}, "house": {"outputs": {"lamp_1": {"kind": "lamp"}, "cooker": {"kind": "appliance", "max_runtime_sec": 3600}}}})
    return node


def test_versions():
    for text, number in (("1.2.3", 1002003), ("0.0.1", 1), ("999.999.999", 999999999), ("1.2", -1), ("1.2.3-dirty", -1), ("1.2.3.4", -1), ("-1.2.3", -1), ("", -1), ("1.2.1000", -1)):
        assert lib.version_parse(text.encode()) == number, text


def test_command_is_taken_once_and_reported():
    node = poultry()
    assert command(node, "node", "update", **NEXT) == "ok"
    assert asked(node) == "1.3.0 /api/node-firmware/abc 80 900000" and asked(node) is None
    assert node.state()["update"] == "downloading" and updates(node) == [{"result": "started", "version": "1.3.0"}]
    assert command(node, "node", "update", **NEXT) == "updating"
    lib.node_update_failed(node.c_node, b"signature")
    assert "update" not in node.state() and updates(node)[-1] == {"result": "failed", "version": "1.3.0", "reason": "signature"}
    lib.node_update_failed(node.c_node, b"signature")  # nothing runs any more
    assert len(updates(node)) == 2
    assert command(node, "node", "update", **NEXT) == "ok"


@pytest.mark.parametrize("change,reason", [({"version": "1.2.0"}, "older_version"), ({"version": "1.1.9"}, "older_version"), ({"version": "2"}, "rejected"), ({"version": None}, "rejected"),
                                           ({"path": "x"}, "rejected"), ({"path": ""}, "rejected"), ({"path": "/" + "a" * 100}, "rejected"), ({"port": 0}, "rejected"), ({"port": None}, "rejected"),
                                           ({"size": 0}, "rejected"), ({"size": 0x1d0001}, "rejected"), ({"size": "9"}, "rejected")])
def test_wrong_commands_are_refused(change, reason):
    node = poultry()
    assert command(node, "node", "update", **{**NEXT, **change}) == reason
    assert asked(node) is None and updates(node) == []


def test_strong_appliance_stays_off_and_lamps_stay_as_they_are():
    node = house()
    command(node, "lamp_1", "on")
    command(node, "cooker", "on")
    assert command(node, "node", "update", **NEXT) == "ok"
    outputs = node.state()["outputs"]
    assert outputs["lamp_1"]["on"] and not outputs["cooker"]["on"] and outputs["cooker"]["source"] == "update"
    assert command(node, "cooker", "on") == "updating" and command(node, "cooker", "off") == "ok" and command(node, "lamp_1", "off") == "ok"
    assert lib.node_save_update(node.c_node)
    node = power(node, "1.3.0", trial=True)
    run(node, 30)
    assert command(node, "cooker", "on") == "updating"
    lib.node_end_trial(node.c_node, True)
    assert command(node, "cooker", "on") == "ok"


def hydro():
    node = FirmwareNode("hydro-u", start=START)
    node.on_config({"v": 1, "version": 1, "type": "hydroponic_node", "channels": CHANNELS, "hydro": {**DEFAULTS, "auto_ph": True}})
    return node


def test_dosing_stops_and_the_pump_keeps_running():
    node = hydro()
    run(node, 620)
    assert node.pump and command(node, "ph_up", "dose", duration_sec=8) == "ok"
    run(node, 2)
    assert command(node, "node", "update", **NEXT) == "ok"
    node.tick(0.1)
    assert node.pump and lib.hydro_outputs(node.c_node) >> 1 == 0
    assert node.state()["dosing"]["ph"]["reason"] == "updating" and command(node, "ph_up", "dose", duration_sec=1) == "updating"
    node.faults = {"ph_high"}
    run(node, 1200)
    assert [e["data"]["result"] for e in node.events if e["type"] == "dose"] == ["interrupted"]


def start_trial(node, version="1.3.0"):
    assert command(node, "node", "update", **NEXT) == "ok" and lib.node_save_update(node.c_node)
    return power(node, version, trial=True)


def test_new_firmware_is_accepted_when_it_works():
    node = start_trial(poultry())
    assert node.state()["update"] == "checking"
    run(node, 19)
    assert lib.node_trial(node.c_node) == RUNNING
    run(node, 2)
    assert lib.node_trial(node.c_node) == PASSED
    lib.node_end_trial(node.c_node, True)
    assert lib.node_trial(node.c_node) == NONE and "update" not in node.state() and updates(node) == [{"result": "installed", "version": "1.3.0"}]
    assert node.saved("update") is None
    node = power(node, "1.3.0")
    assert updates(node) == []


def test_without_the_server_it_goes_back():
    node = start_trial(poultry())
    lib.node_connected(node.c_node, 0)
    run(node, 109)
    assert lib.node_trial(node.c_node) == RUNNING
    run(node, 2)
    assert lib.node_trial(node.c_node) == FAILED
    lib.node_end_trial(node.c_node, False)
    node = power(node)
    assert updates(node) == [{"result": "rolled_back", "version": "1.3.0", "reason": "no_server"}]
    assert updates(power(node)) == []


@pytest.mark.parametrize("make,fault", [(poultry, "ambient_sensor"), (poultry, "brooder_probe"), (hydro, "ph_sensor")])
def test_a_sensor_that_stopped_with_the_new_firmware_sends_it_back(make, fault):
    node = make()
    run(node, 60)
    node = start_trial(node)
    node.faults = {fault}
    run(node, 111)
    assert lib.node_trial(node.c_node) == FAILED
    lib.node_end_trial(node.c_node, False)
    assert updates(power(node))[0]["reason"] == "self_check"


def test_a_sensor_that_was_broken_before_does_not_matter():
    node = poultry()
    node.faults = {"ambient_sensor"}
    run(node, 30)
    node = start_trial(node)
    run(node, 30)
    assert node.faults == {"ambient_sensor"} and lib.node_trial(node.c_node) == PASSED
    node.faults = {"ambient_sensor", "brooder_probe"}
    run(node, 30)
    assert lib.node_trial(node.c_node) != PASSED


def test_firmware_that_crashes_or_loses_power_at_its_start():
    node = poultry()
    assert command(node, "node", "update", **NEXT) == "ok" and lib.node_save_update(node.c_node)
    assert updates(power(node)) == [{"result": "rolled_back", "version": "1.3.0", "reason": "start_failed"}]  # the bootloader went back


def test_power_cut_just_after_it_was_accepted():
    node = poultry()
    assert command(node, "node", "update", **NEXT) == "ok" and lib.node_save_update(node.c_node)
    assert updates(power(node, "1.3.0")) == [{"result": "installed", "version": "1.3.0"}]


def test_storage_fault_stops_the_update():
    node = poultry()
    command(node, "node", "update", **NEXT)
    lib.flash_fail(node.flash, 1, 0)
    assert not lib.node_save_update(node.c_node)


def test_outputs_that_do_not_work_send_it_back():
    node = start_trial(house())
    run(node, 30)
    assert lib.node_trial(node.c_node) == PASSED and lib.node_trial_without_outputs(node.c_node) == RUNNING
    run(node, 90)
    assert lib.node_trial_without_outputs(node.c_node) == FAILED
