"""FR-HYDRO rules of the node, checked on the simulated node alone.

`make -C firmware/host test` runs the same tests on the C++ logic of the ESP32 firmware as well.
"""
import os
from datetime import datetime, timedelta, timezone

import pytest

from simulator.node import DEFAULTS, DOSE_CHANNELS, HydroNode

NODES = [HydroNode]
if os.environ.get("SFMS_FIRMWARE_LIB"):
    from hydro_firmware import FirmwareNode

    NODES.append(FirmwareNode)

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)  # 10:00 in Phnom Penh


@pytest.fixture(autouse=True, params=NODES, ids=lambda node: node.__name__)
def node_class(request):
    global Node
    Node = request.param


def make(**cfg):
    node = Node("hydro-t", start=START, seed=1)
    if cfg:
        config(node, **cfg)
    return node


def config(node, **cfg):
    node.on_config({"v": 1, "version": node.nvs["version"] + 1, "hydro": {**DEFAULTS, **node.cfg, **cfg}})


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


count = 0


def command(node, channel, action, *, retained=False, age=0, cmd_id=None, **params):
    global count
    count += 1
    issued = node.now - timedelta(seconds=age)
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": cmd_id or f"c{count}", "issued_at": issued.isoformat(), "expires_at": (issued + timedelta(seconds=10)).isoformat(),
                     "channel": channel, "action": action, "params": params}, retained)
    acks = [b for t, b in node.outbox if t == "ack"]
    return acks[0]["reason"] or "ok" if acks else None


def doses(node):
    return [e["data"] for e in node.nvs["events"] if e["type"] == "dose"]


def past_lockout(**cfg):
    node = make(**cfg)
    run(node, 605)
    return node


def test_starts_by_itself_and_doses_nothing_at_boot():
    node = make(auto_ph=True, auto_ec=True)
    node.faults = {"ph_high", "ec_low"}
    assert not node.pump
    run(node, 30)
    assert node.pump and node.reason == "running"
    run(node, 560)
    assert not doses(node)


def test_interval_programme_and_night_values():
    node = make(programme_mode="interval", day_on_min=10, day_off_min=5, night_on_min=1, night_off_min=2)
    changes, last = [], None
    for second in range(45 * 60):
        node.tick(1)
        if node.pump != last:
            changes.append(second)
            last = node.pump
    assert [b - a for a, b in zip(changes, changes[1:])][:3] == pytest.approx([600, 300, 600], abs=5)
    for start, valid, expected in ((START + timedelta(hours=12), True, 60), (START + timedelta(hours=12), False, 600)):
        night = Node("n", start=start, time_valid=valid)
        config(night, programme_mode="interval", day_on_min=10, night_on_min=1, night_off_min=2)
        seconds = 0
        night.tick(1)
        while night.pump:
            night.tick(1)
            seconds += 1
        assert seconds == pytest.approx(expected, abs=5)


def test_low_tank_stops_pump_and_needs_steady_water():
    node = make()
    run(node, 60)
    node.faults = {"tank_low"}
    node.tick(1)
    assert not node.pump and node.reason == "tank_low"
    assert command(node, "circulation", "run", duration_sec=600) == "tank_low"
    for _ in range(30):
        node.faults = set() if node.faults else {"tank_low"}
        run(node, 10)
        assert not node.pump
    node.faults = set()
    run(node, 58)
    assert not node.pump
    run(node, 5)
    assert node.pump


@pytest.mark.parametrize("fault", ["pump", "flow_sensor"])
def test_missing_flow_is_reported_while_pump_stays_on(fault):
    node = make()
    run(node, 60)
    node.faults = {fault}
    run(node, 28)
    assert not node.flow_fault
    run(node, 5)
    assert node.flow_fault and node.pump


def test_pause_and_run_end_by_the_node_timer():
    node = make(programme_mode="interval", day_on_min=1, day_off_min=30)
    run(node, 120)
    assert not node.pump
    assert command(node, "circulation", "run", duration_sec=600) == "ok"
    run(node, 599)
    assert node.pump and node.reason == "manual_run"
    run(node, 3)
    assert not node.pump
    node = make()
    run(node, 10)
    assert command(node, "circulation", "pause", duration_sec=600) == "ok"
    run(node, 598)
    assert not node.pump and node.reason == "paused"
    run(node, 3)
    assert node.pump


