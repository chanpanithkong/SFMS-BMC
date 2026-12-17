"""Broker connection: subscriptions, publishing and live credential changes (dynamic security plugin)."""
import asyncio
import json
import logging
import secrets
import uuid
from typing import Any, Dict, List, Optional

import aiomqtt

from app.core.config import get_settings
from app.core.errors import AppError
from app.services.clock import clock, iso
from app.services.runtime import MODELS, runtime

log = logging.getLogger("shf.mqtt")
CONTROL = "$CONTROL/dynamic-security/v1"
SERVER_ROLE = "shf-server"
NODE_SENDS = ("status", "heartbeat", "telemetry", "state", "event", "ack")


class Link:
    def __init__(self) -> None:
        self.client: Optional[aiomqtt.Client] = None
        self.waiting: Dict[str, asyncio.Future] = {}
        self.on_ready = None  # async callback after each connection

    async def publish(self, topic: str, body: Dict[str, Any] | None, *, qos: int = 1, retain: bool = False) -> None:
        if self.client is None:
            raise AppError("broker_unavailable")
        payload = b"" if body is None else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        try:
            await self.client.publish(topic, payload, qos=qos, retain=retain, timeout=5)
        except aiomqtt.MqttError as exc:
            raise AppError("broker_unavailable") from exc

    async def run(self) -> None:
        cfg = get_settings()
        delay = 1
        while True:
            try:
                async with aiomqtt.Client(
                    cfg.MQTT_HOST, cfg.MQTT_PORT, username=cfg.MQTT_USERNAME, password=cfg.MQTT_PASSWORD,
                    identifier=f"shf-backend-{uuid.uuid4().hex[:8]}", keepalive=30, max_queued_incoming_messages=5000,
                ) as client:
                    self.client = client
                    await client.subscribe(CONTROL + "/response", qos=1)
                    setup = asyncio.create_task(self._setup(client))
                    try:
                        async for message in client.messages:
                            delay = 1
                            await self._receive(message)
                    finally:
                        setup.cancel()
            except aiomqtt.MqttError as exc:
                log.warning("broker connection lost: %s", exc)
            finally:
                self.client = None
                runtime.broker(False)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 10)

    async def _setup(self, client: aiomqtt.Client) -> None:
        while True:
            try:
                await self._server_role()
                for name in MODELS:
                    await client.subscribe(f"shf/v1/+/{name}", qos=1)
                runtime.broker(True)
                log.info("broker connected")
                if self.on_ready:
                    await self.on_ready()
                return
            except Exception:  # cancelled by run() when the connection itself is gone
                log.exception("broker setup failed")
                await asyncio.sleep(5)

    async def _receive(self, message: aiomqtt.Message) -> None:
        topic = str(message.topic)
        payload = message.payload if isinstance(message.payload, bytes) else b""
        try:
            if topic.startswith(CONTROL):
                for item in json.loads(payload).get("responses", []):
                    future = self.waiting.get(item.get("correlationData", ""))
                    if future and not future.done():
                        future.set_result(item)
            else:
                await runtime.handle(topic, payload, message.retain)
        except Exception:  # one bad message or a short database problem must not stop ingestion
            log.exception("message not processed", extra={"topic": topic})
            runtime.reject("error")

    # ---- credentials (FR-ADMIN-01, FR-ADMIN-02) ----
    async def control(self, command: Dict[str, Any], ignore: str = "") -> Dict[str, Any]:
        ref = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self.waiting[ref] = future
        try:
            await self.publish(CONTROL, {"commands": [{**command, "correlationData": ref}]})
            answer = await asyncio.wait_for(future, 5)
        except asyncio.TimeoutError:
            raise AppError("broker_unavailable")
        finally:
            self.waiting.pop(ref, None)
        error = answer.get("error")
        if error and not (ignore and ignore in error.lower()):
            log.error("broker refused %s: %s", command["command"], error)
            raise AppError("broker_unavailable")
        return answer.get("data") or {}

    async def _server_role(self) -> None:
        """Let the backend read and write the project topics; the plugin denies everything else.

        Mosquitto closes a client's connection when its roles change, so this is done only once.
        """
        name = get_settings().MQTT_USERNAME
        own = (await self.control({"command": "getClient", "username": name})).get("client", {})
        if any(role.get("rolename") == SERVER_ROLE for role in own.get("roles", [])):
            return
        acls = [{"acltype": t, "topic": "shf/v1/#", "priority": 0, "allow": True}
                for t in ("publishClientSend", "publishClientReceive", "subscribePattern")]
        await self.control({"command": "createRole", "rolename": SERVER_ROLE, "acls": acls}, ignore="already exists")
        await self.control({"command": "addClientRole", "username": name, "rolename": SERVER_ROLE})

    async def create_node(self, uid: str) -> str:
        """Create the client and its role. Also used to rotate: a new client closes the old session."""
        password = secrets.token_urlsafe(24)
        acls: List[Dict[str, Any]] = [
            {"acltype": "publishClientSend", "topic": f"shf/v1/{uid}/{t}", "priority": 0, "allow": True} for t in NODE_SENDS
        ]
        for topic in ("cmd", "config"):
            for kind in ("subscribeLiteral", "publishClientReceive"):
                acls.append({"acltype": kind, "topic": f"shf/v1/{uid}/{topic}", "priority": 0, "allow": True})
        await self.delete_node(uid)
        await self.control({"command": "createRole", "rolename": f"node-{uid}", "acls": acls})
        await self.control({"command": "createClient", "username": uid, "password": password, "roles": [{"rolename": f"node-{uid}"}]})
        return password

    async def enable_node(self, uid: str, enabled: bool) -> None:
        await self.control({"command": "enableClient" if enabled else "disableClient", "username": uid})

    async def delete_node(self, uid: str) -> None:
        await self.control({"command": "deleteClient", "username": uid}, ignore="not found")
        await self.control({"command": "deleteRole", "rolename": f"node-{uid}"}, ignore="not found")

    async def forget_node(self, uid: str) -> None:
        for topic in ("config", "status", "state"):
            await self.publish(f"shf/v1/{uid}/{topic}", None, retain=True)


link = Link()


def envelope(**body: Any) -> Dict[str, Any]:
    return {"v": 1, "ts": iso(clock.now()), **body}
