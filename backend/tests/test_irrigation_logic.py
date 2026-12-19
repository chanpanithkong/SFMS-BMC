"""FR-IRR rules of the irrigation node (SRS section 3.9), checked on the simulated node alone.

`make -C firmware/host test` runs the same tests on the C++ logic of the ESP32 firmware as well.
"""
import os
from datetime import datetime, timedelta, timezone

import pytest

from simulator import irrigation

CLASSES = [irrigation.IrrigationNode]
if os.environ.get("SFMS_FIRMWARE_LIB"):
    from irrigation_firmware import FirmwareIrrigation

    CLASSES.append(FirmwareIrrigation)

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)  # Thursday 10:00 in Phnom Penh
PUMP = {"pump": "gpio23", "main_valve": "gpio22", "float": "gpio33", "flow": "gpio26", "rain": "gpio27",
        "bed_1": "gpio16", "bed_2": "gpio17", "bed_3": "gpio18", "moisture_1": "gpio34", "moisture_2": "gpio35"}
MAINS = {k: v for k, v in PUMP.items() if k not in ("pump", "float")}
count = 0


@pytest.fixture(autouse=True, params=CLASSES, ids=["simulator", "firmware"][:len(CLASSES)])
def node_class(request):
    global Node
    Node = request.param


def command(node, channel, action, **params):
    global count
    count += 1
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": f"c{count}", "issued_at": node.now.isoformat(), "expires_at": (node.now + timedelta(seconds=10)).isoformat(),
                     "channel": channel, "action": action, "params": params})
    acks = [b for t, b in node.outbox if t == "ack"]
    return (acks[0]["reason"] or "ok") if acks else None


def answer(node, channel, action, **params):
    command(node, channel, action, **params)
    return next(b for t, b in node.outbox if t == "ack")["data"]


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


def records(node, result=None):
    found = [e["data"] for e in node.nvs["events"] if e["type"] == "irrigation"]
    return [r for r in found if result is None or r["result"] == result]


def bed(**settings):
    return {"mode": "timer", "probe": None, "run_limit_min": 30, "daily_limit_min": 60, "times": [], **settings}


def configure(node, channels=PUMP, source="pump", beds=None, **zone):
    beds = beds if beds is not None else {"bed_1": bed(probe="moisture_1"), "bed_2": bed(probe="moisture_2"), "bed_3": bed()}
    node.on_config({"v": 1, "version": node.nvs["version"] + 1, "channels": channels,
                    "irrigation": {"source": source, "beds_at_once": 1, "rain_hold_h": 6, "beds": beds, **zone}})


def make(channels=PUMP, source="pump", start=START, **kwargs):
    node = Node("irr-t", start=start, seed=1)
    node.soil = {"moisture_1": 45.0, "moisture_2": 45.0}
    configure(node, channels, source, **kwargs)
    run(node, 1)
    return node


def outputs(node):
    return {k: v["on"] for k, v in node.state()["outputs"].items()}


def bed_state(node, key):
    return node.state()["irrigation"]["beds"][key]


# ---------------------------------------------------------------- settings
@pytest.mark.parametrize("change", [
    {"channels": {k: v for k, v in PUMP.items() if k != "float"}},  # a pump needs dry-run protection (FR-IRR-23)
    {"channels": {k: v for k, v in PUMP.items() if k != "pump"}},
    {"beds": {"bed_3": bed(mode="moisture")}},  # moisture without a probe (FR-IRR-24)
    {"beds": {"bed_1": bed(probe="moisture_1"), "bed_2": bed(probe="moisture_1")}},  # one probe for two beds
    {"beds": {"bed_9": bed()}},  # a bed without its valve
    {"beds": {"bed_1": bed(run_limit_min=121, daily_limit_min=200)}},  # above the firmware limit (FR-IRR-31)
    {"beds": {"bed_1": bed(run_limit_min=40, daily_limit_min=30)}},
    {"beds": {"bed_1": bed(mode="moisture", probe="moisture_1", start_pct=50, stop_pct=52)}},
    {"beds": {"bed_1": bed(times=[{"at": "25:00", "days": [1], "minutes": 5}])}},
    {"beds": {"bed_1": bed(times=[{"at": "06:00", "days": [1], "minutes": 5}] * 5)}},
    {"source": "well"},
    {"beds_at_once": 5},
])
def test_wrong_settings_are_refused(change):
    node = make()
    before, change = node.nvs["version"], dict(change)
    channels = change.pop("channels", PUMP)
    beds = change.pop("beds", None)
    configure(node, channels, beds=beds, **change)
    assert node.nvs["version"] == before


def test_a_new_water_source_stops_the_runs():
    node = make()
    command(node, "bed_1", "run", duration_sec=600)
    run(node, 10)
    configure(node, source="mains")
    run(node, 3)
    assert not any(outputs(node).values()) and records(node, "stopped")[0]["reason"] == "settings"


