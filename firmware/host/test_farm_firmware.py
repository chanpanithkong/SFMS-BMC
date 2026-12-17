"""House and poultry rules that only the firmware has: pins, push-buttons, storage, sensor bytes and message checks.

The rules they share with the simulator are in backend/tests/test_farm_logic.py.
"""
import ctypes as c
import json
import random
from datetime import datetime, timedelta, timezone

import pytest
from farm_firmware import SENSORS, FirmwareHouse, FirmwarePoultry
from library import lib

from simulator.farm import PoultryNode

START = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)
count = 0


def run(node, seconds, step=1.0):
    for _ in range(round(seconds / step)):
        node.tick(step)


def command(node, channel, action, **params):
    global count
    count += 1
    node.outbox.clear()
    node.on_command({"v": 1, "cmd_id": f"f{count}", "expires_at": (node.now + timedelta(seconds=10)).isoformat(), "channel": channel, "action": action, "params": params})
    acks = [b for t, b in node.outbox if t == "ack"]
    return (acks[0]["reason"] or "ok") if acks else None


def config(node, settings, channels):
    """True when the node reports the new version."""
    version = node.state()["config_version"] + 1
    node.on_config({"v": 1, "version": version, "channels": channels, node.section: settings}, exact=True)
    return node.state()["config_version"] == version


def events(node, kind):
    return [e["data"] for e in node.events if e["type"] == kind]


# ---------------------------------------------------------------- house
def house(outputs=None, channels=None, **options):
    node = FirmwareHouse("house-t", start=START, **options)
    assert config(node, {"outputs": outputs or {"lamp_1": {"kind": "lamp", "restore": True, "button": "gpio34"}, "fan_2": {"kind": "fan", "button": "gpio32"},
                                                "appliance_3": {"kind": "appliance", "max_runtime_sec": 7200}}},
                  channels or {"lamp_1": "gpio23", "fan_2": "gpio22", "appliance_3": "gpio19"})
    return node


LAMP_BUTTON = 1 << 34


def test_outputs_follow_their_pins():
    node = house()
    assert node.pins() == []
    command(node, "lamp_1", "on")
    command(node, "appliance_3", "on")
    assert node.pins() == [19, 23]
    run(node, 7199)
    assert node.pins() == [19, 23]
    run(node, 1)
    assert node.pins() == [23] and events(node, "cutoff") == [{"channel": "appliance_3", "result": "off", "duration_sec": 7200}]


def test_cut_off_needs_no_network_and_no_clock():
    node = house()
    command(node, "appliance_3", "on")
    lib.node_connected(node.c_node, 0)
    run(node, 7200)
    assert node.pins() == []
    assert node.restart(time_valid=False).pins() == []


def test_button_ignores_bounces_and_counts_once():
    node = house()
    run(node, 1, 0.02)
    for closed in (1, 0, 1, 0, 1):  # bounces shorter than 40 ms
        node.tick(0.01, closed * LAMP_BUTTON)
    assert node.pins() == []
    for _ in range(200):  # held for 4 s
        node.tick(0.02, LAMP_BUTTON)
    assert node.pins() == [23]
    run(node, 1, 0.02)
    node.tick(0.02, LAMP_BUTTON)  # a short disturbance
    run(node, 1, 0.02)
    assert node.pins() == [23] and events(node, "output") == [{"channel": "lamp_1", "result": "on", "source": "button"}]


def test_button_that_hangs_at_the_start_does_nothing():
    node = house()
    for _ in range(100):
        node.tick(0.02, LAMP_BUTTON)
    assert node.pins() == []


def test_button_works_without_a_login():
    again = house().restart(time_valid=False)
    lib.node_connected(again.c_node, 0)
    for closed in (0, LAMP_BUTTON):
        for _ in range(5):
            again.tick(0.02, closed)
    assert again.pins() == [23]


