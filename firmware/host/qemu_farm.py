"""The house node and the poultry node in the ESP32 emulator against the running server (development only, see emulator.py).

    python qemu_farm.py [house] [poultry]

It makes one test zone and node of each type, checks them from both sides, and removes them at the end.
CUTS sets the number of power cuts for the house node (default 5; NFR-REL-01 asks for 20).
"""
import os
import sys
import threading
import time
from datetime import datetime, timezone

from emulator import Emulator, Line, api, check, clock_on, connect, finish, login, results, stall, summary, time_server, until


class Bench:
    """One emulated node with its zone and login on the server."""

    def __init__(self, kind, line):
        self.kind, self.line, self.uid, self.node = kind, line, f"{kind}-qemu", Emulator(kind)

    def register(self):
        self.zone = api("POST", "/admin/zones", {"name_en": f"Firmware test {self.kind}", "name_km": "សាកល្បង", "type": self.kind})["id"]
        self.device = api("POST", "/admin/devices", {"device_uid": self.uid, "type": f"{self.kind}_node", "zone_id": self.zone, "name_en": "Firmware test", "name_km": "សាកល្បង"})
        self.id = self.device["id"]

    def connect(self):
        connect(self.node, self.uid, self.device["mqtt"]["password"])
        check("node comes online", until(lambda: self.live()["online"], 60))
        if not results[-1]:
            raise SystemExit("\n".join(line for _, line in self.node.log[-60:]))
        self.applied("configuration is applied")
        check("clock is set from the time server", until(lambda: self.live()["state"].get("time_valid"), 30))

    def applied(self, name, seconds=20):
        check(name, until(lambda: self.live()["state"].get("config_version") == self.live()["config_version"], seconds, 0.2), f"version {self.live()['config_version']}")

    def live(self):
        return next(d for d in api("GET", "/devices") if d["id"] == self.id)

    def parts(self):
        return {p["name_en"]: p["id"] for p in next(d for d in api("GET", "/admin/devices")["items"] if d["id"] == self.id)["children"]}

    def send(self, part, action, **body):
        return api("POST", f"/devices/{part}/commands", {"action": action, **body})

    def put(self, **values):
        for name, value in values.items():
            self.node.type(f"input {name} {value}")

    def output(self, key):
        return self.node.state()["outputs"][key]

    def seen(self, key):
        return self.live()["state"]["outputs"][key]

    def power_cut(self):
        self.node.power_off()
        self.node.power_on()
        self.node.wait("node>", 40)

    def alerts(self):
        return [str(a["details"].get("code") or a["details"]) for a in api("GET", f"/alerts?status=all&page_size=100&zone_id={self.zone}")["items"]]

    def end(self):
        self.node.power_off()
        print("cleanup", api("DELETE", f"/admin/devices/{self.id}"), api("DELETE", f"/admin/zones/{self.zone}"))


# ---------------------------------------------------------------- house
def house(b):
    node = b.node
    node.power_on()
    node.wait("node>", 40)
    check("new node has no outputs", node.state()["outputs"] == {})
    b.register()
    try:
        house_run(b, node)
    finally:
        b.end()


