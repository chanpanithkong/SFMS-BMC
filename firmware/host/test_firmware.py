"""Rules that only the firmware has: real signals, storage failures, the clock and message checks.

The rules it shares with the simulator are in backend/tests/test_node_logic.py.
"""
import ctypes as c
import json
import random
from datetime import datetime, timedelta, timezone

import pytest
from hydro_firmware import FirmwareNode
from library import lib

from simulator.node import DEFAULTS

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)
CHANNELS = {"ph": "gpio34", "ec": "gpio35", "battery_voltage": "gpio32", "solution_temp": "gpio4", "level": "gpio27", "float": "gpio33", "flow": "gpio26",
            "mains": "gpio25", "circulation": "gpio23", "ph_up": "gpio16", "ph_down": "gpio17", "nutrient_a": "gpio18", "nutrient_b": "gpio19"}
PH, TEMP, LEVEL, CIRCULATION = 0, 3, 4, 8
count = 0


def make(seconds=0, step=1.0, **options):
    node = FirmwareNode("hydro-t", start=START, seed=1, **options)
    run(node, seconds, step)
    return node


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


def config(node, channels=None, **cfg):
    version = node.state()["config_version"] + 1
    body = {"v": 1, "version": version, "type": "hydroponic_node", "hydro": {**DEFAULTS, **cfg}}
    if channels is not None:
        body["channels"] = channels
    node.on_config(body)
    return node.state()["config_version"] == version


def command(node, channel, action, **params):
    global count
    count += 1
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": f"c{count}", "expires_at": (node.now + timedelta(seconds=10)).isoformat(), "channel": channel, "action": action, "params": params})
    acks = [b for t, b in node.outbox if t == "ack"]
    return (acks[0]["reason"] or "ok") if acks else None


def reading(node, metric):
    return node.readings[metric]["value"], node.readings[metric]["quality"]


def kinds(node):
    return [e["type"] for e in node.events]


# ---- circulation ----
def test_pump_never_runs_at_boot_with_an_empty_tank():
    node = make()
    node.faults = {"tank_low"}
    for _ in range(200):
        node.tick(0.05)
        assert not node.pump
    node.faults = set()
    run(node, 59, 0.05)
    assert not node.pump
    run(node, 5, 0.05)
    assert node.pump


def test_pump_starts_soon_after_boot_and_waves_do_not_stop_it():
    node = make(2, 0.05)
    assert node.pump
    for _ in range(50):
        node.faults = {"tank_low"}
        run(node, 0.15, 0.05)
        node.faults = set()
        run(node, 0.5, 0.05)
        assert node.pump
    node.faults = {"tank_low"}
    run(node, 0.3, 0.05)
    assert not node.pump and node.reason == "tank_low"


def test_night_programme_across_midnight_and_inside_one_day():
    # 10:00 in Phnom Penh. In the second case "night" is 09:00 to 21:00.
    for start, night, expected in (("06:00", "18:00", 600), ("21:00", "09:00", 60), ("11:00", "18:00", 60)):
        node = make()
        assert config(node, programme_mode="interval", day_on_min=10, day_off_min=5, night_on_min=1, night_off_min=2, day_start=start, night_start=night)
        node.tick(1)
        seconds = 1
        while node.pump:
            node.tick(1)
            seconds += 1
        assert seconds == pytest.approx(expected, abs=5)


# ---- measurement ----
def test_probe_without_calibration_gives_no_value_and_no_dose():
    node = make(calibrated=False)
    config(node, auto_ph=True, auto_ec=True)
    node.faults = {"ph_high", "ec_low"}
    run(node, 1800)
    assert reading(node, "ph") == reading(node, "ec") == (None, "fault")
    assert "dose" not in kinds(node) and command(node, "ph_up", "dose", duration_sec=1) == "sensor_fault"


def calibrate(node, probe, *points):
    for point, mv in points:
        node.inputs[f"{probe}_mv"] = mv
        run(node, 10)
        assert command(node, probe, "calibrate", point=point) == "ok"
    run(node, 40)