@pytest.mark.parametrize("channel,action,seconds", [("circulation", "run", None), ("circulation", "run", 59), ("circulation", "run", 3601), ("circulation", "pause", 1801),
                                                   ("circulation", "pause", "600"), ("ph_up", "dose", 60), ("ph_up", "dose", 0), ("node", "maintenance", 60), ("node", "maintenance", 7201)])
def test_durations_outside_the_range_are_refused(channel, action, seconds):
    assert command(past_lockout(), channel, action, duration_sec=seconds) == "duration_out_of_range"


def test_old_retained_and_repeated_commands_are_ignored():
    node = make()
    run(node, 10)
    assert command(node, "circulation", "pause", duration_sec=600, age=11) is None
    assert command(node, "circulation", "pause", duration_sec=600, retained=True) is None
    assert command(node, "circulation", "pause", duration_sec=600, cmd_id="same") == "ok"
    command(node, "circulation", "resume")
    assert command(node, "circulation", "pause", duration_sec=600, cmd_id="same") is None
    run(node, 2)
    assert node.pump


@pytest.mark.parametrize("fault,channel", [("ph_high", "ph_down"), ("ph_low", "ph_up")])
def test_ph_pulse_after_three_readings_then_lockout(fault, channel):
    node = past_lockout(auto_ph=True)
    node.faults = {fault}
    run(node, 59)
    assert not doses(node)
    run(node, 45)
    assert [(d["channel"], d["duration_ms"], d["trigger"]) for d in doses(node)] == [(channel, 2000, "auto")]
    run(node, 1300)
    times = [datetime.fromisoformat(e["ts"].replace("Z", "+00:00")) for e in node.nvs["events"] if e["type"] == "dose"]
    assert len(times) >= 2 and all((b - a).total_seconds() >= 600 for a, b in zip(times, times[1:]))


def test_nutrients_a_wait_b_and_never_when_ec_is_high():
    node = past_lockout(auto_ec=True)
    node.faults = {"ec_low"}
    outputs = []
    for _ in range(1200):
        node.tick(0.1)
        outputs.append(node.pulse["channel"] if node.pulse else None)
    edges = [(c, i / 10) for i, (c, before) in enumerate(zip(outputs, [None, *outputs])) if c != before]
    assert [c for c, _ in edges] == ["nutrient_a", None, "nutrient_b", None]
    assert edges[2][1] - edges[1][1] >= 4.9
    high = past_lockout(auto_ec=True)
    high.faults = {"ec_high"}
    run(high, 1200)
    assert not doses(high)


def test_automatic_dosing_is_off_on_a_new_node():
    node = past_lockout()
    node.faults = {"ph_high", "ec_low"}
    run(node, 1800)
    assert not doses(node)


def test_daily_limit_survives_a_restart():
    node = past_lockout(daily_limit_sec=5)
    assert command(node, "ph_up", "dose", duration_sec=4) == "ok"
    run(node, 606)
    assert command(node, "ph_up", "dose", duration_sec=2) == "daily_limit"
    again = node.restart()
    assert again.state()["dosing"]["lockout_sec"] == 600 and again.nvs["used_ms"]["ph_up"] == 4000
    run(again, 605)
    assert command(again, "ph_up", "dose", duration_sec=2) == "daily_limit"
    assert command(again, "ph_up", "dose", duration_sec=1) == "ok"
    run(again, 2)
    assert again.limited() == ["ph_up"]
    run(again, 86400, 10)
    assert again.nvs["used_ms"]["ph_up"] == 0 and not again.limited()


def test_automatic_dosing_stops_at_the_daily_limit():
    node = past_lockout(auto_ph=True, daily_limit_sec=5, lockout_min=5)
    node.faults = {"ph_high"}
    run(node, 3600)
    assert len(doses(node)) == 2 and node.limited() == ["ph_down"]


@pytest.mark.parametrize("fault,reason", [("tank_low", "tank_low"), ("pump", "dosing_blocked"), ("ph_sensor", "sensor_fault")])
def test_each_condition_blocks_and_interrupts_a_dose(fault, reason):
    node = past_lockout()
    assert command(node, "ph_up", "dose", duration_sec=10) == "ok"
    run(node, 2)
    node.faults = {fault}
    run(node, 1)
    assert node.pulse is None and doses(node)[0]["result"] == "interrupted"
    assert command(node, "ph_up", "dose", duration_sec=1) == reason