@pytest.mark.parametrize("outputs,channels", [
    ({"lamp_1": {"kind": "lamp"}}, {}),
    ({"lamp_1": {"kind": "lamp"}}, None),
    ({"lamp_1": {"kind": "lamp"}}, {"lamp_1": "exp1"}),
    ({"lamp_1": {"kind": "lamp"}}, {"lamp_1": "gpio34"}),  # input only
    ({"lamp_1": {"kind": "lamp"}}, {"lamp_1": "gpio12"}),  # selects the flash voltage at boot
    ({"lamp_1": {"kind": "lamp"}, "lamp_2": {"kind": "lamp"}}, {"lamp_1": "gpio23", "lamp_2": "gpio23"}),
    ({"lamp_1": {"kind": "lamp", "button": "gpio23"}}, {"lamp_1": "gpio23"}),
    ({"lamp_1": {"kind": "lamp", "button": "gpio1"}}, {"lamp_1": "gpio23"}),
    ({"lamp_1": {"kind": "lamp", "restore": "yes"}}, {"lamp_1": "gpio23"}),
    ({"lamp_1": {"kind": "heater"}}, {"lamp_1": "gpio23"}),
    ({"lamp_1": {}}, {"lamp_1": "gpio23"}),
    ({"lamp 1": {"kind": "lamp"}}, {"lamp 1": "gpio23"}),
    ({"": {"kind": "lamp"}}, {"": "gpio23"}),
    ({"a" * 25: {"kind": "lamp"}}, {"a" * 25: "gpio23"}),
    ({"appliance_1": {"kind": "appliance"}}, {"appliance_1": "gpio23"}),
    ({"appliance_1": {"kind": "appliance", "max_runtime_sec": 59}}, {"appliance_1": "gpio23"}),
    ({"appliance_1": {"kind": "appliance", "max_runtime_sec": 7201}}, {"appliance_1": "gpio23"}),
    ({"appliance_1": {"kind": "appliance", "max_runtime_sec": 90.5}}, {"appliance_1": "gpio23"}),
    ({"appliance_1": {"kind": "appliance", "max_runtime_sec": None}}, {"appliance_1": "gpio23"}),
    ([], {}),
    (None, {}),
])
def test_house_refuses_a_wrong_configuration(outputs, channels):
    node = house()
    command(node, "lamp_1", "on")
    assert not config(node, {"outputs": outputs}, channels) and node.pins() == [23]


def test_house_takes_fourteen_outputs_and_stays_below_the_message_limit():
    pins = [4, 13, 14, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32]
    outputs = {f"appliance_{n}": {"kind": "appliance", "max_runtime_sec": 3600} for n in range(101, 115)}
    node = house(outputs, dict(zip(outputs, (f"gpio{p}" for p in pins))))
    for key in outputs:
        assert command(node, key, "on") == "ok"
    assert node.pins() == pins and len(lib.node_state(node.c_node)) < 4096 and len(node.saved("config")) < 4000
    more = {**outputs, "lamp_1": {"kind": "lamp"}}
    assert not config(node, {"outputs": more}, {**dict(zip(outputs, (f"gpio{p}" for p in pins))), "lamp_1": "gpio33"})


def test_a_moved_or_changed_output_starts_off():
    node = house()
    for key in ("lamp_1", "fan_2", "appliance_3"):
        command(node, key, "on")
    assert config(node, {"outputs": {"lamp_1": {"kind": "lamp", "button": "gpio35"}, "fan_2": {"kind": "fan"}, "appliance_3": {"kind": "appliance", "max_runtime_sec": 600}}},
                  {"lamp_1": "gpio23", "fan_2": "gpio19", "appliance_3": "gpio22"})
    assert node.pins() == [23]  # nothing is switched ON because of its old state


def test_house_storage_failures():
    node = house()
    lib.flash_fail(node.flash, 1, 0)
    assert not config(node, {"outputs": {}}, {}) and set(node.state()["outputs"]) == {"lamp_1", "fan_2", "appliance_3"}
    assert command(node, "lamp_1", "on") == "ok" and node.pins() == [23]  # a lamp still works
    lib.flash_fail(node.flash, 0, 0)
    command(node, "lamp_1", "on")
    assert node.restart().pins() == [23]
    lib.flash_fail(node.flash, 0, 1)
    again = node.restart()
    assert again.pins() == [] and again.state()["outputs"] == {} and again.state()["config_version"] == 0
    lib.flash_fail(node.flash, 0, 0)
    assert node.restart().state()["config_version"] == 1  # the stored settings were not overwritten


def test_flash_is_written_only_after_a_change():
    node = house()
    before = lib.flash_saves(node.flash)
    for _ in range(5):
        command(node, "fan_2", "on")  # not restored
        command(node, "appliance_3", "on")
        command(node, "lamp_1", "on")
        run(node, 60)
    assert lib.flash_saves(node.flash) == before + 1