def test_measured_ph_and_ec_match_the_test_liquids():
    node = make(calibrated=False)
    calibrate(node, "ph", ("ph7", 1520), ("ph4", 2010))
    assert reading(node, "ph") == (4.0, "good")
    node.inputs["ph_mv"] = 1520
    run(node, 31)
    assert reading(node, "ph") == (7.0, "good")
    node.inputs["temp_c"] = 30.0  # calibrated at 30 °C: the standard conducts 10 % more there
    calibrate(node, "ec", ("dry", 4), ("standard", 900))
    assert reading(node, "ec") == (1.41, "good")
    node.inputs.update(temp_c=20.0, ec_mv=4 + 896 * 0.9 / 1.1)
    run(node, 31)
    assert reading(node, "ec") == (1.41, "good")
    again = node.restart()
    again.inputs = node.inputs
    run(again, 10)
    assert reading(again, "ec") == (1.41, "good")


def test_calibration_refuses_bad_signals():
    node = make(10)
    for probe, mv, point, reason in (("ph", 20, "ph7", "sensor_fault"), ("ph", 3200, "ph7", "sensor_fault"), ("ec", 3200, "dry", "sensor_fault"), ("ph", 1500, "dry", "rejected")):
        node.inputs[f"{probe}_mv"] = mv
        run(node, 10)
        assert command(node, probe, "calibrate", point=point) == reason
    node.inputs["ec_mv"] = 500
    run(node, 10)
    assert command(node, "ec", "calibrate", point="dry") == "ok"
    node.inputs["ec_mv"] = 300  # less than dry: the wires are crossed or the order is wrong
    run(node, 10)
    assert command(node, "ec", "calibrate", point="standard") == "calibration_points_too_close"
    node.inputs["temp_c"] = None
    run(node, 10)
    assert command(node, "ec", "calibrate", point="standard") == "sensor_fault"


def test_no_calibration_while_a_dose_runs():
    node = make(605)
    assert command(node, "ph_up", "dose", duration_sec=5) == "ok"
    assert command(node, "ph", "calibrate", point="ph7") == "dosing_lockout"


def test_single_wrong_samples_do_not_change_the_reading():
    node = make(10)
    good = 1500 + 530 / 3
    for i in range(700):
        node.inputs["ph_mv"] = 0 if i % 4 == 0 else good
        node.tick(0.1)
    assert reading(node, "ph") == (6.0, "good")


@pytest.mark.parametrize("name,value,metric", [("ph_mv", 0, "ph"), ("ph_mv", 3200, "ph"), ("ec_mv", 2, "ec"), ("ec_mv", 3200, "ec"), ("temp_c", -10, "solution_temp"),
                                                ("temp_c", 85, "solution_temp"), ("distance_cm", 100, "level"), ("distance_cm", 1, "level"), ("temp_c", None, "ec")])
def test_signals_outside_the_possible_range_are_faults(name, value, metric):
    node = make(40)
    assert reading(node, metric)[1] == "good"
    node.inputs[name] = value
    run(node, 60)
    assert reading(node, metric) == (None, "fault") and node.pump


def test_serial_distance_frames():
    for raw, expected in ((b"\xff\x07\xa1\xa7", 195.3), (b"\x00\x12\xff\x01\x2c\x2c", 30.0), (b"\xff\x01\x2c\x2d", -1), (b"\xff\x01", -1),
                          (b"\xff\x01\x2c\x2d\xff\x00\x64\x63", 10.0)):
        assert lib.distance_parse(raw, len(raw)) == pytest.approx(expected)


def test_level_is_limited_to_0_and_100():
    node = make(10)
    for distance, expected in ((4, 100), (5, 100), (30, 50), (55, 0), (56, 0)):
        node.inputs["distance_cm"] = distance
        run(node, 40)
        assert reading(node, "level") == (expected, "good")


def test_battery_states_do_not_flicker():
    node = make(30)
    for volts, expected in ((11.9, "low"), (12.1, "low"), (12.3, "ok"), (12.1, "ok"), (0.2, "disconnected"), (13.4, "ok"), (None, "disconnected")):
        node.inputs["battery_v"] = volts
        run(node, 10)
        assert node.state()["supply"]["battery"] == expected
    assert node.state()["supply"]["battery_v"] is None


# ---- dosing ----
def test_pulse_length_and_one_output_at_a_time():
    node = make(605)
    config(node, auto_ec=True)
    node.faults = {"ec_low"}
    lengths, outputs = {}, []
    for _ in range(round(130 / 0.05)):
        node.tick(0.05)
        active = lib.hydro_outputs(node.c_node) >> 1
        if active:
            lengths[active] = lengths.get(active, 0) + 0.05
            assert lib.hydro_dose_left(node.c_node) <= 2000
        outputs.append(active)
    assert lengths == {3: pytest.approx(2, abs=0.1), 4: pytest.approx(2, abs=0.1)}