def test_maintenance_blocks_everything_and_ends_by_itself():
    node = past_lockout()
    assert command(node, "node", "maintenance", duration_sec=300) == "ok"
    assert not node.pump
    for channel, action in (("circulation", "run"), ("circulation", "pause")):
        assert command(node, channel, action, duration_sec=600) == "maintenance_active"
    assert command(node, "ph_up", "dose", duration_sec=1) == "maintenance_active"
    run(node, 298)
    assert not node.pump
    run(node, 5)
    assert node.pump


def test_five_doses_without_effect_stop_dosing_until_enabled_again():
    node = past_lockout(auto_ph=True, lockout_min=5)
    node.faults = {"ph_high", "dose_no_effect"}
    run(node, 4 * 3600)
    assert len(doses(node)) == 5 and node.state()["dosing"]["ph"]["state"] == "no_effect"
    again = node.restart()
    again.nvs["events"].clear()
    run(again, 3600)
    assert not doses(again)
    config(again, ph_reset=1)
    run(again, 700)
    assert len(doses(again)) >= 1


def test_lockout_shows_zero_only_when_a_dose_is_accepted():
    node = make()
    run(node, 599)
    for _ in range(8):
        run(node, 0.2, 0.2)
        free = node.state()["dosing"]["lockout_sec"] == 0
        assert command(node, "ph_up", "dose", duration_sec=1) == ("ok" if free else "dosing_lockout")
        if free:
            return
    raise AssertionError("the lockout did not end")


def test_manual_dose_respects_lockout_and_one_output():
    node = past_lockout()
    assert command(node, "nutrient_a", "dose", duration_sec=2) == "ok"
    assert command(node, "ph_up", "dose", duration_sec=1) == "dosing_lockout"
    run(node, 5)
    assert command(node, "ph_up", "dose", duration_sec=1) == "dosing_lockout"
    assert sum(node.nvs["used_ms"][c] > 0 for c in DOSE_CHANNELS) == 1


def test_calibration_needs_two_different_points_and_survives_restart():
    node = make()
    assert command(node, "ph", "calibrate", point="ph4") == "calibration_order"
    assert command(node, "ph", "calibrate", point="ph7") == "ok"
    node.faults = {"same_buffer"}
    assert command(node, "ph", "calibrate", point="ph4") == "calibration_points_too_close"
    node.faults = set()
    assert command(node, "ph", "calibrate", point="ph4") == "ok"
    assert set(node.restart().nvs["calibration"]["ph"]) == {"ph7_mv", "ph4_mv"}


def test_calibration_starts_the_mixing_wait_again():
    node = past_lockout(auto_ph=True)
    assert command(node, "ph", "calibrate", point="ph7") == "ok"
    node.faults = {"ph_high"}  # the probe is still in the pH 7 liquid
    run(node, 590)
    assert not doses(node)


def test_settings_survive_restart_and_bad_ranges_are_refused():
    node = make(ph_min=5.8)
    assert node.restart().cfg["ph_min"] == 5.8
    version = node.nvs["version"]
    config(node, ph_min=7.0, ph_max=6.0)
    assert node.nvs["version"] == version and node.cfg["ph_min"] == 5.8


def test_sensor_faults_never_stop_circulation():
    node = make(auto_ph=True, auto_ec=True)
    node.faults = {"ph_sensor", "ec_sensor", "temp_sensor", "level_sensor"}
    run(node, 3600)
    assert node.pump and not doses(node)
    assert {r["quality"] for r in node.readings.values()} == {"fault"}


def test_keeps_at_least_100_records_while_offline():
    if Node is not HydroNode:
        pytest.skip("covered by test_firmware.py")
    node = make()
    for _ in range(120):
        node._event("fault", {})
    assert len(node.nvs["events"]) >= 120


def test_mains_loss_keeps_the_pump_running():
    node = make()
    run(node, 30)
    node.faults = {"mains_loss"}
    run(node, 300)
    assert node.pump and node.state()["supply"] == {"mains": False, "battery": "ok", "battery_v": 12.6}
    node.faults = {"battery_low"}
    run(node, 60)
    assert node.state()["supply"]["battery"] == "low" and node.state()["supply"]["mains"]


# ---- top-up valve (FR-HYDRO-11) ----
CHANNELS = {"ph": "gpio34", "ec": "gpio35", "battery_voltage": "gpio32", "solution_temp": "gpio4", "level": "gpio27", "float": "gpio33", "flow": "gpio26",
            "mains": "gpio25", "circulation": "gpio23", "ph_up": "gpio16", "ph_down": "gpio17", "nutrient_a": "gpio18", "nutrient_b": "gpio19"}