def test_house_refuses_wrong_commands():
    node = house()
    assert command(node, "lamp_1", "on", duration_sec=86401) == "duration_out_of_range"
    assert command(node, "lamp_1", "on", duration_sec=0.5) == "duration_out_of_range"
    assert command(node, "fan", "on") == command(node, "node", "restart") == command(node, "", "") == "rejected"
    command(node, "node", "maintenance", duration_sec=300)
    assert command(node, "node", "maintenance", duration_sec=0) == "ok" and command(node, "lamp_1", "on") == "ok"
    assert [e["result"] for e in events(node, "maintenance")] == ["started", "ended"]


# ---------------------------------------------------------------- poultry
CHANNELS = {**SENSORS, "fan": "gpio23", "heat_lamp": "gpio25", "lights": "gpio26"}


def coop(air=29.0, brooder=32.0, start=START, settings=None, **options):
    node = FirmwarePoultry("coop-t", start=start, **options)
    node.model = False
    node.air["temperature"], node.probes[min(node.probes)] = air, brooder
    assert config(node, settings or {}, CHANNELS)
    return node


def test_no_false_alarm_before_the_sensors_had_time():
    node = coop()
    node.faults = {"ambient_sensor", "brooder_probe", "water_probe"}
    run(node, 4.9, 0.1)
    assert not node.failsafes and not node.on["fan"] and not node.on["heat_lamp"] and not [b for t, b in node.outbox if t == "telemetry"]
    assert command(node, "heat_lamp", "on", duration_sec=600) == "failsafe_active"
    node.faults = set()
    run(node, 1, 0.1)
    assert not node.failsafes and not events(node, "failsafe")
    assert [r["quality"] for t, b in node.outbox if t == "telemetry" for r in b["readings"]] == ["good"] * 4


def test_fan_runs_soon_after_a_start_without_any_network():
    again = coop(33).restart(time_valid=False)
    lib.node_connected(again.c_node, 0)
    run(again, 6, 0.1)
    assert again.on["fan"] and not again.on["heat_lamp"]


def test_lost_air_sensor_starts_the_fan_within_70_seconds():
    node = coop(29)
    run(node, 31)
    node.faults = {"ambient_sensor"}
    run(node, 59)
    assert not node.on["fan"]
    run(node, 5)  # the driver adds up to 5 s before it gives up a sensor
    assert node.on["fan"]


def test_probe_choice_is_stored_once():
    node = FirmwarePoultry("coop-t", start=START)
    node.model = False
    first, second = sorted(node.probes)
    water = node.probes.pop(second)
    run(node, 6)
    assert node.saved("probes").decode() == f"{first} {'0' * 16}" and node.readings["water_temp"] is None
    assert [r["metric"] for t, b in node.outbox if t == "telemetry" for r in b["readings"]] == ["temperature", "humidity", "brooder_temp"]
    node.probes["2800000000000001"] = water  # sorts before the first one, which keeps its job
    run(node, 6)
    assert node.saved("probes").decode() == f"{first} 2800000000000001" and node.readings["water_temp"] == water
    saves = lib.flash_saves(node.flash)
    run(node, 600)
    assert lib.flash_saves(node.flash) == saves
    node.probes = {second: 25.0, first: 30.0}  # a new water probe is found by itself
    run(node, 6)
    assert node.readings["water_temp"] == 25.0 and node.readings["brooder_temp"] == 30.0


def test_single_probe_measures_water_when_the_brooder_part_is_disabled():
    node = FirmwarePoultry("coop-t", start=START)
    node.model = False
    node.probes = {"28ff000000000009": 24.0}
    assert config(node, {}, {k: v for k, v in CHANNELS.items() if k != "brooder_temp"})
    run(node, 6)
    assert node.readings["water_temp"] == 24.0 and node.failsafes == ["brooder_probe"] and not node.on["heat_lamp"]
    assert "brooder_temp" not in [r["metric"] for t, b in node.outbox if t == "telemetry" for r in b["readings"]]


GOOD = {"fan_on": 33.0, "fan_off": 31.0}