@pytest.mark.parametrize("change", [{"ph_mv": 0}, {"ph_mv": None}, {"water": False}, {"flow": False}])
def test_a_lost_signal_stops_the_pulse_within_one_second(change):
    node = make(605)
    assert command(node, "ph_up", "dose", duration_sec=10) == "ok"
    run(node, 2, 0.05)
    assert node.pulse
    node.inputs.update(change)
    run(node, 1, 0.05)
    assert not node.pulse and node.events[-1]["type"] in ("dose", "circulation")


def test_effective_doses_are_not_counted_as_failures():
    node = make(605)
    config(node, auto_ph=True, pulse_sec=4, lockout_min=5, daily_limit_sec=300)
    node.water["ph"] = 7.4
    run(node, 3 * 3600)
    doses = [e["data"] for e in node.events if e["type"] == "dose"]
    assert 2 <= len(doses) <= 6 and all(d["channel"] == "ph_down" for d in doses)
    assert node.water["ph"] <= 6.8 and node.state()["dosing"]["ph"]["state"] == "ready"


def test_nothing_runs_until_the_water_is_steady():
    node = make(605)
    node.faults = {"tank_low"}
    run(node, 5)
    node.faults = set()
    run(node, 10)
    assert node.state()["tank"] == "ok" and node.state()["circulation"] == {"on": False, "state": "tank_low", "remaining_sec": 50}
    assert command(node, "circulation", "run", duration_sec=60) == command(node, "ph_up", "dose", duration_sec=1) == "tank_low"


def test_manual_dose_waits_for_nutrient_b():
    node = make(605)
    config(node, auto_ec=True)
    node.faults = {"ec_low"}
    while "dose" not in kinds(node):
        node.tick(0.5)
    assert command(node, "ph_up", "dose", duration_sec=1) == "dosing_lockout"


def test_maintenance_can_be_ended_early():
    node = make(5)
    assert command(node, "node", "maintenance", duration_sec=600) == "ok" and not node.pump
    assert command(node, "node", "maintenance", duration_sec=0) == "ok" and node.pump
    assert [e["data"]["result"] for e in node.events if e["type"] == "maintenance"] == ["started", "ended"]


def test_b_is_left_out_when_flow_stops_during_the_wait():
    node = make(605)
    config(node, auto_ec=True)
    node.faults = {"ec_low"}
    while not node.pulse:
        node.tick(0.5)
    while node.pulse:
        node.tick(0.5)
    node.faults = {"ec_low", "pump"}
    run(node, 20)
    assert kinds(node).count("dose") == 1 and node.events[-1]["data"] == {"channel": "nutrient_b", "reason": "dosing_blocked"}
    assert node.state()["dosing"]["lockout_sec"] > 500


def test_a_power_cut_during_a_pulse_counts_the_whole_pulse():
    node = make(605)
    assert command(node, "ph_up", "dose", duration_sec=8) == "ok"
    run(node, 1)
    assert node.state()["dosing"]["used_ms"]["ph_up"] == 1000
    again = node.restart()
    assert not lib.hydro_outputs(again.c_node) and again.state()["dosing"]["used_ms"]["ph_up"] == 8000


def test_daily_total_is_cleared_after_24_hours_of_operation_and_survives_many_restarts():
    node = make(605)
    assert command(node, "ph_up", "dose", duration_sec=5) == "ok"
    run(node, 10)
    for _ in range(5):
        node = node.restart()
        run(node, 3600, 10)
    assert node.state()["dosing"]["used_ms"]["ph_up"] == 5000
    run(node, 19.5 * 3600, 10)
    assert node.state()["dosing"]["used_ms"]["ph_up"] == 0


# ---- storage ----
def test_nothing_is_confirmed_or_dosed_when_it_cannot_be_saved():
    node = make(605)
    lib.flash_fail(node.flash, 1, 0)
    assert not config(node, ph_min=5.8) and node.cfg["ph_min"] == 5.5
    assert command(node, "ph_up", "dose", duration_sec=1) == "storage" and not node.pulse
    assert command(node, "ph_up", "dose", duration_sec=1) == "storage"
    assert node.pump
    assert command(node, "ph", "calibrate", point="ph7") == "ok"
    node.inputs["ph_mv"] = 2000
    run(node, 10)
    assert command(node, "ph", "calibrate", point="ph4") == "storage"
    del node.inputs["ph_mv"]
    lib.flash_fail(node.flash, 0, 0)
    run(node, 700)
    assert command(node, "ph_up", "dose", duration_sec=1) == "ok"


