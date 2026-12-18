"""Health of one service for Uptime Kuma (NFR-OPS-08)."""

from app.core.redis import get_redis
from app.services.runtime import runtime

async def test_each_service_reports_up_or_down(client):
    await get_redis().set("worker:heartbeat", "1")
    for name in ("postgres", "redis", "worker", "mqtt"):
        response = await client.get(f"/api/health/{name}")
        assert (response.status_code, response.json()) == (200, {"status": "ok"})

    await get_redis().delete("worker:heartbeat")
    runtime.broker(False)
    for name in ("worker", "mqtt"):
        response = await client.get(f"/api/health/{name}")
        assert (response.status_code, response.json()) == (503, {"status": "down"})

async def test_unknown_service_is_not_found(client):
    assert (await client.get("/api/health/telegram")).status_code == 404


async def test_offsite_copy_state(client):
    import json
    from datetime import timedelta

    from app.services.clock import clock, iso
    from app.services.health import OFFSITE_STATUS, offsite

    OFFSITE_STATUS.unlink(missing_ok=True)
    assert offsite() is None and (await client.get("/api/health/offsite")).status_code == 503
    OFFSITE_STATUS.write_text(json.dumps({"finished_at": iso(clock.now()), "result": "ok"}), encoding="utf-8")
    assert (await client.get("/api/health/offsite")).status_code == 200
    clock.shift += timedelta(hours=27)
    assert offsite()["status"] == "critical"
    OFFSITE_STATUS.write_text("{", encoding="utf-8")
    assert offsite()["result"] == "unreadable"
    OFFSITE_STATUS.unlink()


async def test_outside_heartbeat_is_called_while_the_database_answers(env, monkeypatch):
    import asyncio

    import httpx
    import pytest

    from app import worker

    calls = []

    class Http:
        async def get(self, url, timeout):
            calls.append(url)
            if len(calls) == 2:
                raise httpx.ConnectError("no internet")

    async def sleep(_):
        if len(calls) >= 2:
            raise asyncio.CancelledError

    monkeypatch.setattr(worker.get_settings(), "HEARTBEAT_URL", "https://hc.test/ping/x")
    monkeypatch.setattr(worker.asyncio, "sleep", sleep)
    with pytest.raises(asyncio.CancelledError):
        await worker.outside_heartbeat({"http": Http()})
    assert calls == ["https://hc.test/ping/x"] * 2