def test_flow_is_reported_at_once():
    """The state goes out when the water starts flowing, not only once a minute (FR-IRR-43)."""
    node = make()
    run(node, 40)
    command(node, "bed_1", "run", duration_sec=600)
    run(node, 6)
    sent = [b for t, b in node.outbox if t == "state"]
    assert outputs(node)["pump"] and sent[-1]["irrigation"]["flow"] is True


def test_mains_needs_no_pump_or_float():
    node = make(MAINS, "mains")
    assert node.state()["config_version"] == 1 and "pump" not in node.state()["outputs"]


# ---------------------------------------------------------------- safety
def test_everything_is_off_at_the_start():
    node = make()
    assert not any(outputs(node).values())


def test_valves_open_before_the_pump_and_close_after_it():
    node = make()
    assert command(node, "bed_1", "run", duration_sec=600) == "ok"
    assert outputs(node) == {"pump": False, "main_valve": True, "bed_1": True, "bed_2": False, "bed_3": False}
    run(node, 2)
    assert outputs(node)["pump"]
    run(node, 600)  # 600 s with water
    assert outputs(node) == {"pump": False, "main_valve": True, "bed_1": True, "bed_2": False, "bed_3": False}
    run(node, 2)
    assert not any(outputs(node).values())
    assert records(node, "done")[0]["minutes"] == pytest.approx(10, abs=0.1)


def test_stop_all_stops_the_pump_first():
    node = make()
    command(node, "bed_1", "run", duration_sec=600)
    run(node, 10)
    assert command(node, "irrigation", "stop_all") == "ok"
    assert outputs(node)["bed_1"] and not outputs(node)["pump"]
    run(node, 2)
    assert not any(outputs(node).values()) and records(node, "stopped")


def test_one_bed_at_a_time_on_a_pump():
    node = make()
    command(node, "bed_2", "run", duration_sec=120)
    command(node, "bed_1", "run", duration_sec=60)
    assert bed_state(node, "bed_1")["state"] == "queued"
    run(node, 30)
    assert outputs(node)["bed_2"] and not outputs(node)["bed_1"]
    run(node, 100)
    assert outputs(node)["bed_1"] and not outputs(node)["bed_2"]
    assert [r["channel"] for r in records(node)] == ["bed_2"]


def test_mains_runs_the_chosen_number_of_beds_together():
    node = make(MAINS, "mains", beds_at_once=2)
    for key in ("bed_1", "bed_2", "bed_3"):
        command(node, key, "run", duration_sec=300)
    assert [outputs(node)[k] for k in ("bed_1", "bed_2", "bed_3")] == [True, True, False]
    assert bed_state(node, "bed_3")["state"] == "queued"


def test_low_tank_stops_the_pump_at_once_and_waits_for_steady_water():
    node = make()
    command(node, "bed_1", "run", duration_sec=1800)
    run(node, 30)
    node.faults.add("tank_low")
    run(node, 1)
    assert not outputs(node)["pump"]
    run(node, 2)
    assert not any(outputs(node).values()) and records(node, "tank_low")
    assert node.state()["irrigation"]["tank"] == "low"
    assert command(node, "bed_1", "run", duration_sec=600) == "tank_low"
    for _ in range(6):  # a float that moves every 10 s never allows a start (FR-IRR-29)
        node.faults.symmetric_difference_update({"tank_low"})
        run(node, 10)
    node.faults.discard("tank_low")
    run(node, 59)
    assert command(node, "bed_1", "run", duration_sec=600) == "tank_low"
    run(node, 2)
    assert command(node, "bed_1", "run", duration_sec=600) == "ok"


def test_no_flow_stops_the_run():
    node = make()
    node.faults.add("no_flow")
    command(node, "bed_1", "run", duration_sec=1800)
    run(node, 31)
    assert outputs(node)["pump"]
    run(node, 3)
    assert not any(outputs(node).values()) and records(node, "no_flow")


def test_without_a_flow_sensor_there_is_no_flow_check():
    node = make({k: v for k, v in PUMP.items() if k != "flow"})
    node.faults.add("no_flow")
    command(node, "bed_1", "run", duration_sec=300)
    run(node, 120)
    assert outputs(node)["pump"] and node.state()["irrigation"]["flow"] is None


def test_run_limit_and_daily_limit():
    node = make()
    assert answer(node, "bed_3", "run", duration_sec=3600)["planned_sec"] == 1800
    run(node, 1810)
    assert records(node, "run_limit")[0]["minutes"] == pytest.approx(30, abs=0.1)
    command(node, "bed_3", "run", duration_sec=3600)
    run(node, 1810)
    assert bed_state(node, "bed_3")["used_sec"] == pytest.approx(3600, abs=5)
    assert command(node, "bed_3", "run", duration_sec=600) == "daily_limit"