def test_automatic_dosing_stops_when_the_total_cannot_be_saved():
    for after in (0, 1):  # fails at the first pulse, then between A and B
        node = make(605)
        config(node, auto_ec=True)
        node.faults = {"ec_low"}
        while after and not node.state()["dosing"]["used_ms"]["nutrient_a"]:
            node.tick(0.5)
        lib.flash_fail(node.flash, 1, 0)
        run(node, 600)
        assert node.state()["dosing"]["used_ms"]["nutrient_b"] == 0
        assert node.state()["dosing"]["ec"] == {"auto": True, "state": "blocked", "reason": "storage"}


def test_unreadable_storage_means_defaults_without_writing_and_no_dosing_for_a_day():
    node = make(605)
    config(node, auto_ph=True, day_on_min=20)
    assert command(node, "ph_up", "dose", duration_sec=1) == "ok"
    run(node, 5)
    lib.flash_fail(node.flash, 0, 1)
    again = node.restart()
    assert again.state()["config_version"] == 0 and not again.cfg["auto_ph"]
    assert json.loads(lib.flash_get(again.flash, 0, b"config"))["hydro"]["day_on_min"] == 20
    run(again, 605)
    assert again.pump and set(again.limited()) == {"ph_up", "ph_down", "nutrient_a", "nutrient_b"}


def test_damaged_records_are_skipped():
    node = make()
    for key, value in (("config", b"{"), ("dosing", b"1 2"), ("cal_ph", b"x")):
        lib.flash_set(node.flash, 0, key.encode(), value)
    lib.flash_set(node.flash, 1, b"e7", b"nonsense")
    again = node.restart()
    assert again.state()["config_version"] == 0 and len(again.limited()) == 4


def test_flash_is_written_rarely():
    node = make()
    before = lib.flash_saves(node.flash)
    run(node, 86400, 10)
    assert lib.flash_saves(node.flash) == before + 1  # the new 24 h window


# ---- records and clock ----
def pauses(node, number):
    for _ in range(number):
        assert command(node, "circulation", "pause", duration_sec=60) == "ok"
        assert command(node, "circulation", "resume") == "ok"


def test_records_survive_a_restart_once_and_in_order():
    node = make(5)
    node.keep_events = True
    pauses(node, 60)
    assert lib.node_stored(node.c_node) >= 120
    again = node.restart()
    ids = [e["event_id"] for e in again.events]  # sent at once by the test transport
    run(again, 1)
    ids = [e["event_id"] for e in again.events]
    assert len(ids) == len(set(ids)) >= 120
    numbers = [int(i.split("-")[1]) for i in ids]
    assert numbers == sorted(numbers) and lib.node_stored(again.c_node) == 0
    assert node.restart().events == []


def test_records_made_before_the_old_ones_are_read_come_after_them():
    node = make(5)
    node.keep_events = True
    pauses(node, 120)
    late = FirmwareNode("t", node.flash, node.now, load_events=False)
    run(late, 3)
    assert late.pump and not late.events and lib.node_stored(late.c_node) == 2
    for _ in range(49):
        assert not lib.node_load_events(late.c_node, 4)
        run(late, 0.02, 0.02)
        assert not late.events  # nothing is sent before the order is known
    assert lib.node_load_events(late.c_node, 4) and lib.node_load_events(late.c_node, 4)
    assert lib.node_stored(late.c_node) == 200
    run(late, 1)
    assert [e["type"] for e in late.events[-2:]] == ["boot", "circulation"] and late.events[-1]["ts"] == late.events[-2]["ts"].replace("05.000", "06.000")


def test_the_oldest_records_go_first_when_the_storage_is_full():
    node = make(5)
    node.keep_events = True
    pauses(node, 150)
    again = node.restart()
    run(again, 1)
    assert 199 <= len(again.events) <= 202 and again.events[-2]["type"] == "boot"
    again.keep_events = True
    pauses(again, 1)
    stored = lib.node_stored(again.c_node)
    lib.node_confirm(again.c_node, 12345)  # an unknown number changes nothing
    assert lib.node_stored(again.c_node) == stored > 0


