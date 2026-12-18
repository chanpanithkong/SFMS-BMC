"""Tools to run the test build of a node in the ESP32 emulator against the running server.

Use them on a development server only. Environment: SHF_ADMIN_USERNAME, SHF_ADMIN_PASSWORD, SHF_URL, MQTT_HOST.
"""
import atexit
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

URL = os.environ.get("SHF_URL", "https://nginx")
FIRMWARE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tls = ssl.create_default_context()
tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE  # local test certificate only
token = ""
results = []
clock_on = threading.Event()  # cleared: the time server does not answer
clock_on.set()


def watch_standby():
    """Standby of the computer freezes the emulator, so the results of that time mean nothing."""
    while True:
        before = time.time()
        time.sleep(1)
        if time.time() - before > 8:
            print(f"!!!!  the computer stood still for {time.time() - before:.0f} s: run this test again", flush=True)


threading.Thread(target=watch_standby, daemon=True).start()


def api(method, path, body=None):
    request = urllib.request.Request(URL + "/api" + path, json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, context=tls, timeout=20) as answer:
            return json.loads(answer.read() or "null")
    except urllib.error.HTTPError as exc:
        return {"error": json.loads(exc.read() or "{}").get("code"), "status": exc.code}


def login():
    global token
    token = api("POST", "/auth/login", {"username": os.environ["SHF_ADMIN_USERNAME"], "password": os.environ["SHF_ADMIN_PASSWORD"]})["access_token"]


def time_server():
    """The emulated node sees this computer as 10.0.2.2. On site the Pi does this."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", 123))
    while True:
        data, address = sock.recvfrom(128)
        if not clock_on.is_set():
            continue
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

    def __init__(self, kind):
        self.flash = f"/tmp/{kind}-flash.bin"
        shutil.copy(f"{FIRMWARE}/{kind}-node/build-bench/flash.bin", self.flash)
        self.process = None
        self.history = []  # the console of every start, for the report of a failure
        atexit.register(self.power_off)

    def power_on(self):
        self.log, self.started = [], time.monotonic()
        self.history.append((self.started, "======== power on ========"))
        self.process = subprocess.Popen(
            ["qemu-system-xtensa", "-nographic", "-machine", "esp32", "-m", "4M", "-monitor", "none", "-serial", "stdio", "-drive", f"file={self.flash},if=mtd,format=raw",
             "-nic", "user,model=open_eth"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=0)
        threading.Thread(target=self._read, args=(self.process,), daemon=True).start()

    def _read(self, process):
        line = ""
        while char := process.stdout.read(1):
            line += char
            if char == "\n" or line.endswith("node>"):  # the prompt has no line end
                self.log.append((time.monotonic(), line.rstrip()))
                self.history.append(self.log[-1])
                line = ""

    def power_off(self):
        if self.process:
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


def connect(node, uid, password):
    """Give the node its login over the serial console. The emulated node sees this computer as 10.0.2.2."""
    node.type(f"server 10.0.2.2 {uid} {password}")
    node.wait("Saved.", 10)
    for _ in range(3):  # the serial port of the emulator sometimes loses a line
        since = len(node.log)
        node.type("restart")
        if until(lambda: any("start: restart" in line for _, line in node.log[since:]), 20):
            break


def clock_is_set(node):
    def asked():
        since = len(node.log)
        node.state()
        return any("Clock set: yes" in line for _, line in node.log[since:])

    return until(asked, 60, 1)


def stall(node):
    """Stop the control loop. Returns the seconds until the watchdog has restarted the chip."""
    since = len(node.log)
    node.type("stall")
    at = node.wait("control loop stopped", 10, since)[0]
    again = node.wait("start: watchdog", 20, since)[0]
    node.wait("node>", 40, next(i for i, (_, line) in enumerate(node.log) if i >= since and "start: watchdog" in line))
    return again - at


def finish(node):
    crash = [line for _, line in node.log if re.search(r"Guru|abort\(\)|assert failed", line)]
    check("no crash in the log", not crash, crash[:3])


def summary():
    print(f"{sum(results)} of {len(results)} passed")
    raise SystemExit(0 if results and all(results) else 1)
