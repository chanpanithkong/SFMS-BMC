"""FR-AUTH-10: two-factor sign-in for admins."""
import time

from app.core import totp
from tests.conftest import PASSWORD, login


def test_codes_match_rfc_6238():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # "12345678901234567890", RFC 6238 appendix B
    assert totp.code_at(secret, 59 // 30) == "287082"
    assert totp.code_at(secret, 1111111109 // 30) == "081804"
    assert totp.matching_step(secret, "287082", now=59) == 1
    assert totp.matching_step(secret, "287082", now=59 + 90) is None
    assert totp.matching_step(secret, "28708", now=59) is None
    assert totp.uri(secret, "a b").startswith("otpauth://totp/SHF:a%20b?secret=")


def now_code(secret, ahead=0):
    return totp.code_at(secret, int(time.time() // 30) + ahead)


async def test_admin_turns_it_on_and_sign_in_needs_the_code(client, admin, user):
    assert (await client.post("/api/me/totp/setup", headers=user)).status_code == 403
    secret = (await client.post("/api/me/totp/setup", headers=admin)).json()["secret"]
    assert (await client.post("/api/me/totp/enable", headers=admin, json={"code": "000000" if now_code(secret) != "000000" else "111111"})).json()["code"] == "invalid_otp"
    on = await client.post("/api/me/totp/enable", headers=admin, json={"code": now_code(secret)})
    assert on.json()["totp_enabled"] is True

    body = {"username": "admin1", "password": PASSWORD}
    answer = await client.post("/api/auth/login", json=body)
    assert (answer.status_code, answer.json()["code"]) == (401, "otp_required")
    answer = await client.post("/api/auth/login", json={**body, "otp": "12345"})
    assert (answer.status_code, answer.json()["code"]) == (401, "invalid_otp")
    wrong = await client.post("/api/auth/login", json={**body, "password": "wrong-password-1", "otp": now_code(secret, 1)})
    assert wrong.json()["code"] == "invalid_credentials"  # the code is not checked before the password
    code = now_code(secret, 1)
    assert (await client.post("/api/auth/login", json={**body, "otp": code})).status_code == 200
    again = await client.post("/api/auth/login", json={**body, "otp": code})
    assert again.json()["code"] == "invalid_otp"  # a code counts once
    assert {u["username"]: u["totp_enabled"] for u in (await client.get("/api/admin/users", headers=admin)).json()}["admin1"] is True

    off = {"password": PASSWORD, "code": now_code(secret, -1)}
    assert (await client.post("/api/me/totp/disable", headers=admin, json={**off, "password": "wrong-password-1"})).json()["code"] == "invalid_credentials"
    assert (await client.post("/api/me/totp/disable", headers=admin, json=off)).json()["totp_enabled"] is False
    assert (await client.post("/api/me/totp/disable", headers=admin, json=off)).json()["totp_enabled"] is False
    await login(client, "admin1")


async def test_password_reset_removes_it_after_a_lost_phone(client, admin):
    second = (await client.post("/api/admin/users", headers=admin, json={"username": "admin2", "role": "admin", "password": "Second-admin-pass-9"})).json()
    other = await client.post("/api/auth/login", json={"username": "admin2", "password": "Second-admin-pass-9"})
    headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    await client.post("/api/auth/change-password", headers=headers, json={"current_password": "Second-admin-pass-9", "new_password": "Changed-admin-pass-9"})
    headers = await login(client, "admin2", "Changed-admin-pass-9")
    secret = (await client.post("/api/me/totp/setup", headers=headers)).json()["secret"]
    await client.post("/api/me/totp/enable", headers=headers, json={"code": now_code(secret)})
    users = {u["username"]: u for u in (await client.get("/api/admin/users", headers=admin)).json()}
    assert users["admin2"]["totp_enabled"] is True
    reset = await client.post(f"/api/admin/users/{second['id']}/reset-password", headers=admin, json={"password": "Reset-admin-pass-9"})
    assert reset.json()["totp_enabled"] is False
    await login(client, "admin2", "Reset-admin-pass-9")
