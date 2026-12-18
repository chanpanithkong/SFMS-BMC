"""Load test for NFR-PERF-01 to NFR-PERF-04, with simulated nodes. Use a test installation: it switches lamps and stores readings named load_test.

  docker compose --profile simulator run --rm -e SHF_ADMIN_USERNAME -e SHF_ADMIN_PASSWORD simulator python -u -m simulator.load --minutes 10

Register 30 nodes with `python -m simulator setup` and start the simulator first.
"""
import argparse
import asyncio
import json
import os
import random
import ssl
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import aiomqtt
import httpx
import websockets

BROWSERS = SENDERS = 10
LIMITS = {"sensor message to dashboard": 1000, "current state": 200, "30-day chart": 1000, "switch confirmed": 500}  # ms, p95


def stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def report(name: str, seconds: List[float]) -> bool:
    ms = sorted(s * 1000 for s in seconds)
    p95 = ms[int(len(ms) * 0.95)]
    good = p95 <= LIMITS[name]
    print(f"{'PASS' if good else 'FAIL'}  {name}: p95 {p95:.0f} ms, limit {LIMITS[name]} ms, longest {ms[-1]:.0f} ms, {len(ms)} measured")
    return good


async def test(args: argparse.Namespace) -> bool:
    logins = json.loads((Path(__file__).parent / "nodes.json").read_text(encoding="utf-8"))
    tls = ssl.create_default_context()
    tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE  # the local certificate of a test installation
    sent: Dict[int, float] = {}
    seen: List[Dict[int, float]] = [{} for _ in range(BROWSERS)]
    reads: List[float] = []
    charts: List[float] = []
    switches: List[float] = []
    failed: List[str] = []

    async with httpx.AsyncClient(verify=False, timeout=30, base_url=f"https://{args.server}/api", limits=httpx.Limits(max_connections=60)) as client:
        async def login() -> None:
            answer = await client.post("/auth/login", json={"username": os.environ["SHF_ADMIN_USERNAME"], "password": os.environ["SHF_ADMIN_PASSWORD"]})
            answer.raise_for_status()
            client.headers["Authorization"] = f"Bearer {answer.json()['access_token']}"

        async def stay_signed_in() -> None:
            while True:
                await asyncio.sleep(480)
                await login()

        async def timed(times: List[float], method: str, path: str, **options: Any) -> None:
            start = time.perf_counter()
            answer = await client.request(method, path, **options)
            times.append(time.perf_counter() - start)
            if answer.status_code != 200 or (method == "POST" and answer.json().get("result") != "ok"):
                failed.append(f"{path}: {answer.text[:150]}")

        await login()
        devices = (await client.get("/devices")).json()
        nodes = [d for d in devices if not d["parent_id"]]
        print(f"{sum(d['online'] for d in nodes)} of {len(nodes)} nodes online")
        charted = [d["id"] for d in nodes if d["type"] == "hydroponic_node"]
        lamps = [d["id"] for d in devices if d["type"] in ("lamp", "fan")]
        ready = asyncio.Barrier(BROWSERS + 1)

        async def browser(number: int) -> None:
            ticket = (await client.post("/auth/ws-ticket")).json()["ticket"]
            async with websockets.connect(f"wss://{args.server}/ws?ticket={ticket}", ssl=tls, origin=args.origin, max_size=None) as socket:
                await ready.wait()
                async for raw in socket:
                    message = json.loads(raw)
                    if message["event"] == "sensor.reading" and message["data"]["metric"] == "load_test":
                        seen[number][int(message["data"]["value"])] = time.perf_counter()

        async def reader() -> None:
            while True:
                await timed(reads, "GET", "/zones")
                await timed(reads, "GET", "/devices")
                if charted:
                    start = stamp(datetime.now(timezone.utc) - timedelta(days=30))
                    await timed(charts, "GET", f"/devices/{random.choice(charted)}/readings", params={"interval": "1h", "from": start})
                await asyncio.sleep(random.uniform(1, 3))

        async def switcher() -> None:
            for number in range(200 if lamps else 0):
                action = "off" if number // len(lamps) % 2 else "on"
                await timed(switches, "POST", f"/devices/{lamps[number % len(lamps)]}/commands", json={"action": action})
                await asyncio.sleep(1)

        async def sender(number: int, start: float) -> None:
            uid = list(logins)[number % len(logins)]
            async with aiomqtt.Client(args.broker, 1883, username=uid, password=logins[uid], identifier=f"load-{number}") as mqtt:
                for turn in range(int(args.minutes * 60 * args.rate / SENDERS)):
                    await asyncio.sleep(max(0.0, start + (turn * SENDERS + number) / args.rate - time.perf_counter()))
                    value = turn * SENDERS + number
                    sent[value] = time.perf_counter()
                    reading = {"metric": "load_test", "value": value, "quality": "good"}
                    await mqtt.publish(f"shf/v1/{uid}/telemetry", json.dumps({"v": 1, "ts": stamp(datetime.now(timezone.utc)), "readings": [reading]}))
                await asyncio.sleep(1)

        browsers = [asyncio.create_task(browser(n)) for n in range(BROWSERS)]
        await asyncio.wait_for(ready.wait(), 30)
        others = [asyncio.create_task(stay_signed_in()), asyncio.create_task(switcher()), *(asyncio.create_task(reader()) for _ in range(BROWSERS))]
        await asyncio.gather(*(sender(n, time.perf_counter()) for n in range(SENDERS)))
        await asyncio.sleep(3)
        for task in [*others, *browsers]:
            task.cancel()

    lost = [len(sent) - len(s) for s in seen]
    print(f"{'PASS' if not any(lost) else 'FAIL'}  {len(sent)} messages sent, lost for each browser: {lost}")
    print(f"{'PASS' if not failed else 'FAIL'}  {len(failed)} failed requests {failed[:3]}")
    good = [not any(lost), not failed, report("sensor message to dashboard", [s[v] - sent[v] for s in seen for v in s]), report("current state", reads)]
    good += [report(name, times) for name, times in (("30-day chart", charts), ("switch confirmed", switches)) if times]
    return all(good)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--rate", type=float, default=50, help="messages per second, besides those of the simulated nodes")
    parser.add_argument("--server", default="nginx")
    parser.add_argument("--broker", default="mosquitto")
    parser.add_argument("--origin", default="https://localhost", help="one of ALLOWED_ORIGINS")
    raise SystemExit(0 if asyncio.run(test(parser.parse_args())) else 1)
