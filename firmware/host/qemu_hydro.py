"""The hydroponic node in the ESP32 emulator against the running server (development only, see emulator.py).

It makes one test zone and node, checks them from both sides, and removes them at the end.
"""
import threading
import time
from datetime import datetime

from emulator import Emulator, Line, api, check, clock_is_set, connect, finish, login, results, stall, summary, time_server, until

UID = "hydro-qemu"


def main():
    threading.Thread(target=time_server, daemon=True).start()
    line = Line()
    node = Emulator("hydro")

    node.power_on()
    node.wait("node>", 30)
    started = until(lambda: node.state()["circulation"]["on"], 30, 0.2)
    check("new node without any login starts circulation", started, f"{time.monotonic() - node.started:.1f} s after power on")

    login()
    zone = api("POST", "/admin/zones", {"name_en": "Firmware test tank", "name_km": "ធុងសាកល្បង", "type": "hydroponic"})["id"]
    device = api("POST", "/admin/devices", {"device_uid": UID, "type": "hydroponic_node", "zone_id": zone, "name_en": "Firmware test", "name_km": "សាកល្បង"})
    try:
        run(node, line, zone, device)
    finally:
        node.power_off()
        print("cleanup", api("DELETE", f"/admin/devices/{device['id']}"), api("DELETE", f"/admin/zones/{zone}"))
    summary()