def test_daily_limit_stops_a_run_and_is_kept_after_a_restart():
    node = make(beds={"bed_1": bed(run_limit_min=30, daily_limit_min=40)})
    command(node, "bed_1", "run", duration_sec=1800)
    run(node, 1805)
    command(node, "bed_1", "run", duration_sec=1800)
    run(node, 605)
    assert records(node, "daily_limit") and not outputs(node)["bed_1"]
    node = node.restart()
    run(node, 1)
    assert command(node, "bed_1", "run", duration_sec=600) == "daily_limit"


def test_schedule_that_would_pass_the_daily_limit_is_refused():
    node = make(beds={"bed_1": bed(run_limit_min=30, daily_limit_min=40)})
    command(node, "bed_1", "run", duration_sec=1800)
    run(node, 1805)
    assert command(node, "bed_1", "on", duration_sec=1200, trigger="schedule") == "daily_limit"
    assert command(node, "bed_1", "on", duration_sec=600, trigger="schedule") == "ok"


def test_maintenance_stops_and_blocks():
    node = make()
    command(node, "bed_1", "run", duration_sec=600)
    run(node, 10)
    assert command(node, "node", "maintenance", duration_sec=600) == "ok"
    run(node, 2)
    assert not any(outputs(node).values())
    assert command(node, "bed_1", "run", duration_sec=600) == "maintenance_active"


def test_power_cut_during_a_run():
    node = make()
    command(node, "bed_1", "run", duration_sec=1200)
    run(node, 400)
    node = node.restart()
    run(node, 1)
    assert not any(outputs(node).values())  # never resumed (FR-IRR-26)
    assert records(node, "interrupted")[0]["channel"] == "bed_1"
    run(node, 1200)
    assert not any(outputs(node).values())


@pytest.mark.parametrize("seconds", [None, 59, 3601, "600"])
def test_run_needs_a_duration(seconds):
    node = make()
    assert command(node, "bed_1", "run", **({} if seconds is None else {"duration_sec": seconds})) == "duration_out_of_range"
    assert command(node, "bed_9", "run", duration_sec=600) == "rejected"


def test_a_running_bed_is_not_started_twice():
    node = make()
    command(node, "bed_1", "run", duration_sec=600)
    assert command(node, "bed_1", "run", duration_sec=600) == "already_running"
    assert command(node, "bed_1", "stop") == "ok"
    run(node, 3)
    assert not outputs(node)["bed_1"]


# ---------------------------------------------------------------- watering
def at(day, hour, minute=0):
    """Phnom Penh time on 14 to 20 December 2026 (Monday to Sunday) as UTC."""
    return datetime(2026, 12, 13 + day, hour, minute, tzinfo=timezone.utc) - timedelta(hours=7)


def test_timer_runs_at_its_times_and_days():
    times = [{"at": "06:00", "days": [1, 3], "minutes": 5}, {"at": "17:30", "days": [1], "minutes": 2}]
    node = make(start=at(1, 5, 59), beds={"bed_3": bed(times=times)})
    run(node, 60)
    assert outputs(node)["bed_3"]
    run(node, 5 * 60 + 5)
    assert [(r["trigger"], r["result"]) for r in records(node)] == [("timer", "done")]
    run(node, 11.5 * 3600)
    assert [r["planned_min"] for r in records(node)] == [5, 2]
    run(node, 24 * 3600)  # Tuesday: nothing
    assert len(records(node)) == 2


def test_timer_waits_for_valid_time():
    node = Node("irr-t", start=at(1, 5, 59), seed=1, time_valid=False)
    configure(node, beds={"bed_3": bed(times=[{"at": "06:00", "days": [1], "minutes": 5}])})
    run(node, 600)
    assert not records(node) and not outputs(node)["bed_3"]


def moisture_node(**settings):
    node = make(start=at(1, 9), beds={"bed_1": bed(mode="moisture", probe="moisture_1", start_pct=35, stop_pct=55, rest_min=120, **settings)})
    return node


def test_moisture_starts_after_three_low_readings_and_stops_at_the_stop_level():
    node = moisture_node()
    node.soil["moisture_1"] = 30.0
    run(node, 20)
    assert not outputs(node)["bed_1"]
    run(node, 15)
    assert outputs(node)["bed_1"]
    run(node, 30 * 60)
    done = records(node)
    assert done[0]["result"] == "done" and done[0]["moisture_before"] < 35 and done[0]["moisture_after"] >= 55
    assert done[0]["minutes"] < 30


