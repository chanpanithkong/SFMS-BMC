"""Telegram webhook mode and Facebook Messenger webhook + alert delivery."""
import hashlib
import hmac
import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from arq import Retry
from sqlalchemy import update

from app import worker
from app.api import webhooks
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.redis import get_redis
from app.models import User
from app.services import facebook
from app.services.clock import clock, iso
from app.services.telegram import LOCAL


class Jobs:
    def __init__(self):
        self.jobs = []

    async def enqueue_job(self, *args, **_kw):
        self.jobs.append(args)

    def __getattr__(self, name):
        return getattr(get_redis(), name)


def fb_sig(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


@pytest.fixture
def webhook_queue(monkeypatch):
    queued = []

    async def push(job, *args):
        queued.append((job, *args))

    monkeypatch.setattr(webhooks, "enqueue", push)
    return queued


@pytest.fixture
def fb_config(monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "FACEBOOK_PAGE_ACCESS_TOKEN", "EAAG-test-token")
    monkeypatch.setattr(cfg, "FACEBOOK_APP_SECRET", "fb-app-secret-123")
    monkeypatch.setattr(cfg, "FACEBOOK_VERIFY_TOKEN", "fb-verify-token-456")
    monkeypatch.setattr(cfg, "FACEBOOK_PAGE_ID", "shf.farm.page")
    monkeypatch.setattr(cfg, "FACEBOOK_RECIPIENT_IDS", ["psid-broadcast-1"])
    return cfg


# ---- Telegram webhook ----
async def test_telegram_webhook_secret_and_linking(client, user, webhook_queue, monkeypatch):
    cfg = get_settings()
    # Not configured -> 404
    monkeypatch.setattr(cfg, "TELEGRAM_WEBHOOK_SECRET", "")
    assert (await client.post("/api/webhooks/telegram", json={"update_id": 1})).status_code == 404

    monkeypatch.setattr(cfg, "TELEGRAM_WEBHOOK_SECRET", "tg-secret-xyz")
    assert (await client.post("/api/webhooks/telegram", json={"update_id": 1})).status_code == 403
    assert (await client.post("/api/webhooks/telegram", headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"}, json={"update_id": 1})).status_code == 403

    code = (await client.post("/api/me/telegram-link", headers=user)).json()["code"]
    headers = {"X-Telegram-Bot-Api-Secret-Token": "tg-secret-xyz"}

    # Non-code and group messages are ignored
    assert (await client.post("/api/webhooks/telegram", headers=headers, json={"update_id": 2, "message": {"text": "hi", "chat": {"id": 99, "type": "private"}}})).status_code == 200
    assert (await client.post("/api/webhooks/telegram", headers=headers, json={"update_id": 3, "message": {"text": f"/start {code}", "chat": {"id": -100, "type": "group"}}})).status_code == 200
    assert webhook_queue == []

    # Valid private code links the account and queues reply to worker
    res = await client.post("/api/webhooks/telegram", headers=headers, json={"update_id": 4, "message": {"text": f"/start {code}", "chat": {"id": 777, "type": "private"}}})
    assert res.status_code == 200 and res.json() == {"ok": True}
    assert (await client.get("/api/me", headers=user)).json()["telegram_linked"] is True
    assert len(webhook_queue) == 1
    assert webhook_queue[0][0] == "send_telegram" and webhook_queue[0][1] == "777" and "linked" in webhook_queue[0][2]

    # Reusing the same code replies invalid
    res2 = await client.post("/api/webhooks/telegram", headers=headers, json={"update_id": 5, "message": {"text": f"/start {code}", "chat": {"id": 888, "type": "private"}}})
    assert res2.status_code == 200
    assert "not valid" in webhook_queue[-1][2]


async def test_worker_registers_telegram_webhook(monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "TELEGRAM_WEBHOOK_URL", "https://shf.example/api/webhooks/telegram")
    monkeypatch.setattr(cfg, "TELEGRAM_WEBHOOK_SECRET", "tg-secret-xyz")
    calls = []

    async def fake_call(_http, method, **body):
        calls.append((method, body))
        return httpx.Response(200, json={"ok": True, "result": True})

    monkeypatch.setattr(worker, "call", fake_call)
    await worker.register_telegram_webhook({"http": None})
    assert calls == [("setWebhook", {"url": "https://shf.example/api/webhooks/telegram", "allowed_updates": ["message"], "secret_token": "tg-secret-xyz"})]


# ---- Facebook Messenger webhook ----
async def test_facebook_webhook_verification(client, fb_config, monkeypatch):
    assert (await client.get("/api/webhooks/facebook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "12345"})).status_code == 403
    assert (await client.get("/api/webhooks/facebook", params={"hub.mode": "other", "hub.verify_token": "fb-verify-token-456", "hub.challenge": "12345"})).status_code == 403
    ok = await client.get("/api/webhooks/facebook", params={"hub.mode": "subscribe", "hub.verify_token": "fb-verify-token-456", "hub.challenge": "challenge-999"})
    assert ok.status_code == 200 and ok.text == "challenge-999"

    monkeypatch.setattr(fb_config, "FACEBOOK_VERIFY_TOKEN", "")
    assert (await client.get("/api/webhooks/facebook", params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"})).status_code == 404


async def test_facebook_linking_via_message_and_referral(client, user, admin, fb_config, webhook_queue, monkeypatch):
    # Signature check
    raw = json.dumps({"object": "page", "entry": []}).encode()
    assert (await client.post("/api/webhooks/facebook", content=raw, headers={"Content-Type": "application/json"})).status_code == 403
    assert (await client.post("/api/webhooks/facebook", content=raw, headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"})).status_code == 403

    # Link user1 via direct message code
    link_res = await client.post("/api/me/facebook-link", headers=user)
    assert link_res.status_code == 200
    code = link_res.json()["code"]
    assert link_res.json()["url"] == f"https://m.me/shf.farm.page?ref={code}"
    assert 595 <= await get_redis().ttl(f"fb:link:{code}") <= 600

    # Echo message is ignored
    echo_body = json.dumps({"object": "page", "entry": [{"messaging": [{"sender": {"id": "psid-u1"}, "message": {"text": code, "is_echo": True}}]}]}).encode()
    assert (await client.post("/api/webhooks/facebook", content=echo_body, headers={"Content-Type": "application/json", "X-Hub-Signature-256": fb_sig(echo_body, fb_config.FACEBOOK_APP_SECRET)})).status_code == 200
    assert webhook_queue == []

    # Real user message links account
    msg_body = json.dumps({"object": "page", "entry": [{"messaging": [{"sender": {"id": "psid-u1"}, "message": {"text": code}}]}]}).encode()
    res = await client.post("/api/webhooks/facebook", content=msg_body, headers={"Content-Type": "application/json", "X-Hub-Signature-256": fb_sig(msg_body, fb_config.FACEBOOK_APP_SECRET)})
    assert res.status_code == 200 and res.json() == {"ok": True}
    assert (await client.get("/api/me", headers=user)).json()["facebook_linked"] is True
    assert webhook_queue[-1][0] == "send_facebook" and webhook_queue[-1][1] == "psid-u1" and "linked" in webhook_queue[-1][2]

    # Link admin1 via m.me referral
    admin_code = (await client.post("/api/me/facebook-link", headers=admin)).json()["code"]
    ref_body = json.dumps({"object": "page", "entry": [{"messaging": [{"sender": {"id": "psid-a1"}, "referral": {"ref": admin_code}}]}]}).encode()
    res2 = await client.post("/api/webhooks/facebook", content=ref_body, headers={"Content-Type": "application/json", "X-Hub-Signature-256": fb_sig(ref_body, fb_config.FACEBOOK_APP_SECRET)})
    assert res2.status_code == 200
    assert (await client.get("/api/me", headers=admin)).json()["facebook_linked"] is True

    # Unlink
    assert (await client.delete("/api/me/facebook-link", headers=user)).status_code == 204
    assert (await client.get("/api/me", headers=user)).json()["facebook_linked"] is False

    # Unconfigured returns 409
    monkeypatch.setattr(fb_config, "FACEBOOK_PAGE_ACCESS_TOKEN", "")
    assert (await client.post("/api/me/facebook-link", headers=user)).json()["code"] == "facebook_not_configured"


# ---- Facebook Messenger delivery, quiet hours, photos, retries ----
async def test_facebook_alert_delivery_and_quiet_hours(client, user, env, fb_config):
    async with SessionLocal() as db:
        await db.execute(update(User).where(User.username == "admin1").values(facebook_psid="psid-admin", preferred_lang="en"))
        await db.execute(update(User).where(User.username == "user1").values(facebook_psid="psid-user", preferred_lang="km"))
        await db.commit()

    jobs = Jobs()
    payload = {
        "kind": "alert",
        "severity": "critical",
        "ts": iso(clock.now()),
        "recipients": {"roles": ["admin", "user"], "groups": True},
        "details": {"title_en": "Water tank low", "title_km": "ទឹកក្នុងធុងជិតអស់", "names": {}},
    }
    await worker.deliver_alert({"redis": jobs}, payload)
    fb_jobs = {j[1]: j[2] for j in jobs.jobs if j[0] == "send_facebook"}
    assert "Water tank low" in fb_jobs["psid-admin"] and "<b>" not in fb_jobs["psid-admin"]
    assert "ទឹកក្នុងធុងជិតអស់" in fb_jobs["psid-user"]
    assert "Water tank low" in fb_jobs["psid-broadcast-1"] and "ទឹកក្នុងធុងជិតអស់" in fb_jobs["psid-broadcast-1"]

    # Quiet hours hold warning for user1 on Facebook and flush afterwards
    now = clock.now().astimezone(LOCAL)
    start, end = (now - timedelta(hours=1)).strftime("%H:%M"), (now + timedelta(hours=1)).strftime("%H:%M")
    assert (await client.patch("/api/me/quiet-hours", headers=user, json={"start": start, "end": end})).status_code == 200
    jobs.jobs.clear()
    warn = {"kind": "alert", "severity": "warning", "ts": iso(clock.now()), "recipients": {"roles": ["user"]},
            "details": {"title_en": "pH high", "title_km": "pH ខ្ពស់", "names": {}}}
    await worker.deliver_alert({"redis": jobs}, warn)
    assert [j for j in jobs.jobs if j[0] == "send_facebook"] == []

    clock.shift += timedelta(hours=2)
    assert await worker.flush_quiet({"redis": jobs}) == 1
    assert jobs.jobs[-1][0] == "send_facebook" and "pH ខ្ពស់" in jobs.jobs[-1][2]


async def test_facebook_send_retries_and_photo_delivery(env, fb_config, monkeypatch):
    box = SimpleNamespace(sent=[], photos=[], status=200, error=None)

    async def fake_fb(_http, body):
        if box.error:
            raise box.error
        box.sent.append(body)
        return httpx.Response(box.status, json={"message_id": "mid.1"})

    async def fake_fb_photo(_http, psid, data):
        if box.error:
            raise box.error
        box.photos.append((psid, data))
        return httpx.Response(box.status, json={"message_id": "mid.2"})

    monkeypatch.setattr(worker, "call_facebook", fake_fb)
    monkeypatch.setattr(worker, "send_facebook_photo_file", fake_fb_photo)

    ctx, now = {"http": None, "redis": get_redis(), "job_try": 1}, clock.now().timestamp()
    box.error = httpx.ConnectError("offline")
    with pytest.raises(Retry) as caught:
        await worker.send_facebook(ctx, "psid-1", "Alert!", now, "alert-1")
    assert caught.value.defer_score == 5000

    box.error, box.status = None, 200
    assert await worker.send_facebook(ctx, "psid-1", "Alert!", now, "alert-1") == "sent"
    assert await get_redis().exists("fb:done:alert-1:psid-1")

    photo_file = Path(get_settings().PHOTO_DIR) / "test-fb.jpg"
    photo_file.write_bytes(b"\xff\xd8\xfftest")
    assert await worker.send_facebook_photo(ctx, "psid-1", "test-fb.jpg", "Cam 1", now, "alert-1") == "sent"
    assert box.photos == [("psid-1", b"\xff\xd8\xfftest")]
    assert box.sent[-1]["message"]["text"] == "Cam 1"
    assert facebook.verify_signature(b"abc", fb_sig(b"abc", "sec"), "sec") is True
    assert facebook.verify_signature(b"abc", "sha256=bad", "sec") is False
