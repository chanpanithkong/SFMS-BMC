"""Runs the test build of the firmware in the ESP32 emulator against the running server.

It makes one test zone and node, checks them from both sides, and removes them at the end. Use it on a development
server only. Environment: SHF_ADMIN_USERNAME, SHF_ADMIN_PASSWORD, SHF_URL, MQTT_HOST, SFMS_FLASH (image of the test build).
"""
import json
import os
import re
import shutil
import socket
import ssl
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

URL, UID = os.environ.get("SHF_URL", "https://nginx"), "hydro-qemu"
FLASH, RUNNING = os.environ["SFMS_FLASH"], "/tmp/node-flash.bin"
tls = ssl.create_default_context()
tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE  # local test certificate only
token = ""


def api(method, path, body=None):
    request = urllib.request.Request(URL + "/api" + path, json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, context=tls, timeout=20) as answer:
            return json.loads(answer.read() or "null")
    except urllib.error.HTTPError as exc:
        return {"error": json.loads(exc.read() or "{}").get("code"), "status": exc.code}


def time_server():
    """The emulated node sees this computer as 10.0.2.2. On site the Pi does this."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", 123))
    while True:
        data, address = sock.recvfrom(128)
        now = time.time() + 2208988800
        stamp = struct.pack("!II", int(now), int(now % 1 * 2**32))
        sock.sendto(struct.pack("!BBbb11I", 0x24, 2, 4, -20, 0, 0, 0, *struct.unpack("!II", stamp), *struct.unpack("!II", data[40:48]), *struct.unpack("!II", stamp),
                                *struct.unpack("!II", stamp)), address)


class Line:
    """The way to the broker. The node sees this computer as 10.0.2.2, and `cut` swallows everything."""

    def __init__(self):
        self.cut, self.pairs = False, []
        self.listener = socket.create_server(("0.0.0.0", 1883))
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            inner, _ = self.listener.accept()
            outer = socket.create_connection((os.environ["MQTT_HOST"], 1883))
            self.pairs.append((inner, outer))
            for a, b in ((inner, outer), (outer, inner)):
                threading.Thread(target=self._copy, args=(a, b), daemon=True).start()

    def _copy(self, source, target):
        try:
            while data := source.recv(4096):
                if not self.cut:
                    target.sendall(data)
        except OSError:
            pass
        if not self.cut:
            for end in (source, target):
                end.close()

    def repair(self):
        self.cut = False
        for pair in self.pairs:
            for end in pair:
                end.close()
        self.pairs.clear()


class Emulator:
    """One node with its own flash file, so a kill is a real power cut."""

    def __init__(self):
        shutil.copy(FLASH, RUNNING)
        self.process = None

    def power_on(self):
        self.log, self.started = [], time.monotonic()
        self.process = subprocess.Popen(
            ["qemu-system-xtensa", "-nographic", "-machine", "esp32", "-m", "4M", "-monitor", "none", "-serial", "stdio", "-drive", f"file={RUNNING},if=mtd,format=raw",
             "-nic", "user,model=open_eth"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=0)
        threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def _read(self, process):
        for line in process.stdout:
            self.log.append((time.monotonic(), line.rstrip()))

    def power_off(self):
        self.process.kill()
        self.process.wait()

    def type(self, line):
        for char in line + "\n":
            self.process.stdin.write(char)
            time.sleep(0.005)

    def wait(self, text, seconds=60, since=0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for at, line in self.log[since:]:
                if text in line:
                    return at, line
            time.sleep(0.05)
        raise AssertionError(f"{text!r} not seen:\n" + "\n".join(line for _, line in self.log[-25:]))

    def state(self):
        for _ in range(3):
            since = len(self.log)
            self.type("show")
            try:
                return json.loads(self.wait("State: {", 5, since)[1].split("State: ", 1)[1])
            except AssertionError:
                print("      no answer on the console, trying again:", [line for _, line in self.log[since - 1:]])
        raise AssertionError("the console does not answer")


def check(name, good, detail=""):
    print(("PASS  " if good else "FAIL  ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)
    results.append(bool(good))


def until(function, seconds=60, every=0.5):
    end = time.monotonic() + seconds
    while True:
        value = function()
        if value or time.monotonic() > end:
            return value
        time.sleep(every)


def main():
    global token
    threading.Thread(target=time_server, daemon=True).start()
    line = Line()
    node = Emulator()

    node.power_on()
    node.wait("node>", 30)
    started = until(lambda: node.state()["circulation"]["on"], 30, 0.2)
    check("new node without any login starts circulation", started, f"{time.monotonic() - node.started:.1f} s after power on")

    token = api("POST", "/auth/login", {"username": os.environ["SHF_ADMIN_USERNAME"], "password": os.environ["SHF_ADMIN_PASSWORD"]})["access_token"]
    zone = api("POST", "/admin/zones", {"name_en": "Firmware test tank", "name_km": "ធុងសាកល្បង", "type": "hydroponic"})["id"]
    device = api("POST", "/admin/devices", {"device_uid": UID, "type": "hydroponic_node", "zone_id": zone, "name_en": "Firmware test", "name_km": "សាកល្បង"})
    try:
        run(node, line, zone, device)
    finally:
        node.power_off()
        print("cleanup", api("DELETE", f"/admin/devices/{device['id']}"), api("DELETE", f"/admin/zones/{zone}"))
    print(f"{sum(results)} of {len(results)} passed")
    raise SystemExit(0 if all(results) else 1)


def run(node, line, zone, device):
    path = f"/hydroponics/zones/{zone}"
    live = lambda: next(d for d in api("GET", "/devices") if d["id"] == device["id"])  # noqa: E731
    events = lambda kind="": api("GET", f"{path}/events?page_size=100" + (f"&type={kind}" if kind else ""))["items"]  # noqa: E731
    set_ = lambda **values: [node.type(f"input {k} {v}") for k, v in values.items()]  # noqa: E731

    node.type(f"server 10.0.2.2 {UID} {device['mqtt']['password']}")
    node.wait("Saved.", 10)
    for _ in range(3):  # the serial port of the emulator sometimes loses a line
        since = len(node.log)
        node.type("restart")
        if until(lambda: any("start: restart" in line for _, line in node.log[since:]), 20):
            break
    check("node comes online", until(lambda: live()["online"], 60), "")
    if not results[-1]:
        raise SystemExit("\n".join(line for _, line in node.log[-60:]))
    check("configuration is applied", until(lambda: live()["state"].get("config_version") == live()["config_version"], 20), f"version {live()['state'].get('config_version')}")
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

    since = len(node.log)
    node.type("stall")
    at = node.wait("control loop stopped", 10, since)[0]
    again = node.wait("start: watchdog", 20, since)[0]
    check("a stopped control loop restarts the chip", again - at <= 10, f"{again - at:.1f} s")
    check("the reason reaches the server", until(lambda: live()["heartbeat"].get("restart_reason") == "watchdog", 100))

    part = next(p for p in next(d for d in api("GET", "/admin/devices")["items"] if d["id"] == device["id"])["children"] if p["type"] == "ph_up")
    since = len(node.log)
    api("PATCH", f"/admin/devices/{device['id']}", {"parts": [{"id": part["id"], "channel": "gpio21"}]})
    node.wait("channels changed", 10, since)
    check("a moved output is applied after a restart", until(lambda: live()["state"]["config_version"] == live()["config_version"] and live()["online"], 100))
    check("no message was refused by the server", not api("GET", "/admin/devices").get("rejected_messages"), api("GET", "/admin/devices").get("rejected_messages"))
    crash = [line for _, line in node.log if re.search(r"Guru|abort\(\)|assert failed", line)]
    check("no crash in the log", not crash, crash[:3])


results = []
main()