TOPUP = {**CHANNELS, "topup_valve": "gpio21", "high_level": "gpio22"}


def topup_node(level=50.0, **cfg):
    node = Node("hydro-t", start=START, seed=1)
    node.water["level"] = level
    node.on_config({"v": 1, "version": node.nvs["version"] + 1, "channels": TOPUP, "hydro": {**DEFAULTS, "auto_topup": True, **cfg}})
    return node


def fills(node):
    return [e["data"] for e in node.nvs["events"] if e["type"] == "topup"]


def test_topup_is_off_without_its_parts_or_setting():
    node = make(auto_topup=True)  # no valve and no high-level switch in the configuration of a firmware node
    node.on_config({"v": 1, "version": node.nvs["version"] + 1, "channels": CHANNELS, "hydro": {**DEFAULTS, "auto_topup": True}})
    node.water["level"] = 30.0
    run(node, 3700)
    assert node.state()["topup"]["state"] == "off" and fills(node) == []
    node = topup_node(auto_topup=False)
    run(node, 3700)
    assert node.state()["topup"]["state"] == "off" and fills(node) == []


def test_topup_waits_an_hour_after_boot_then_stops_at_the_high_switch():
    node = topup_node()
    run(node, 3500)
    assert node.state()["topup"]["state"] == "waiting" and fills(node) == []
    run(node, 130)
    assert node.state()["topup"]["state"] == "filling" and fills(node)[0]["result"] == "started"
    run(node, 600)
    done = fills(node)[-1]
    assert done["result"] == "full" and done["duration_sec"] < 600 and not node.topup_on
    assert node.state()["topup"]["state"] == "waiting"


def test_topup_stops_at_600_seconds_and_stays_closed_until_enabled_again():
    node = topup_node()
    node.faults = {"topup_valve"}  # the valve opens but no water comes
    run(node, 3630)
    assert node.state()["topup"]["state"] == "filling"
    run(node, 610)
    done = fills(node)[-1]
    assert done["result"] == "timeout" and 598 <= done["duration_sec"] <= 602
    assert node.state()["topup"]["state"] == "fault" and not node.topup_on
    node.faults = set()
    node = node.restart()
    run(node, 3700)
    assert node.state()["topup"]["state"] == "fault" and not node.topup_on
    config(node, topup_reset=1)
    assert node.state()["topup"]["state"] != "fault"


def test_topup_level_sensor_stops_a_fill_when_the_switch_is_stuck():
    node = topup_node()
    node.faults = {"high_switch"}
    run(node, 3630 + 600)
    assert fills(node)[-1]["result"] == "full" and node.water["level"] >= 97


def test_topup_does_not_start_in_maintenance_or_without_a_level():
    node = topup_node()
    assert command(node, "node", "maintenance", duration_sec=7200) == "ok"
    run(node, 3700)
    assert fills(node) == []
    node = topup_node()
    node.faults = {"level_sensor"}
    run(node, 3700)
    assert fills(node) == []


@pytest.mark.parametrize("stop", ["setting", "parts", "maintenance"])
def test_topup_fill_stops_when_it_is_no_longer_allowed(stop):
    node = topup_node()
    node.faults = {"topup_valve"}
    run(node, 3630)
    assert node.topup_on
    if stop == "setting":
        config(node, auto_topup=False)
    elif stop == "parts":
        node.on_config({"v": 1, "version": node.nvs["version"] + 1, "channels": {**CHANNELS, "topup_valve": "gpio21"}, "hydro": {**DEFAULTS, **node.cfg}})
        assert node.state()["topup"]["state"] == "off"  # a valve without its high-level switch is never used
    else:
        assert command(node, "node", "maintenance", duration_sec=300) == "ok"
    run(node, 2)
    assert fills(node)[-1]["result"] == "stopped" and not node.topup_on


def test_topup_keeps_filling_without_a_level_reading_and_never_starts_with_a_cut_switch():
    node = topup_node()
    node.faults = {"topup_valve"}
    run(node, 3630)
    node.faults = {"topup_valve", "level_sensor"}
    run(node, 610)
    done = fills(node)[-1]
    assert done["result"] == "timeout" and done["level"] is None
    node = topup_node()
    node.faults = {"high_switch_cut"}  # reads "full": the valve stays closed
    run(node, 3700)
    assert fills(node) == [] and node.state()["topup"]["state"] == "ready"