def test_records_made_without_a_clock_get_the_right_time_later():
    node = make(time_valid=False)
    run(node, 100)
    assert not node.events and node.outbox[0][1]["ts"].startswith("1970-01-01")
    lib.node_time(node.c_node, node.epoch())
    run(node, 1)
    boot, started = node.events[:2]
    assert boot["ts"] == "2026-12-17T03:00:00.000Z" and started["ts"] == "2026-12-17T03:00:01.000Z"
    # A record of an earlier start without a clock: its real time is lost, the start of this boot is the best answer
    first = make(time_valid=False)
    run(first, 50)
    second = first.restart()
    run(second, 10)
    lib.node_time(second.c_node, second.epoch())
    run(second, 1)
    assert second.events[0]["ts"] == "2026-12-17T03:00:50.000Z"


def test_commands_need_a_valid_clock():
    node = make(5, time_valid=False)
    assert command(node, "circulation", "pause", duration_sec=60) is None
    assert node.pump


@pytest.mark.parametrize("text,expected", [("2026-12-17T01:30:00Z", "2026-12-17T01:30:00+00:00"), ("2026-12-17T08:30:00.25+07:00", "2026-12-17T01:30:00.250+00:00"),
                                           ("2028-02-29T23:59:59.999-00:30", "2028-03-01T00:29:59.999+00:00"), ("2026-12-17", None), ("2026-13-17T01:30:00Z", None),
                                           *[(t, None) for t in ("1969-12-31T00:00:00Z", "2026-00-01T00:00:00Z", "2026-01-00T00:00:00Z", "2026-01-32T00:00:00Z",
                                                                 "2026-01-01T24:00:00Z", "2026-01-01T-1:00:00Z", "2026-01-01T00:60:00Z", "2026-01-01T00:-1:00Z",
                                                                 "2026-01-01T00:00:61Z", "2026-01-01T00:00:-1Z", "2026-01-01T00:00:00.5/", "2026-01-01T00:00:00+07:00x")],
                                           ("2026-12-17T01:30:00", None), ("2026-12-17T01:30:00Zx", None), ("2026-12-17T01:30:00+07", None), ("", None)])
def test_time_texts(text, expected):
    assert lib.time_parse(text.encode()) == (round(datetime.fromisoformat(expected).timestamp() * 1000) if expected else -1)


