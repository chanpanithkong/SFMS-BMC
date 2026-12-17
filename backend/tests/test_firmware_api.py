"""New firmware through the API (FR-ADMIN-13). The node's own checks are in firmware/host."""
import json

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import EventLog
from app.services.clock import clock, iso
from app.services.runtime import runtime


def image(project="sfms-poultry-node", version="1.3.0", size=4096, signature=b"\0\0\0\0" + b"s" * 64):
    data = bytearray(b"\xe9" + b"x" * (size - 1))
    data[32:36] = b"\x32\x54\xcd\xab"
    data[48:80] = version.encode().ljust(32, b"\0")
    data[80:112] = project.encode().ljust(32, b"\0")
    data[-68:] = signature
    return bytes(data)


def upload(client, headers, data):
    return client.post("/api/admin/firmware", headers={**headers, "Content-Type": "application/octet-stream"}, content=data)


def receive(sim, action):
    """Let the simulated node take this one command, as the firmware does."""
    seen, normal = [], sim.on_command

    def on_command(body, retained=False):
        if body["action"] != action:
            return normal(body, retained)
        seen.append(body["params"])
        sim.outbox.append(("ack", {"v": 1, "ts": iso(clock.now()), "cmd_id": body["cmd_id"], "result": "ok", "reason": None, "data": {}}))

    sim.on_command = on_command
    return seen


async def report(number, **data):
    await runtime.handle("shf/v1/coop-1/event", json.dumps({"v": 1, "ts": iso(clock.now()), "event_id": f"b-{number}", "type": "update", "data": data}).encode())


async def test_upload_and_install(client, admin, make_coop, env):
    _, node, sim, _ = await make_coop()
    stored = await upload(client, admin, image())
    assert stored.status_code == 201 and stored.json()["node_type"] == "poultry_node" and stored.json()["version"] == "1.3.0"
    seen = receive(sim, "update")
    assert (await client.post(f"/api/admin/devices/{node}/firmware", headers=admin)).status_code == 200
    params = seen[0]
    assert params["version"] == "1.3.0" and params["size"] == 4096 and params["port"] == 80
    file = await client.get(params["path"])  # without a sign-in
    assert file.content == image() and file.headers["content-length"] == "4096"
    assert (await client.get(params["path"][:-1])).status_code == 404

    async def last():
        return (await client.get("/api/admin/devices", headers=admin)).json()["items"][0]["last_update"]

    assert await last() is None
    await report(1, result="started", version="1.3.0")
    await env.advance(5)
    await report(2, result="rolled_back", version="1.3.0", reason="no_server")
    assert {k: v for k, v in (await last()).items() if k != "ts"} == {"result": "rolled_back", "version": "1.3.0", "reason": "no_server"}
    async with SessionLocal() as db:
        kinds = [e.event_type for e in await db.scalars(select(EventLog))]
    assert "firmware.uploaded" in kinds and kinds.count("poultry.update") == 2


@pytest.mark.parametrize("data", [b"", b"x" * 5000, image(project="other"), image(version="1.3"), image(version="v1.3.0-dirty"), image(signature=b"\xff" * 68), image(size=0x1D0000 + 1)])
async def test_other_files_are_refused(client, admin, data):
    answer = await upload(client, admin, data)
    assert answer.status_code == 422 and answer.json()["code"] == "firmware_invalid"
    assert (await client.get("/api/admin/firmware", headers=admin)).json() == []


async def test_a_new_file_replaces_the_old_one(client, admin):
    for version in ("1.3.0", "1.4.0"):
        assert (await upload(client, admin, image(version=version))).status_code == 201
    assert (await upload(client, admin, image(project="sfms-house-node"))).status_code == 201
    assert [(f["node_type"], f["version"]) for f in (await client.get("/api/admin/firmware", headers=admin)).json()] == [("house_node", "1.3.0"), ("poultry_node", "1.4.0")]
    assert (await client.delete("/api/admin/firmware/house_node", headers=admin)).status_code == 204
    assert (await client.delete("/api/admin/firmware/house_node", headers=admin)).status_code == 404
    assert len((await client.get("/api/admin/firmware", headers=admin)).json()) == 1


async def test_no_older_version_no_file_and_no_connection(client, admin, make_coop):
    _, node, sim, _ = await make_coop()
    install = lambda: client.post(f"/api/admin/devices/{node}/firmware", headers=admin)  # noqa: E731
    assert (await install()).status_code == 404
    await upload(client, admin, image())
    live = next(iter(runtime.nodes.values()))
    for version in ("1.3.0", "1.10.0"):
        live.heartbeat = {"firmware": version}
        assert (await install()).json()["code"] == "older_version"
    live.heartbeat = {"firmware": "1.2.9"}
    sim.faults = {"no_ack"}
    assert (await install()).json()["code"] == "timeout"
    await runtime.handle("shf/v1/coop-1/status", json.dumps({"v": 1, "status": "offline"}).encode())
    assert (await install()).json()["code"] == "device_offline"
