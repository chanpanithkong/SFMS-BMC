"""The irrigation node in the ESP32 emulator (development only, see emulator.py).

    python qemu_irrigation.py            against the running server: makes a test zone and node, checks both sides, removes them
    python qemu_irrigation.py offline    without a server: start, outputs OFF and the watchdog only

CUTS sets the number of power cuts during a run (default 5; FR-IRR-26 asks for 20).
"""
import os
import sys
import threading
import time

from emulator import Emulator, Line, api, check, clock_is_set, connect, finish, login, results, stall, summary, time_server, until

UID = "irrigation-qemu"
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "irrigation-node", "build-bench", "qemu.log")  # ignored by Git
PARTS = (
    {"type": "pump", "name_en": "Pump", "channel": "gpio23"},
    {"type": "main_valve", "name_en": "Main valve", "channel": "gpio22"},
    {"type": "float", "name_en": "Float", "channel": "gpio33"},
    {"type": "flow", "name_en": "Flow", "channel": "gpio26"},
    {"type": "rain", "name_en": "Rain", "channel": "gpio27"},
    {"type": "moisture", "name_en": "Probe", "channel": "gpio34"},
    {"type": "bed", "name_en": "Bed A", "channel": "gpio16"},
    {"type": "bed", "name_en": "Bed B", "channel": "gpio17"},
)


def offline():
    node = Emulator("irrigation")
    node.power_on()
    node.wait("node>", 40)
    state = node.state()
    check("new node has no outputs and no beds", state["outputs"] == {} and state["irrigation"]["beds"] == {}, state)
    check("without a configuration the source is mains and no tank is read", state["irrigation"]["source"] == "mains" and state["irrigation"]["tank"] is None)
    seconds = stall(node)
    check("a stopped control loop restarts the chip", seconds <= 10, f"{seconds:.1f} s")
    finish(node)
    node.power_off()


class Garden:
    def __init__(self, line):
        self.line, self.node = line, Emulator("irrigation")

    def live(self):
        return next(d for d in api("GET", "/devices") if d["id"] == self.id)

    def zone_view(self):
        return api("GET", f"/irrigation/zones/{self.zone}")

    def bed(self, name):
        return next(b for b in self.zone_view()["beds"] if b["name_en"] == name)

    def put(self, **values):
        for name, value in values.items():
            self.node.type(f"input {name} {value}")

    def on(self):
        return {k for k, o in self.node.state()["outputs"].items() if o["on"]}

    def run(self, name, seconds):
        return api("POST", f"/irrigation/zones/{self.zone}/beds/{self.bed(name)['id']}/run", {"duration_sec": seconds})

    def records(self):
        return [e["details"] for e in api("GET", f"/irrigation/zones/{self.zone}/events?type=irrigation&page_size=100")["items"]]

    def applied(self, name, seconds=20):
        check(name, until(lambda: self.live()["state"].get("config_version") == self.live()["config_version"], seconds, 0.2))

    def power_cut(self):
        self.node.power_off()
        self.node.power_on()
        self.node.wait("node>", 40)


def online(line):
    g = Garden(line)
    node = g.node
    node.power_on()
    node.wait("node>", 40)
    g.zone = api("POST", "/admin/zones", {"name_en": "Firmware test irrigation", "name_km": "សាកល្បង", "type": "irrigation"})["id"]
    device = api("POST", "/admin/devices", {"device_uid": UID, "type": "irrigation_node", "zone_id": g.zone, "name_en": "Firmware test", "name_km": "សាកល្បង"})
    g.id = device["id"]
    try:
        for part in PARTS:
            api("POST", f"/admin/devices/{g.id}/parts", {**part, "name_km": "សាកល្បង"})
        api("PATCH", f"/irrigation/zones/{g.zone}/settings", {"source": "pump", "rain_hold_h": 0})
        connect(node, UID, device["mqtt"]["password"])
        since = len(node.log)
        check("node comes online", until(lambda: g.live()["online"], 60))
        if not results[-1]:
            raise SystemExit("\n".join(line for _, line in node.log[-60:]))
        g.applied("configuration is applied")
        # the pins are fixed at the start, so the first configuration makes the node restart once
        check("node restarts for its new pins", until(lambda: any("channels changed" in line for _, line in node.log[since:]), 20, 0.2))
        moved = next(i for i, (_, line) in enumerate(node.log) if i >= since and "channels changed" in line)
        node.wait("node>", 60, moved)
        g.put(water=1, flow=1, moisture_1=2000)  # the test inputs start again after a restart
        check("and returns with its parts", until(lambda: g.live()["online"] and g.live()["heartbeat"].get("restart_reason") == "restart"
                                                  and set(g.node.state()["outputs"]) == {"pump", "main_valve", "bed_1", "bed_2"}, 120))
        check("clock is set from the time server", clock_is_set(node))
        run_checks(g, node)
    finally:
        node.power_off()
        with open(LOG, "w") as out:  # the whole console, for the failures
            out.writelines(f"{time.strftime('%H:%M:%S', time.gmtime(time.time() - time.monotonic() + at))}  {line}\n" for at, line in node.history)
        print("cleanup", api("DELETE", f"/admin/devices/{g.id}"), api("DELETE", f"/admin/zones/{g.zone}"))


