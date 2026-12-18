"""Run simulated nodes against a real broker (NFR-OPS-12).

  python -m simulator setup --url https://localhost --zones 4 --houses 1 --coops 1 --gardens 1    create demo zones and nodes, save their logins
  python -m simulator run                                                             connect all saved nodes
  python -m simulator fault hydro-1 tank_low                                          start a fault (repeat with --clear to end it)

`setup` reads SHF_ADMIN_USERNAME and SHF_ADMIN_PASSWORD from the environment.
Logins are stored in simulator/nodes.json and running faults in simulator/faults.json (both ignored by Git).
"""
import argparse
import asyncio
import json
import os
import random
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict

from simulator.farm import HouseNode, PoultryNode
from simulator.irrigation import IrrigationNode
from simulator.node import FAULTS, HydroNode

HERE = Path(__file__).parent
NODES, FAULT_FILE = HERE / "nodes.json", HERE / "faults.json"
CLASSES = {"hydro": HydroNode, "house": HouseNode, "coop": PoultryNode, "garden": IrrigationNode}  # by the first part of the device ID
KINDS = {  # device ID prefix -> zone type, zone names, node names
    "hydro": ("hydroponic", "Lettuce tank", "ធុងសាឡាត់", "Tank controller", "ឧបករណ៍បញ្ជាធុង"),
    "house": ("house", "House", "ផ្ទះ", "House controller", "ឧបករណ៍បញ្ជាផ្ទះ"),
    "coop": ("poultry", "Chicken coop", "ទ្រុងមាន់", "Coop controller", "ឧបករណ៍បញ្ជាទ្រុង"),
    "garden": ("irrigation", "Vegetable garden", "សួនបន្លែ", "Garden controller", "ឧបករណ៍បញ្ជាសួន"),
}
GARDEN_PARTS = (
    {"type": "pump", "name_en": "Well pump", "name_km": "ម៉ូទ័របូមទឹកអណ្តូង", "channel": "gpio23"},
    {"type": "main_valve", "name_en": "Main valve", "name_km": "វ៉ាល់មេ", "channel": "gpio22"},
    {"type": "float", "name_en": "Tank float switch", "name_km": "កុងតាក់បណ្តែតធុងទឹក", "channel": "gpio33"},
    {"type": "flow", "name_en": "Flow sensor", "name_km": "ឧបករណ៍វាស់លំហូរ", "channel": "gpio26"},
    {"type": "rain", "name_en": "Rain sensor", "name_km": "ឧបករណ៍វាស់ភ្លៀង", "channel": "gpio27"},
    {"type": "moisture", "name_en": "Tomato probe", "name_km": "ឧបករណ៍វាស់រងប៉េងប៉ោះ", "channel": "gpio34"},
    {"type": "moisture", "name_en": "Morning glory probe", "name_km": "ឧបករណ៍វាស់រងត្រកួន", "channel": "gpio35"},
    {"type": "bed", "name_en": "Tomatoes", "name_km": "ប៉េងប៉ោះ", "channel": "gpio16"},
    {"type": "bed", "name_en": "Morning glory", "name_km": "ត្រកួន", "channel": "gpio17"},
    {"type": "bed", "name_en": "Herbs", "name_km": "ជីរ", "channel": "gpio18"},
)
HOUSE_PARTS = (
    {"type": "lamp", "name_en": "Living room lamp", "name_km": "អំពូលបន្ទប់ទទួលភ្ញៀវ", "channel": "gpio23", "button": "gpio32"},
    {"type": "lamp", "name_en": "Porch lamp", "name_km": "អំពូលមុខផ្ទះ", "channel": "gpio25", "restore_last": True},
    {"type": "fan", "name_en": "Bedroom fan", "name_km": "កង្ហារបន្ទប់គេង", "channel": "gpio26"},
    {"type": "appliance", "name_en": "Rice cooker", "name_km": "ឆ្នាំងបាយអគ្គិសនី", "channel": "gpio27", "max_runtime_sec": 3600},
)