def house_run(b, node):
    for body in ({"type": "lamp", "name_en": "Lamp", "channel": "gpio23", "button": "gpio34", "restore_last": True}, {"type": "fan", "name_en": "Fan", "channel": "gpio22"},
                 {"type": "appliance", "name_en": "Cooker", "channel": "gpio27", "max_runtime_sec": 60}):
        api("POST", f"/admin/devices/{b.id}/parts", {**body, "name_km": "សាកល្បង"})
    b.connect()
    part, (lamp, fan, cooker) = b.parts(), sorted(b.live()["state"]["outputs"], key=lambda k: ("lamp", "fan_", "appl").index(k[:4]))
    strong = lambda **body: b.send(part["Cooker"], "on", token=api("POST", f"/devices/{part['Cooker']}/confirm").get("token"), **body)  # noqa: E731
    check("everything is OFF at first", not any(o["on"] for o in node.state()["outputs"].values()))

    times = []
    for action in ("on", "off") * 10:
        begin = time.monotonic()
        answer = b.send(part["Lamp"], action)
        times.append((time.monotonic() - begin) * 1000)
        assert answer.get("result") == "ok" and b.output(lamp)["on"] == (action == "on"), answer
    check("lamp 20 times, state checked on the node", True, f"slowest command and answer {max(times):.0f} ms")

    for on in (True, False):
        begin = time.monotonic()
        b.put(gpio34=1)
        good = until(lambda: b.seen(lamp)["on"] is on and b.seen(lamp)["source"] == "button", 5, 0.05)
        check(f"push-button switches {'ON' if on else 'OFF'} and the server sees it", good, f"{time.monotonic() - begin:.1f} s")
        b.put(gpio34=0)
        time.sleep(0.5)

    check("strong appliance needs a confirmation", b.send(part["Cooker"], "on").get("status") == 428 and not b.output(cooker)["on"])
    check("appliance starts after it", strong().get("result") == "ok" and b.output(cooker)["on"])
    begin = time.monotonic()
    time.sleep(20)
    strong()
    check("a second ON does not extend the run", 35 <= b.output(cooker)["remaining_sec"] <= 41, b.output(cooker)["remaining_sec"])
    print("waiting without a network")
    b.line.cut = True
    try:
        until(lambda: not b.output(cooker)["on"], 60, 0.2)
        seconds = time.monotonic() - begin
        check("node stops the appliance by itself", 55 <= seconds <= 65 and b.output(cooker)["cutoff"], f"{seconds:.1f} s of 60")
        b.put(gpio34=1)
        time.sleep(0.5)
        b.put(gpio34=0)
        check("push-button works without a network", b.output(lamp)["on"])
        until(lambda: not b.live()["online"], 90)
        check("the server sees the node offline", not b.live()["online"])
    finally:
        b.line.repair()
    check("node returns by itself", until(lambda: b.live()["online"], 125))
    check("cut-off and push-button are reported", until(lambda: any("runtime_cutoff" in a for a in b.alerts()), 20) and until(lambda: b.seen(lamp)["on"], 10), b.alerts())

    cuts = int(os.environ.get("CUTS", "5"))
    print(f"{cuts} power cuts with the appliance ON")
    worst, bad = 0.0, []
    for turn in range(cuts):
        until(lambda: b.live()["online"] and node.state()["time_valid"], 90)
        b.send(part["Lamp"], "on")
        b.send(part["Fan"], "on")
        answer = strong()
        if answer.get("result") != "ok" or not b.output(cooker)["on"]:
            bad.append((turn, answer))
        b.power_cut()
        state = node.state()["outputs"]
        worst = max(worst, time.monotonic() - node.started)
        if [k for k, o in state.items() if o["on"]] != [lamp]:
            bad.append((turn, state))
        node.wait("connected to the broker", 70)
    check("after each power cut only the chosen lamp is ON", not bad, bad or f"known {worst:.1f} s after power on at the latest")

    until(lambda: b.live()["online"] and node.state()["time_valid"], 90)
    log = len(node.log)
    api("PATCH", f"/admin/devices/{b.id}", {"parts": [{"id": part["Lamp"], "channel": "gpio21"}]})
    b.applied("a moved lamp is applied without a restart")
    check("it starts OFF on its new pin", not b.output(lamp)["on"] and not any("start:" in line for _, line in node.log[log:]))
    strong()
    node.wait("outputs ON: 00", 5, log)
    check("appliance runs before the stall", b.output(cooker)["on"])
    seconds = stall(node)
    check("a stopped control loop restarts the chip", seconds <= 10, f"{seconds:.1f} s")
    check("appliance stays OFF after it", not b.output(cooker)["on"])
    until(lambda: b.live()["heartbeat"].get("restart_reason") == "watchdog" and node.state()["time_valid"], 100)
    check("the reason reaches the server", b.live()["heartbeat"].get("restart_reason") == "watchdog")
    b.send(part["Fan"], "on")
    check("maintenance switches everything OFF and blocks", api("POST", f"/admin/devices/{b.id}/maintenance", {"minutes": 5}).get("result") == "ok" and not b.output(fan)["on"]
          and b.send(part["Fan"], "on").get("error") == "maintenance_active")
    finish(node)


# ---------------------------------------------------------------- poultry
def poultry(b):
    node = b.node
    node.power_on()
    node.wait("node>", 40)
    b.put(air=33)
    check("new node without any login cools the coop", until(lambda: b.output("fan")["on"], 30, 0.2), f"{time.monotonic() - node.started:.1f} s after power on")
    check("without a clock the lights are OFF", b.output("lights") == {"on": False, "source": "no_time", "remaining_sec": None})
    b.put(air=29)
    b.register()
    try:
        poultry_run(b, node)
    finally:
        clock_on.set()
        b.end()