def test_moisture_rest_time_and_allowed_hours():
    node = moisture_node(run_limit_min=10)
    node.faults.add("blocked")
    node.soil["moisture_1"] = 30.0
    run(node, 11 * 60)
    assert records(node, "run_limit")
    run(node, 100 * 60)
    assert len(records(node)) == 1  # rest time
    run(node, 30 * 60)
    assert len(records(node)) == 2
    late_start = make(start=at(1, 19, 30), beds={"bed_1": bed(mode="moisture", probe="moisture_1")})
    late_start.soil["moisture_1"] = 30.0
    run(late_start, 600)
    assert not records(late_start)


def test_cycle_and_soak():
    node = moisture_node(cycle_on_min=5, cycle_off_min=10, run_limit_min=15)
    node.faults.add("blocked")
    node.soil["moisture_1"] = 30.0
    run(node, 30)
    run(node, 5 * 60)
    assert not outputs(node)["pump"]
    run(node, 3)
    assert not outputs(node)["bed_1"] and bed_state(node, "bed_1")["state"] == "soaking"
    run(node, 40 * 60)
    done = records(node)[0]
    assert done["result"] == "run_limit" and done["minutes"] == pytest.approx(15, abs=0.2)
    assert bed_state(node, "bed_1")["used_sec"] == pytest.approx(900, abs=10)


def test_faulty_probe_moisture_timer_uses_its_timer_and_moisture_waits():
    times = [{"at": "09:10", "days": [1], "minutes": 3}]
    node = make(start=at(1, 9), beds={"bed_1": bed(mode="moisture_timer", probe="moisture_1", times=times),
                                     "bed_2": bed(mode="moisture", probe="moisture_2")})
    node.faults.add("probe_fault")
    node.soil["moisture_2"] = 10.0
    run(node, 40)
    telemetry = [b for t, b in node.outbox if t == "telemetry"]
    assert telemetry[-1]["readings"][0]["quality"] == "fault"
    run(node, 15 * 60)
    assert [(r["channel"], r["trigger"]) for r in records(node)] == [("bed_1", "timer")]


def test_calibration():
    node = moisture_node()
    node.soil["moisture_1"] = 0.0
    run(node, 1)
    assert command(node, "moisture_1", "calibrate", point="wet") == "calibration_order"
    assert answer(node, "moisture_1", "calibrate", point="dry")["complete"] is False
    node.soil["moisture_1"] = 10.0
    run(node, 1)
    assert command(node, "moisture_1", "calibrate", point="wet") == "calibration_points_too_close"
    command(node, "moisture_1", "calibrate", point="dry")
    node.soil["moisture_1"] = 90.0
    run(node, 1)
    data = answer(node, "moisture_1", "calibrate", point="wet")
    assert data["complete"] and data["calibration"]["dry"] > data["calibration"]["wet"]
    run(node, 11)
    assert bed_state(node, "bed_1")["moisture"] == pytest.approx(100, abs=1)


def test_rain_skips_timer_runs_but_not_manual_ones():
    node = make(start=at(1, 5, 50), beds={"bed_3": bed(times=[{"at": "06:00", "days": [1], "minutes": 5}])}, rain_hold_h=1)
    node.faults.add("rain")
    run(node, 5 * 60)
    node.faults.discard("rain")
    run(node, 6 * 60)
    assert records(node)[0]["result"] == "skipped_rain"
    assert node.state()["irrigation"]["rain"] is True
    assert command(node, "bed_3", "on", duration_sec=600, trigger="schedule") == "rain_hold"
    assert command(node, "bed_3", "run", duration_sec=600) == "ok"
    run(node, 3600)
    assert node.state()["irrigation"]["rain"] is False


def leak(node):
    return node.state()["irrigation"]["leak"]


def test_flow_with_closed_valves_is_a_leak():
    node = make()
    node.faults.add("leak")
    run(node, 50)
    node.faults.clear()
    run(node, 2)
    node.faults.add("leak")  # the gap starts the time again
    run(node, 58)
    assert leak(node) is False
    run(node, 4)
    assert leak(node) is True and not any(outputs(node).values())
    assert command(node, "bed_1", "run", duration_sec=120) == "ok"  # watering goes on
    run(node, 130)
    assert leak(node) is True and records(node, "done")
    node.faults.clear()
    run(node, 58)
    assert leak(node) is True
    run(node, 4)
    assert leak(node) is False


def test_normal_watering_is_not_a_leak():
    node = make()
    command(node, "bed_1", "run", duration_sec=300)
    for _ in range(420):
        run(node, 1)
        assert leak(node) is False
    assert records(node, "done")


def test_no_leak_in_maintenance_or_without_a_flow_sensor():
    node = make()
    assert command(node, "node", "maintenance", duration_sec=300) == "ok"
    node.faults.add("leak")
    run(node, 290)
    assert leak(node) is False
    run(node, 80)  # the mode ended and the water still flows
    assert leak(node) is True
    configure(node, {k: v for k, v in PUMP.items() if k != "flow"})
    run(node, 70)
    assert leak(node) is None