def run(node, line, zone, device):
    path = f"/hydroponics/zones/{zone}"
    live = lambda: next(d for d in api("GET", "/devices") if d["id"] == device["id"])  # noqa: E731
    events = lambda kind="": api("GET", f"{path}/events?page_size=100" + (f"&type={kind}" if kind else ""))["items"]  # noqa: E731
    set_ = lambda **values: [node.type(f"input {k} {v}") for k, v in values.items()]  # noqa: E731

    connect(node, UID, device["mqtt"]["password"])
    check("node comes online", until(lambda: live()["online"], 60), "")
    if not results[-1]:
        raise SystemExit("\n".join(line for _, line in node.log[-60:]))
    check("configuration is applied", until(lambda: live()["state"].get("config_version") == live()["config_version"], 20), f"version {live()['state'].get('config_version')}")
    check("clock is set from the time server", clock_is_set(node))  # before that it ignores commands
    check("heartbeat with version and reason", until(lambda: live()["heartbeat"].get("restart_reason") == "restart", 40), live()["heartbeat"])

    check("probe without calibration has no value", until(lambda: live()["readings"].get("ph", {}).get("quality") == "fault", 40), "")
    steps = [("ph", "ph4", {"ph_mv": 2010}, "calibration_order"), ("ph", "ph7", {"ph_mv": 1510}, None), ("ph", "ph4", {"ph_mv": 1540}, "calibration_points_too_close"),
             ("ph", "ph4", {"ph_mv": 2010}, None), ("ec", "dry", {"ec_mv": 5}, None), ("ec", "standard", {"ec_mv": 815}, None)]
    for probe, point, inputs, reason in steps:
        set_(**inputs)
        time.sleep(2)
        answer = api("POST", f"{path}/calibrate", {"probe": probe, "point": point})
        check(f"calibrate {point} gives {reason or 'ok'}", answer.get("error") == reason, answer.get("data", ""))
    set_(ph_mv=1676.7)
    good = lambda: live()["readings"].get("ph", {}).get("value") == 6.0 and live()["readings"].get("ec", {}).get("value") == 1.41  # noqa: E731
    check("readings match the calibration", until(good, 70), {k: v["value"] for k, v in live()["readings"].items()})

    times = []
    for action, body in (("pause", {"duration_sec": 60}), ("resume", {})) * 10:
        begin = time.monotonic()
        answer = api("POST", f"{path}/circulation/{action}", body)
        times.append((time.monotonic() - begin) * 1000)
        assert answer.get("result") == "ok", answer
    check("pause and resume 10 times", True, f"slowest command and answer {max(times):.0f} ms")
    check("dose is refused during the boot wait", api("POST", f"{path}/dose", {"channel": "ph_up", "duration_sec": 1, "confirmed": True}).get("error") == "dosing_lockout",
          api("POST", f"{path}/dose", {"channel": "ph_up", "duration_sec": 1, "confirmed": True}))
    set_(water=0)
    check("low water stops the pump", until(lambda: live()["state"]["circulation"]["state"] == "tank_low", 5, 0.1))
    check("run is refused without water", api("POST", f"{path}/circulation/run", {"duration_sec": 60}).get("error") == "tank_low")
    set_(water=1)
    begin = time.monotonic()
    until(lambda: node.state()["circulation"]["on"], 70, 0.3)
    check("pump waits for 60 s of water", 58 <= time.monotonic() - begin <= 65, f"{time.monotonic() - begin:.1f} s")

    api("PATCH", f"{path}/settings", {"lockout_min": 5, "daily_limit_sec": 12})
    check("new settings are applied", until(lambda: live()["state"]["config_version"] == live()["config_version"], 10), live()["config_version"])
    node.power_off()
    node.power_on()
    node.wait("connected to the broker", 70)
    check("settings and calibration survive a power cut", until(good, 70) and live()["state"]["config_version"] == live()["config_version"])
    clock_is_set(node)
    until(lambda: node.state()["dosing"]["lockout_sec"] == 0, 310, 2)
    check("dose of 2 s", api("POST", f"{path}/dose", {"channel": "ph_up", "duration_sec": 2, "confirmed": True}).get("result") == "ok")
    dose = until(lambda: events("dose"), 10)
    check("dose record", dose and dose[0]["details"]["duration_ms"] == 2000 and dose[0]["details"]["result"] == "done", dose and dose[0]["details"])
    until(lambda: node.state()["dosing"]["lockout_sec"] == 0, 310, 2)
    api("POST", f"{path}/dose", {"channel": "ph_up", "duration_sec": 8, "confirmed": True})
    time.sleep(2)
    node.power_off()
    node.power_on()
    node.wait("connected to the broker", 70)
    clock_is_set(node)
    state = node.state()["dosing"]
    check("power cut during a dose: output OFF, whole dose counted", state["active"] is None and state["used_ms"]["ph_up"] == 10000, state["used_ms"])

    print("waiting without a network")
    before = len(events())
    line.cut = True
    try:
        set_(mains=0, flow=0)
        time.sleep(35)
        set_(water=0)
        time.sleep(3)
        offline_until = time.time()
        check("the node works on without a network", node.state()["circulation"]["state"] == "tank_low")
        set_(water=1, flow=1, mains=1)
        until(lambda: not live()["online"], 90)
        check("the server sees the node offline", not live()["online"])
    finally:
        line.repair()
    check("node returns by itself", until(lambda: live()["online"], 125), "")
    time.sleep(5)
    late = events()[: len(events()) - before]
    old = [e for e in late if datetime.fromisoformat(e["ts"].replace("Z", "+00:00")).timestamp() <= offline_until]
    check("records made offline arrive once with their own time", {"fault", "circulation"} <= {e["type"] for e in old} and len({e["id"] for e in late}) == len(late), [(e["ts"], e["type"], e["result"]) for e in old])

    seconds = stall(node)
    check("a stopped control loop restarts the chip", seconds <= 10, f"{seconds:.1f} s")
    check("the reason reaches the server", until(lambda: live()["heartbeat"].get("restart_reason") == "watchdog", 100))

    part = next(p for p in next(d for d in api("GET", "/admin/devices")["items"] if d["id"] == device["id"])["children"] if p["type"] == "ph_up")
    since = len(node.log)
    api("PATCH", f"/admin/devices/{device['id']}", {"parts": [{"id": part["id"], "channel": "gpio21"}]})
    node.wait("channels changed", 10, since)
    check("a moved output is applied after a restart", until(lambda: live()["state"]["config_version"] == live()["config_version"] and live()["online"], 100))
    check("no message was refused by the server", not api("GET", "/admin/devices").get("rejected_messages"), api("GET", "/admin/devices").get("rejected_messages"))
    finish(node)


main()