@pytest.mark.parametrize("settings", [
    {"fan_on": 25.9}, {"fan_on": 38.1}, {"fan_off": 23.9}, {"fan_off": 31.6}, {"fan_on": "33"}, {"fan_on_fault": 1}, {"lamp_setpoint": 19.9}, {"lamp_setpoint": 35.1},
    {"lights_on": "24:00"}, {"lights_on": "5:00"}, {"lights_on": 5}, {"light_hours": 24.5}, {"light_hours": -1},
    {"brooder_probe": "28ff"}, {"brooder_probe": "10ff64a1b2c30401"}, {"brooder_probe": "28FF64A1B2C30401"}, {"water_probe": 5},
    {"brooder_probe": "28ff64a1b2c30401", "water_probe": "28ff64a1b2c30401"},
    {"brooding_enabled": True}, {"brooding_enabled": True, "brooding_start": "2026-12-17", "brooding_steps": []},
    {"brooding_start": "2026-13-01"}, {"brooding_start": "2026-12-17x"}, {"brooding_start": 7},
    {"brooding_steps": 5}, {"brooding_steps": [{"day": 0, "setpoint": 30}]}, {"brooding_steps": [{"day": 101, "setpoint": 30}]}, {"brooding_steps": [{"day": 1}]},
    {"brooding_steps": [7]}, {"brooding_steps": [{"day": 1, "setpoint": 36}]}, {"brooding_steps": [{"day": d, "setpoint": 30} for d in range(1, 14)]},
])
def test_poultry_refuses_wrong_settings(settings):
    node = coop()
    before = node.saved("config")
    assert not config(node, {**settings}, CHANNELS) and node.saved("config") == before
    assert config(node, GOOD, CHANNELS) and node.cfg["fan_on"] == 33.0


@pytest.mark.parametrize("change", [
    {"temperature": None}, {"fan": None}, {"temperature": "gpio34"}, {"humidity": "gpio34"}, {"fan": "gpio25"}, {"fan": "gpio4"}, {"fan": "gpio21"}, {"lights": "gpio22"},
    {"fan": "gpio34"}, {"fan": "exp1"}, {"water_temp": "gpio13"}, {"brooder_temp": "gpio21", "water_temp": "gpio21"}, {"brooder_temp": "gpio34", "water_temp": "gpio34"},
])
def test_poultry_refuses_wrong_channels(change):
    node = coop()
    assert not config(node, {}, {k: v for k, v in {**CHANNELS, **change}.items() if v}) and node.nvs["channels"] == CHANNELS


def test_poultry_settings_and_pins_are_stored_completely():
    settings = {"fan_on": 31.5, "fan_off": 29.5, "fan_on_fault": False, "lamp_setpoint": 30.0, "lights_on": "22:15", "light_hours": 13.5, "brooder_probe": "28ff64a1b2c30402",
                "water_probe": "28ff64a1b2c30401", "brooding_enabled": True, "brooding_start": "2028-02-29",
                "brooding_steps": [{"day": 1, "setpoint": 34.0}, {"day": 8, "setpoint": 31.5}]}
    channels = {"temperature": "i2c", "brooder_temp": "gpio13", "water_temp": "gpio13", "fan": "gpio4"}
    node = FirmwarePoultry("coop-t", start=START)
    assert config(node, {**settings, "brooding_steps": settings["brooding_steps"][::-1]}, channels)  # any order
    again = node.restart()
    assert again.cfg == settings and again.nvs["channels"] == channels
    assert config(again, {"brooder_probe": None, "water_probe": None, "brooding_enabled": False, "brooding_start": None, "brooding_steps": []}, channels)
    assert again.restart().cfg["brooder_probe"] is None and again.restart().cfg["brooding_start"] is None


def test_poultry_storage_failures():
    node = coop(29, settings=GOOD)
    lib.flash_fail(node.flash, 1, 0)
    assert not config(node, {"fan_on": 30.0, "fan_off": 28.0}, CHANNELS) and node.cfg["fan_on"] == 33.0
    run(node, 10)
    assert not node.on["fan"] and node.readings["brooder_temp"] == 32.0
    lib.flash_fail(node.flash, 0, 1)
    again = node.restart()
    assert again.cfg["fan_on"] == 32.0 and again.state()["config_version"] == 0
    again.air["temperature"] = 33.0
    run(again, 10)
    assert again.on["fan"]  # the default limits still protect the birds
    for key, value in (("config", b'{"version": 3}'), ("setpoint", b"99"), ("probes", b"x")):
        lib.flash_set(node.flash, 0, key.encode(), value)
    lib.flash_fail(node.flash, 0, 0)
    last = node.restart()
    run(last, 10)
    assert last.cfg["fan_on"] == 32.0 and last.setpoint() == 32.0 and last.readings["brooder_temp"] == 32.0