def read(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---- setup ----
def setup(url: str, counts: Dict[str, int]) -> None:
    context = ssl.create_default_context()
    if url.startswith(("https://localhost", "https://127.0.0.1")):
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE  # local test certificate only

    def call(method: str, path: str, body: Any = None, token: str = "") -> Any:
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        request = urllib.request.Request(url.rstrip("/") + path, json.dumps(body).encode() if body is not None else None, headers, method=method)
        try:
            with urllib.request.urlopen(request, context=context) as answer:
                return json.loads(answer.read() or "null")
        except urllib.error.HTTPError as exc:
            sys.exit(f"{method} {path}: {exc.code} {exc.read().decode()}")

    login = call("POST", "/api/auth/login", {"username": os.environ["SHF_ADMIN_USERNAME"], "password": os.environ["SHF_ADMIN_PASSWORD"]})
    if login["user"]["must_change_password"]:
        sys.exit("Sign in to the web app once and change the first password, then run this again.")
    token, known = login["access_token"], read(NODES)
    for prefix, (kind, zone_en, zone_km, node_en, node_km) in KINDS.items():
        for number in range(1, counts[prefix] + 1):
            uid = f"{prefix}-{number}"
            if uid in known:
                continue
            zone = call("POST", "/api/admin/zones", {"name_en": f"{zone_en} {number}", "name_km": f"{zone_km} {number}", "type": kind}, token)
            node = call("POST", "/api/admin/devices", {"device_uid": uid, "type": f"{kind}_node", "zone_id": zone["id"],
                                                       "name_en": f"{node_en} {number}", "name_km": f"{node_km} {number}"}, token)
            known[uid] = node["mqtt"]["password"]
            NODES.write_text(json.dumps(known, indent=2), encoding="utf-8")
            for part in HOUSE_PARTS if prefix == "house" else GARDEN_PARTS if prefix == "garden" else ():
                node = call("POST", f"/api/admin/devices/{node['id']}/parts", part, token) | {"id": node["id"]}
            if prefix == "garden":
                beds = {b["name_en"]: b["id"] for b in node["children"] if b["type"] == "bed"}
                call("PATCH", f"/api/irrigation/zones/{zone['id']}/settings", {"source": "pump", "beds": {
                    beds["Tomatoes"]: {"mode": "moisture_timer", "probe": "moisture_1", "times": [{"at": "06:00", "days": [1, 2, 3, 4, 5, 6, 7], "minutes": 15}]},
                    beds["Morning glory"]: {"mode": "moisture", "probe": "moisture_2", "start_pct": 40, "stop_pct": 60},
                    beds["Herbs"]: {"times": [{"at": "06:30", "days": [1, 3, 5], "minutes": 10}, {"at": "17:00", "days": [1, 3, 5], "minutes": 5}]},
                }}, token)
            print(f"registered {uid}")


# ---- run ----
async def run_node(uid: str, password: str, host: str, port: int) -> None:
    import aiomqtt

    node, prefix = CLASSES.get(uid.split("-")[0], HydroNode)(uid), f"shf/v1/{uid}/"
    rng = random.Random(uid)
    if isinstance(node, HydroNode):
        node.water.update(ph=rng.uniform(5.7, 6.3), ec=rng.uniform(1.3, 1.7), level=rng.uniform(60, 90))
    if isinstance(node, IrrigationNode):
        node.soil = {"moisture_1": rng.uniform(40, 55), "moisture_2": rng.uniform(42, 50)}
    connected = asyncio.Event()
    client_box: Dict[str, Any] = {}

    async def control() -> None:
        last = time.monotonic()
        while True:
            await asyncio.sleep(0.25)
            now = time.monotonic()
            node.faults = set(read(FAULT_FILE).get(uid, []))
            node.tick(now - last)
            last = now
            if "offline" in node.faults and connected.is_set():
                client_box["client"]._client.socket().shutdown(socket.SHUT_RDWR)  # cut the line without a goodbye, so the broker sends the LWT
                connected.clear()

    async def connection() -> None:
        while True:
            if "offline" in node.faults:
                await asyncio.sleep(1)
                continue
            try:
                will = aiomqtt.Will(prefix + "status", json.dumps({"v": 1, "status": "offline"}), qos=1, retain=True)
                async with aiomqtt.Client(host, port, username=uid, password=password, identifier=uid, keepalive=30, will=will, clean_session=True) as client:
                    client_box["client"] = client
                    await client.publish(prefix + "status", json.dumps({"v": 1, "status": "online"}), qos=1, retain=True)
                    await client.subscribe([(prefix + "cmd", 1), (prefix + "config", 1)])
                    connected.set()
                    sender = asyncio.create_task(send(client))
                    try:
                        async for message in client.messages:
                            try:
                                body = json.loads(message.payload)
                            except ValueError:
                                continue
                            if str(message.topic).endswith("/cmd"):
                                node.on_command(body, message.retain)
                            else:
                                node.on_config(body)
                    finally:
                        sender.cancel()
            except (aiomqtt.MqttError, OSError, ValueError) as exc:
                print(f"{uid}: {exc}")
            connected.clear()
            await asyncio.sleep(random.uniform(1, 10))

    async def send(client: Any) -> None:
        while True:
            while node.nvs["events"]:
                await client.publish(prefix + "event", json.dumps(node.nvs["events"][0]), qos=1)
                node.nvs["events"].pop(0)
            while node.outbox:
                topic, body = node.outbox.popleft()
                await client.publish(prefix + topic, json.dumps(body), qos=0 if topic in ("telemetry", "heartbeat") else 1, retain=topic == "state")
            await asyncio.sleep(0.05)

    async def drop_stale() -> None:
        """While offline only event records are kept."""
        while True:
            await asyncio.sleep(1)
            if not connected.is_set():
                node.outbox.clear()
                node.last_key = None

    await asyncio.gather(control(), connection(), drop_stale())


async def run(host: str, port: int) -> None:
    nodes = read(NODES)
    if not nodes:
        sys.exit("No saved nodes. Run `python -m simulator setup` first.")
    print(f"running {', '.join(nodes)}")
    await asyncio.gather(*(run_node(uid, password, host, port) for uid, password in nodes.items()))


def main() -> None:
    parser = argparse.ArgumentParser(prog="simulator", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    one = sub.add_parser("setup")
    one.add_argument("--url", default="https://localhost")
    one.add_argument("--zones", type=int, default=4, help="hydroponic zones")
    one.add_argument("--houses", type=int, default=1)
    one.add_argument("--coops", type=int, default=1)
    one.add_argument("--gardens", type=int, default=0, help="irrigation zones")
    two = sub.add_parser("run")
    two.add_argument("--host", default=os.environ.get("MQTT_HOST", "localhost"))
    two.add_argument("--port", type=int, default=1883)
    three = sub.add_parser("fault")
    three.add_argument("uid")
    three.add_argument("name", choices=sorted({*FAULTS, *HouseNode.FAULTS, *PoultryNode.FAULTS, *IrrigationNode.FAULTS}))
    three.add_argument("--clear", action="store_true")
    args = parser.parse_args()
    if args.action == "setup":
        setup(args.url, {"hydro": args.zones, "house": args.houses, "coop": args.coops, "garden": args.gardens})
    elif args.action == "run":
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        try:
            asyncio.run(run(args.host, args.port))
        except KeyboardInterrupt:
            pass
    else:
        faults = read(FAULT_FILE)
        current = set(faults.get(args.uid, []))
        faults[args.uid] = sorted(current - {args.name} if args.clear else current | {args.name})
        FAULT_FILE.write_text(json.dumps(faults, indent=2), encoding="utf-8")
        print(args.uid, faults[args.uid] or "no faults")


main()