def test_dates_are_written_correctly():
    for _ in range(300):
        start = datetime(1971, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=random.Random(_).randrange(4_000_000_000_000))
        node = FirmwareNode("t", start=start)
        assert datetime.fromisoformat(node.state()["ts"].replace("Z", "+00:00")) == start.replace(microsecond=start.microsecond // 1000 * 1000)


# ---- messages ----
def test_message_settings_and_size():
    node = make(5)
    config(node, CHANNELS, auto_ph=True, auto_ec=True)
    seen = {}
    lib.node_connected(node.c_node, 0)
    node.outbox.clear()
    run(node, 60)
    assert not node.outbox  # nothing old is sent after a reconnection
    lib.node_connected(node.c_node, 1)
    lib.node_connected(node.c_node, 1)
    for _ in range(60):
        lib.hydro_tick(node.c_node, 1000, c.byref(node._inputs(1)))
        while message := lib.node_message(node.c_node):
            topic, qos, retain, payload = message.decode().split(" ", 3)
            seen[topic] = (qos, retain)
            assert len(payload) < 4096 and json.loads(payload)["v"] == 1
    assert seen == {"state": ("1", "1"), "heartbeat": ("0", "0"), "telemetry": ("0", "0")}


BAD = [{"day_on_min": 0}, {"day_on_min": 61}, {"day_on_min": 2.5}, {"day_on_min": "5"}, {"day_off_min": 31}, {"night_on_min": 5}, {"night_on_min": 61, "night_off_min": 5},
       {"day_start": "24:00"}, {"day_start": "6:00"}, {"day_start": "06:60"}, {"day_start": "06:000"}, {"day_start": 6}, {"day_start": "xx:yy"}, {"day_start": "-1:00"}, {"day_start": "06:-1"}, {"day_start": "18:00"}, {"ph_min": 4.4}, {"ph_max": 7.6},
       {"ph_min": 6.5}, {"ec_min": 1.8}, {"ec_max": 3.1}, {"battery_low_v": 2}, {"auto_ph": 1}, {"pulse_sec": 11}, {"lockout_min": 4}, {"ab_wait_sec": 4},
       {"daily_limit_sec": 301}, {"programme_mode": "off"}, {"programme_mode": 1}, {"ph_reset": -1}, {"tank_depth_cm": 0}, {"ph_min": None}]


@pytest.mark.parametrize("change", BAD, ids=str)
def test_settings_outside_the_limits_are_refused(change):
    node = make()
    assert config(node, ph_min=5.6)
    assert not config(node, **change)
    assert node.cfg["ph_min"] == 5.6 and node.restart().cfg["ph_min"] == 5.6


BAD_PINS = [{"ph": "gpio25"}, {"ph": "adc0"}, {"circulation": "exp1"}, {"circulation": "gpio34"}, {"ph_up": "gpio23"}, {"ph_up": "gpio6"}, {"ph_up": "gpio99"},
            {"ph_up": 16}, {"ph_up": "gpio16x"}, {"solution_temp": "gpio36"}, {"float": None}, {"circulation": None}]


@pytest.mark.parametrize("change", BAD_PINS, ids=str)
def test_unusable_channels_are_refused(change):
    node = make()
    assert config(node, CHANNELS)
    assert not config(node, {k: v for k, v in {**CHANNELS, **change}.items() if v is not None})
    assert not config(node, [])


def test_new_channels_stop_a_running_dose_first():
    node = make(605)
    assert command(node, "ph_up", "dose", duration_sec=10) == "ok"
    run(node, 1)
    assert config(node, {**CHANNELS, "ph_up": "gpio21"})
    assert not node.pulse and lib.hydro_pin(node.c_node, 9) == 21
    assert node.events[-1]["data"]["result"] == "interrupted"
    run(node, 10)
    assert reading(node, "ph")[1] == "good"
    assert [lib.hydro_pin(node.restart().c_node, p) for p in (PH, TEMP, LEVEL, CIRCULATION)] == [34, 4, 27, 23]


def test_parts_disabled_by_the_admin_are_not_used():
    node = make(605)
    keep = ("ph", "ec", "solution_temp", "float", "flow", "circulation", "ph_up", "nutrient_a")
    assert config(node, {k: CHANNELS[k] for k in keep}, auto_ph=True, auto_ec=True)
    node.faults = {"ph_high", "ec_low", "mains_loss", "battery_disconnected"}
    run(node, 700)
    assert "dose" not in kinds(node) and "level" not in node.readings
    assert command(node, "ph_down", "dose", duration_sec=1) == "rejected"
    supply = node.state()["supply"]
    assert supply["mains"] and supply["battery"] == "ok"


def test_unknown_commands_are_refused_and_broken_messages_ignored():
    node = make(605)
    for channel, action in (("circulation", "dose"), ("ph_up", "run"), ("node", "run"), ("pump9", "run"), ("ph", "dose"), ("", "")):
        assert command(node, channel, action, duration_sec=60) == "rejected"
    assert command(node, "node", "maintenance", duration_sec=0) == "ok"
    rng = random.Random(7)
    good = json.dumps({"v": 1, "cmd_id": "x", "expires_at": "2030-01-01T00:00:00Z", "channel": "circulation", "action": "pause", "params": {"duration_sec": 600}}).encode()
    for number in range(3000):
        raw = bytearray(good)
        for _ in range(rng.randint(1, 6)):
            raw[rng.randrange(len(raw))] = rng.randrange(256)
        raw = bytes(raw[: rng.randint(0, len(raw))])
        lib.node_command(node.c_node, raw, len(raw), 0)
        lib.node_config(node.c_node, raw, len(raw))
    for body in (None, [], 5, "x", {}, {"v": 2}, {"v": 1, "version": "4", "hydro": {}}, {"v": 1, "version": 0, "hydro": {}}, {"v": 1, "version": 9}):
        node.on_config(body)
        node.on_command(body)
    assert node.state()["config_version"] == 0
    for body in ({"v": 1, "cmd_id": "y" * 41}, {"v": 1, "cmd_id": "z", "expires_at": 5}):
        node.outbox.clear()
        node.on_command(body)
        assert not [t for t, _ in node.outbox if t == "ack"]


def test_a_used_command_number_is_remembered_for_the_next_50():
    node = make(5)
    body = {"v": 1, "cmd_id": "first", "expires_at": "2027-01-01T00:00:00Z", "channel": "circulation", "action": "resume"}
    node.on_command(body)
    for number in range(49):
        assert command(node, "circulation", "resume") == "ok"
    node.outbox.clear()
    node.on_command(body)
    assert not [t for t, _ in node.outbox if t == "ack"]