def test_programme_before_its_start_uses_the_first_step():
    steps = [{"day": 1, "setpoint": 34.0}, {"day": 8, "setpoint": 31.0}]
    node = coop(settings={"brooding_enabled": True, "brooding_start": "2026-12-27", "brooding_steps": steps})
    assert node.setpoint() == 34.0
    unset = coop(time_valid=False, settings={"brooding_enabled": True, "brooding_start": "2026-12-17", "brooding_steps": steps})
    assert unset.setpoint() == 32.0  # no clock and nothing stored


def test_firmware_decides_like_the_simulator():
    """The same random weather, faults and commands for both."""
    chance = random.Random(5)
    for _ in range(12):
        settings = {"fan_on": chance.choice([30.0, 32.0]), "fan_off": 29.0, "fan_on_fault": chance.random() < 0.7, "lamp_setpoint": chance.choice([28.0, 33.0]),
                    "lights_on": chance.choice(["05:00", "10:30"]), "light_hours": chance.choice([0, 8, 16, 24])}
        nodes = [cls("coop-t", start=START) for cls in (PoultryNode, FirmwarePoultry)]
        for node in nodes:
            node.model = False
            node.on_config({"v": 1, "version": 1, "channels": CHANNELS, "poultry": settings})
        for step in range(60):
            air, brooder = round(chance.uniform(25, 35), 1), round(chance.uniform(26, 40), 1)
            faults = {f for f in ("ambient_sensor", "brooder_probe", "brooder_85", "water_probe") if chance.random() < 0.12}
            order = chance.choice([None, ("fan", "on"), ("fan", "off"), ("heat_lamp", "on"), ("heat_lamp", "off"), ("lights", "off"), ("lights", "auto"), ("node", "maintenance")])
            answers = []
            for node in nodes:
                node.air["temperature"], node.faults = air, faults
                node.probes[min(node.probes)] = brooder
                run(node, 75)
                answers.append(order and command(node, *order, duration_sec=300 + step))
                run(node, 10)
            a, b = (n.state() for n in nodes)
            assert answers[0] == answers[1], (step, order)
            assert (a["outputs"], a["failsafes"], a["setpoint"], a["maintenance_sec"]) == (b["outputs"], b["failsafes"], b["setpoint"], b["maintenance_sec"]), step


def test_heat_lamp_probe_is_chosen_again_when_it_becomes_the_water_probe():
    node = coop()
    run(node, 6)
    first, second = sorted(node.probes)
    assert config(node, {"water_probe": first}, CHANNELS)
    run(node, 6)
    assert node.readings["brooder_temp"] == node.probes[second] and node.readings["water_temp"] == node.probes[first]


def test_maintenance_can_end_early_and_allows_off():
    node = coop()
    run(node, 6)
    command(node, "node", "maintenance", duration_sec=600)
    assert command(node, "lights", "off", duration_sec=600) == "ok" and command(node, "lights", "auto") == "maintenance_active"
    assert command(node, "node", "maintenance", duration_sec=0) == "ok" and node.source["lights"] == "override"  # a new order is kept
    home = house()
    command(home, "node", "maintenance", duration_sec=600)
    assert command(home, "lamp_1", "off") == "ok" and command(home, "lamp_1", "blink") == "maintenance_active"


@pytest.mark.parametrize("make", [house, coop])
def test_the_same_version_is_applied_once(make):
    node = make()
    before = lib.flash_saves(node.flash)
    node.on_config({"v": 1, "version": 1, "channels": CHANNELS, "house": {"outputs": {}}, "poultry": {}}, exact=True)
    assert lib.flash_saves(node.flash) == before


def test_only_moved_pins_need_a_restart():
    node = coop()
    old = node.stored_config()["channels"]
    for channels, moved in (({**CHANNELS, "lights": "gpio27"}, 1), ({k: v for k, v in CHANNELS.items() if k != "water_temp"}, 0), (CHANNELS | {"brooder_temp": "gpio13", "water_temp": "gpio13"}, 1)):
        assert lib.poultry_pins_differ(json.dumps(old).encode(), json.dumps(channels).encode()) == moved


# ---------------------------------------------------------------- sensor bytes
def crc(a, b):
    value = 0xFF
    for byte in (a, b):
        value ^= byte
        for _ in range(8):
            value = (value << 1 ^ 0x31) & 0xFF if value & 0x80 else value << 1 & 0xFF
    return value