def poultry_run(b, node):
    path = f"/poultry/zones/{b.zone}"
    failsafes = lambda: node.state()["failsafes"]  # noqa: E731
    events = lambda: api("GET", f"{path}/events?page_size=100")["items"]  # noqa: E731
    b.connect()
    part = {o["type"]: o["id"] for o in next(d for d in api("GET", "/admin/devices")["items"] if d["id"] == b.id)["children"]}
    good = lambda: {k: v["value"] for k, v in b.live()["readings"].items()} == {"temperature": 29, "humidity": 70, "brooder_temp": 32, "water_temp": 27}  # noqa: E731
    check("four readings reach the server", until(good, 45), {k: v["value"] for k, v in b.live()["readings"].items()})

    for air, on in ((32.1, True), (30.5, True), (29.9, False)):
        b.put(air=air)
        begin = time.monotonic()
        until(lambda: b.output("fan")["on"] is on, 10, 0.1)
        seconds = time.monotonic() - begin
        time.sleep(3)
        check(f"fan {'ON' if on else 'OFF'} at {air} °C", b.output("fan")["on"] is on, f"{seconds:.1f} s")
    b.put(air=33)
    until(lambda: b.output("fan")["on"], 10)
    check("fan OFF is refused while hot", b.send(part["fan"], "off", duration_sec=600).get("error") == "failsafe_active")
    check("heat lamp ON is refused while hot", b.send(part["heat_lamp"], "on", duration_sec=600).get("error") == "failsafe_active")
    b.put(air=29, brooder=30)
    check("heat lamp warms a cold brooder", until(lambda: b.output("heat_lamp")["on"], 10, 0.2))
    for value, name in (("none", "brooder_probe"), (85, "brooder_probe"), (38.1, "brooder_hot")):
        b.put(brooder=value)
        check(f"brooder probe {value}: heat lamp OFF", until(lambda: not b.output("heat_lamp")["on"] and name in failsafes(), 10, 0.2), failsafes())
        b.put(brooder=30)
        until(lambda: b.output("heat_lamp")["on"], 10, 0.2)
    b.put(air="none")
    begin = time.monotonic()
    until(lambda: b.output("fan")["on"], 80, 0.3)
    seconds = time.monotonic() - begin
    check("lost air sensor: fan ON, lamp and lights go on", seconds <= 70 and b.output("heat_lamp")["on"] and failsafes() == ["air_sensor"], f"{seconds:.1f} s")
    check("fail-safe records and alerts", until(lambda: {"brooder_probe", "brooder_hot", "air_sensor", "fan_hot"} <= {(e.get("details") or {}).get("channel") for e in events()}, 20), b.alerts())
    b.put(air=29, brooder=32)

    planned = b.output("lights")["on"]
    check("override of one minute", b.send(part["lights"], "off" if planned else "on", duration_sec=60).get("result") == "ok" and b.output("lights")["on"] is not planned)
    begin = time.monotonic()
    b.line.cut = True
    try:
        until(lambda: b.output("lights")["on"] is planned, 70, 0.2)
        seconds = time.monotonic() - begin
        check("it ends by itself without a network", 55 <= seconds <= 65, f"{seconds:.1f} s")
    finally:
        b.line.repair()
    check("node returns by itself", until(lambda: b.live()["online"], 125))

    answer = api("PATCH", f"{path}/settings", {"fan_on": 29, "fan_off": 28, "lamp_setpoint": 30})
    b.applied("new limits are applied", 10)
    b.line.cut = True
    clock_on.clear()
    b.power_cut()
    b.put(air=29.5)
    cooled = until(lambda: b.output("fan")["on"], 30, 0.2)
    check("after a power cut without server and clock the new limit cools the coop", cooled and node.state()["setpoint"] == 30, f"{time.monotonic() - node.started:.1f} s, {answer.get('error', '')}")
    check("lights wait for the clock", b.output("lights")["source"] == "no_time")
    clock_on.set()
    check("lights follow the programme when the clock returns", until(lambda: node.state()["time_valid"] and b.output("lights")["source"] == "auto" and b.output("lights")["on"] is planned, 120, 1))
    b.line.repair()
    check("node is online again", until(lambda: b.live()["online"], 125))

    today = datetime.fromtimestamp(time.time() + 7 * 3600, timezone.utc).date().isoformat()
    api("PATCH", f"{path}/settings", {"brooding_enabled": True, "brooding_start": today, "brooding_steps": [{"day": 1, "setpoint": 34}, {"day": 8, "setpoint": 31}]})
    b.applied("brooding programme is applied")
    check("setpoint follows it", until(lambda: node.state()["setpoint"] == 34 and b.live()["state"]["setpoint"] == 34, 10))
    check("maintenance keeps the fan rule", api("POST", f"/admin/devices/{b.id}/maintenance", {"minutes": 5}).get("result") == "ok" and b.output("fan")["on"]
          and b.send(part["lights"], "on", duration_sec=60).get("error") == "maintenance_active")

    log = len(node.log)
    api("PATCH", f"/admin/devices/{b.id}", {"parts": [{"id": part["lights"], "channel": "gpio27"}]})
    node.wait("channels changed", 10, log)
    check("a moved output is applied after a restart", until(lambda: b.live()["state"]["config_version"] == b.live()["config_version"] and b.live()["heartbeat"].get("restart_reason") == "restart", 120))
    b.put(air=33)
    until(lambda: b.output("fan")["on"], 20)
    seconds = stall(node)
    check("a stopped control loop restarts the chip", seconds <= 10, f"{seconds:.1f} s")
    b.put(air=33)
    check("the fan returns", until(lambda: b.output("fan")["on"], 30, 0.2), f"{time.monotonic() - node.started:.1f} s")
    check("the reason reaches the server", until(lambda: b.live()["heartbeat"].get("restart_reason") == "watchdog", 100))
    finish(node)


if __name__ == "__main__":
    threading.Thread(target=time_server, daemon=True).start()
    login()
    line = Line()
    before = api("GET", "/admin/devices").get("rejected_messages")
    for name in sys.argv[1:] or ("house", "poultry"):
        print(f"---- {name}")
        {"house": house, "poultry": poultry}[name](Bench(name, line))
    after = api("GET", "/admin/devices").get("rejected_messages")
    check("no message was refused by the server", before == after, after)
    summary()
