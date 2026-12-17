"""New firmware over the network in the ESP32 emulator (FR-ADMIN-13), against the running server (development only, see emulator.py).

First build the poultry test firmware in three versions: build.sh --bench poultry, and the same with VERSION=1.0.0 and VERSION=1.9.0.
The test stands between node and server, so it can also hand out wrong files.
"""
import os
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import emulator
from emulator import FIRMWARE, Line, api, check, finish, login, results, stall, summary, time_server, until
from qemu_farm import Bench

BUILD = f"{FIRMWARE}/poultry-node/"
served = {"data": None, "loads": 0}  # data: this file instead of the one of the server


class Web(BaseHTTPRequestHandler):
    def do_GET(self):
        served["loads"] += 1
        data = served["data"]
        if data is None:
            with urllib.request.urlopen(f"http://{os.environ.get('HTTP_HOST', 'nginx')}{self.path}", timeout=20) as answer:
                data = answer.read()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass  # the node refused the file after its first part

    def log_message(self, *_):
        pass


def read(path):
    with open(path, "rb") as file:
        return file.read()


def upload(data):
    request = urllib.request.Request(f"{emulator.URL}/api/admin/firmware", data, {"Authorization": f"Bearer {emulator.token}", "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(request, context=emulator.tls, timeout=30) as answer:
        return answer.status


def other_key(image):
    if os.path.exists("/tmp/other.pem"):
        os.remove("/tmp/other.pem")
    subprocess.run(["python", "-m", "espsecure", "generate_signing_key", "--version", "1", "/tmp/other.pem"], check=True, capture_output=True)
    with open("/tmp/plain.bin", "wb") as file:
        file.write(image[:-68])
    subprocess.run(["python", "-m", "espsecure", "sign_data", "--version", "1", "--keyfile", "/tmp/other.pem", "--output", "/tmp/signed.bin", "/tmp/plain.bin"], check=True, capture_output=True)
    return read("/tmp/signed.bin")


def main():
    threading.Thread(target=time_server, daemon=True).start()
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("HTTP_PORT", "80"))), Web).serve_forever, daemon=True).start()
    login()
    new, old, house = (read(BUILD + "build-bench-1.9.0/sfms-poultry-node.bin"), read(BUILD + "build-bench-1.0.0/sfms-poultry-node.bin"), read(f"{FIRMWARE}/house-node/build-bench/sfms-house-node.bin"))
    b = Bench("poultry", Line())
    b.node.power_on()
    b.node.wait("node>", 40)
    b.register()
    try:
        b.connect()
        run(b, new, old, house)
    finally:
        b.end()
        api("DELETE", "/admin/firmware/poultry_node")
    summary()


def run(b, new, old, house):
    node = b.node
    news = lambda: next(d for d in api("GET", "/admin/devices")["items"] if d["id"] == b.id)["last_update"] or {}  # noqa: E731
    version = lambda: b.live()["heartbeat"].get("firmware")  # noqa: E731
    install = lambda: api("POST", f"/admin/devices/{b.id}/firmware")  # noqa: E731
    until(version, 40)
    first = version()
    check("server stores the signed file", upload(new) == 201)

    changed = bytearray(new)
    changed[len(new) // 2] ^= 1
    for name, data, reason in (("unsigned file", new[:-68], "download"), ("unsigned file with empty signature", new[:-68] + bytes(68), "signature"), ("one changed bit", bytes(changed), "signature"),
                               ("file signed with another key", other_key(new), "signature"), ("older signed version", old, None), ("file of the house node", house, None), ("no firmware", b"x" * len(new), "not_firmware")):
        if reason is None:  # another file size would already stop it, so make the size fit
            data, reason = data.ljust(len(new), b"\0")[:len(new)], "older_version" if data is old else "wrong_device_type"
        served["data"] = data
        before = news().get("ts")
        assert install().get("result") == "ok"
        until(lambda: news().get("ts") != before and news().get("result") == "failed", 120)
        check(f"{name}: refused", news().get("result") == "failed" and news()["reason"] == reason and b.live()["state"].get("update") is None, news().get("reason"))
    served["data"] = None
    check("the node still runs the old version without a restart", version() == first and not any("restarting" in line for _, line in node.log), first)

    b.put(air=33)
    until(lambda: b.output("fan")["on"], 10)
    begin, log = time.monotonic(), len(node.log)
    assert install().get("result") == "ok"
    check("a second install is refused", install().get("error") in ("updating", "older_version"))
    node.wait("new firmware: restarting", 200, log)
    print(f"      loaded and checked in {time.monotonic() - begin:.0f} s")
    node.wait("firmware 1.9.0, start: restart", 40, log)
    b.line.cut = True  # the new firmware finds no server
    at = time.monotonic()
    node.wait("node>", 40, next(i for i, (_, line) in enumerate(node.log) if i >= log and "firmware 1.9.0" in line))
    b.put(air=33)
    check("the fan rule works during the check", until(lambda: b.output("fan")["on"], 30, 0.3) and node.state()["update"] == "checking")
    node.wait("new firmware failed: going back", 130, log)
    node.wait(f"firmware {first}, start: restart", 30, log)
    check("without a server it returns to the old version within 2 minutes", time.monotonic() - at <= 120, f"{time.monotonic() - at:.0f} s")
    b.line.repair()
    check("the server knows why", until(lambda: news().get("result") == "rolled_back", 125) and news()["reason"] == "no_server" and version() == first, news())

    log = len(node.log)
    until(lambda: node.state()["time_valid"], 60)
    assert install().get("result") == "ok"
    node.wait("firmware 1.9.0, start: restart", 240, log)
    node.wait("node>", 40, next(i for i, (_, line) in enumerate(node.log) if i >= log and "firmware 1.9.0" in line))
    stall(node)
    node.wait(f"firmware {first}, start:", 40, log)
    check("after a crash the old version starts again", until(lambda: news().get("reason") == "start_failed", 125), news())

    log = len(node.log)
    until(lambda: node.state()["time_valid"], 60)
    assert install().get("result") == "ok"
    node.wait("new firmware accepted", 300, log)
    check("a good version is accepted and reported", until(lambda: news().get("result") == "installed" and version() == "1.9.0", 60), news())
    b.power_cut()
    check("it stays after a power cut", any("firmware 1.9.0, start" in line for _, line in node.log) and "update" not in node.state())
    check("the same version is refused", until(lambda: b.live()["online"], 60) and install().get("error") == "older_version")
    finish(node)


main()