def test_sht31_values_and_checksum():
    assert crc(0xBE, 0xEF) == 0x92  # example of the data sheet
    out = (c.c_double * 2)()
    raw = bytes([0x66, 0x66, crc(0x66, 0x66), 0x80, 0x00, crc(0x80, 0x00)])
    assert lib.sht31_parse(raw, out) and list(out) == pytest.approx([25.0, 50.0], abs=0.01)
    for place in range(6):
        assert not lib.sht31_parse(raw[:place] + bytes([raw[place] ^ 4]) + raw[place + 1:], out)


def bosch_integer(t, h1, h2, h3, h4, h5, h6, adc_t, adc_h):
    """The other version in the BME280 data sheet, with whole numbers (section 4.2.3)"""
    v1 = ((adc_t >> 3) - (t[0] << 1)) * t[1] >> 11
    v2 = (((adc_t >> 4) - t[0]) * ((adc_t >> 4) - t[0]) >> 12) * t[2] >> 14
    fine = v1 + v2
    x = fine - 76800
    x = (((adc_h << 14) - (h4 << 20) - h5 * x) + 16384 >> 15) * ((((x * h6 >> 10) * ((x * h3 >> 11) + 32768) >> 10) + 2097152) * h2 + 8192 >> 14)
    x -= ((x >> 15) * (x >> 15) >> 7) * h1 >> 4
    return (fine * 5 + 128 >> 8) / 100, (min(max(x, 0), 419430400) >> 12) / 1024


def test_bme280_matches_the_whole_number_formula():
    t, out = (27504, 26435, -1000), (c.c_double * 2)()
    assert bosch_integer(t, 75, 370, 0, 313, 50, 30, 519888, 30000)[0] == 25.08  # example of the BMP280 data sheet
    for h4, h5, h6 in ((313, 50, 30), (340, -3, -20)):
        low = bytearray(26)
        low[0:6] = b"".join(v.to_bytes(2, "little", signed=v < 0) for v in t)
        low[25] = 75
        high = (370).to_bytes(2, "little") + bytes([0, h4 >> 4 & 0xFF, (h4 & 15) | (h5 & 15) << 4, h5 >> 4 & 0xFF, h6 & 0xFF])
        for adc_t in (480000, 519888, 560000):
            for adc_h in (22000, 30000, 36000, 45000):
                raw = bytes([0, 0, 0, adc_t >> 12, adc_t >> 4 & 0xFF, (adc_t & 15) << 4, adc_h >> 8, adc_h & 0xFF])
                assert lib.bme280_parse(bytes(low), high, raw, out) == 1
                assert list(out) == pytest.approx(bosch_integer(t, 75, 370, 0, h4, h5, h6, adc_t, adc_h), abs=0.1)
    assert lib.bme280_parse(bytes(low), high, bytes([0x80, 0, 0, 0x80, 0, 0, 0x80, 0]), out) == 0  # never measured
    assert lib.bme280_parse(bytes(26), high, raw, out) == lib.bme280_parse(b"\xff" * 26, b"\xff" * 7, raw, out) == -1


# ---------------------------------------------------------------- messages
@pytest.mark.parametrize("node_class", [FirmwareHouse, FirmwarePoultry])
def test_bad_messages_change_nothing(node_class):
    node = node_class("farm-t", start=START)
    before = node.state()["config_version"]
    for body in ([], {}, {"v": 1}, {"v": 2, "version": 9, "house": {"outputs": {}}, "poultry": {}}, {"v": 1, "version": 0, "house": {"outputs": {}}, "poultry": {}},
                 {"v": 1, "version": "9", "house": {"outputs": {}}, "poultry": {}}, {"v": 1, "version": 9, "hydro": {}}, {"v": 1, "version": 9, "poultry": {}, "channels": []}):
        raw = json.dumps(body).encode()
        lib.node_config(node.c_node, raw, len(raw))
        lib.node_command(node.c_node, raw, len(raw), 0)
    for raw in (b"", b"{", b"\xff\xfe", b"[" * 3000):
        lib.node_config(node.c_node, raw, len(raw))
        lib.node_command(node.c_node, raw, len(raw), 0)
    assert node.state()["config_version"] == before


def test_records_wait_while_offline():
    node = coop(29)
    node.keep_events = True
    for turn in range(60):
        node.air["temperature"] = 33.0 if turn % 2 else 28.0
        run(node, 10)
    again = node.restart()
    run(again, 1)
    changes = [e for e in again.events if e["type"] == "failsafe" and e["data"]["channel"] == "fan_hot"]
    assert len(changes) == 60 - 1 and len({e["event_id"] for e in again.events}) == len(again.events)