PUMP, VALVES = 1 << 23, (1 << 22) | (1 << 16)  # the pins of PARTS: pump, main valve and bed A


def masks(node, since):
    """The output pins that the node reports as ON on its console, with their time."""
    return [(at, int(line.split("outputs ON:")[1], 16)) for at, line in node.log[since:] if "outputs ON:" in line]


def run_checks(g, node):
    check("everything is OFF at first", not g.on())
    check("moisture reaches the server in %", until(lambda: g.live()["readings"].get("moisture_1", {}).get("value") == 50.0, 45), g.live()["readings"])

    # order of valves and pump (FR-IRR-27)
    check("a run without a duration is refused", api("POST", f"/irrigation/zones/{g.zone}/beds/{g.bed('Bed A')['id']}/run", {}).get("status") == 422)
    begin, since = time.monotonic(), len(node.log)
    check("bed A runs for 60 s", g.run("Bed A", 60).get("result") == "ok")
    until(lambda: any(PUMP & mask for _, mask in masks(node, since)), 6, 0.1)  # read on the console: the server samples too slowly
    seen = [mask for _, mask in masks(node, since)]
    check("valves open before the pump", bool(seen) and seen[0] & VALVES == VALVES and not seen[0] & PUMP, [f"{m:010x}" for m in seen[:3]])
    until(lambda: "pump" in g.on(), 5, 0.1)
    check("pump starts about 2 s later", "pump" in g.on(), f"{time.monotonic() - begin:.1f} s")
    check("bed B waits its turn on a pump", g.run("Bed B", 60).get("result") == "ok" and g.node.state()["irrigation"]["beds"]["bed_2"]["state"] == "queued")
    api("POST", f"/irrigation/zones/{g.zone}/beds/{g.bed('Bed B')['id']}/stop")

    # the run ends by itself without the network (FR-IRR-40)
    g.line.cut = True
    try:
        until(lambda: "pump" not in g.on(), 70, 0.2)
        pump_off = time.monotonic() - begin
        valves = g.on()
        until(lambda: not g.on(), 5, 0.1)
        check("the run ends by itself without a network, pump first", 60 <= pump_off <= 66 and "bed_1" in valves and not g.on(), f"{pump_off:.1f} s, then {valves}")
    finally:
        g.line.repair()
    check("node returns by itself", until(lambda: g.live()["online"], 125))
    check("the run is recorded", until(lambda: any(r["result"] == "done" and r["channel"] == "bed_1" for r in g.records()), 30), g.records()[:3])

    # low tank and no flow (FR-IRR-29, FR-IRR-30)
    g.run("Bed A", 300)
    until(lambda: "pump" in g.on(), 5, 0.1)
    since = len(node.log)
    g.put(water=0)
    begin = time.monotonic()  # measured on the console of the node: the server adds its own delay
    until(lambda: any(not mask & PUMP for _, mask in masks(node, since)), 3, 0.05)
    stopped = next((at for at, mask in masks(node, since) if not mask & PUMP), None)
    check("low tank stops the pump within 1 s", stopped is not None and stopped - begin <= 1.0, f"{stopped - begin:.2f} s" if stopped else "not seen")
    until(lambda: not g.on(), 6, 0.2)  # the bed valve closes 2 s after the pump
    answer = g.run("Bed A", 60)
    check("a run is refused while the tank is low", answer.get("error") == "tank_low", answer)
    g.put(water=1)
    time.sleep(62)  # water must read for 60 s
    g.put(flow=0)
    g.run("Bed A", 300)
    begin = time.monotonic()
    until(lambda: not g.on(), 45, 0.5)
    check("no flow stops the run within 40 s", time.monotonic() - begin <= 40 and not g.on(), f"{time.monotonic() - begin:.1f} s")
    g.put(flow=1)
    check("tank and flow are recorded", until(lambda: {"tank_low", "no_flow"} <= {r["result"] for r in g.records()}, 30), [r["result"] for r in g.records()][:5])

    # leak: flow while every valve is closed (FR-IRR-46)
    def leaking():
        return any(a["details"].get("code") == "irrigation_leak" and a.get("zone_id") == g.zone for a in api("GET", "/alerts")["items"])
    g.put(flow=0)
    check("no leak at first", until(lambda: g.zone_view()["status"]["leak"] is False and not leaking(), 75))
    g.put(flow=1)
    begin = time.monotonic()
    check("flow with closed valves raises the leak alert within 75 s", until(lambda: g.zone_view()["status"]["leak"] is True and leaking(), 75), f"{time.monotonic() - begin:.1f} s")
    g.put(flow=0)
    begin = time.monotonic()
    check("the leak alert ends within 75 s after the flow", until(lambda: g.zone_view()["status"]["leak"] is False and not leaking(), 75), f"{time.monotonic() - begin:.1f} s")
    g.put(flow=1)

    # calibration of the probe (FR-IRR-37)
    url = f"/irrigation/zones/{g.zone}/beds/{g.bed('Bed A')['id']}/calibrate"
    api("PATCH", f"/irrigation/zones/{g.zone}/settings", {"beds": {g.bed("Bed A")["id"]: {"probe": "moisture_1"}}})
    g.applied("the probe is linked to bed A")
    for raw, point, reason in ((3000, "wet", "calibration_order"), (3000, "dry", None), (2800, "wet", "calibration_points_too_close"), (3000, "dry", None), (1000, "wet", None)):  # a refused pair starts again in air
        g.put(moisture_1=raw)
        time.sleep(3)
        answer = api("POST", url, {"point": point})
        check(f"calibrate {point} at {raw} gives {reason or 'ok'}", answer.get("error") == reason, answer)
    g.put(moisture_1=2000)
    check("reading follows the new calibration", until(lambda: g.live()["readings"]["moisture_1"]["value"] == 50.0, 45), g.live()["readings"].get("moisture_1"))
    g.put(moisture_1="none")
    check("a cut probe reads as a fault", until(lambda: g.live()["readings"]["moisture_1"]["quality"] == "fault", 45), g.live()["readings"].get("moisture_1"))
    g.put(moisture_1=2000)

    # power cuts during a run (FR-IRR-26)
    cuts, bad = int(os.environ.get("CUTS", "5")), []
    for turn in range(cuts):
        until(lambda: g.live()["online"] and node.state()["time_valid"], 90)
        g.run("Bed A", 600)
        until(lambda: "pump" in g.on(), 5, 0.1)
        g.power_cut()
        g.put(water=1, flow=1, moisture_1=2000)
        if g.on():
            bad.append((turn, g.on()))
        node.wait("connected to the broker", 70)
    check("after each power cut every output is OFF and the run does not resume", not bad, bad)
    check("the cut runs are recorded as interrupted", until(lambda: sum(r["result"] == "interrupted" for r in g.records()) >= cuts, 60), [r["result"] for r in g.records()][:cuts])

    # maintenance and the watchdog
    until(lambda: g.live()["online"] and node.state()["time_valid"], 90)
    g.run("Bed A", 300)
    until(lambda: "pump" in g.on(), 5, 0.1)
    check("maintenance stops the run and blocks new ones", api("POST", f"/admin/devices/{g.id}/maintenance", {"minutes": 5}).get("result") == "ok"
          and until(lambda: not g.on(), 3, 0.1) and g.run("Bed A", 60).get("error") == "maintenance_active")
    api("POST", f"/admin/devices/{g.id}/maintenance", {"minutes": 0})
    seconds = stall(node)
    check("a stopped control loop restarts the chip", seconds <= 10, f"{seconds:.1f} s")
    check("everything is OFF after it", not g.on())
    check("the reason reaches the server", until(lambda: g.live()["heartbeat"].get("restart_reason") == "watchdog", 100))
    finish(node)


if __name__ == "__main__":
    if sys.argv[1:] == ["offline"]:
        offline()
        summary()
    threading.Thread(target=time_server, daemon=True).start()
    login()
    before = api("GET", "/admin/devices").get("rejected_messages")
    online(Line())
    after = api("GET", "/admin/devices").get("rejected_messages")
    check("no message was refused by the server", before == after, after)
    summary()
