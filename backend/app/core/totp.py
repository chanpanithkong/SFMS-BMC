"""Time-based one-time codes, RFC 6238 with SHA-1, 6 digits and 30 s steps (FR-AUTH-10)."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import Optional
from urllib.parse import quote

STEP, DIGITS, WINDOW = 30, 6, 1  # one step either side for phones whose clock is a little off


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, step: int) -> str:
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** DIGITS).zfill(DIGITS)


def matching_step(secret: str, code: str, now: Optional[float] = None) -> Optional[int]:
    """The time step the code belongs to, or None. The caller refuses a step that was used before."""
    if not (len(code) == DIGITS and code.isdigit()):
        return None
    current = int((time.time() if now is None else now) // STEP)
    for step in range(current - WINDOW, current + WINDOW + 1):
        if hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def uri(secret: str, username: str) -> str:
    return f"otpauth://totp/SHF:{quote(username)}?secret={secret}&issuer=SHF&digits={DIGITS}&period={STEP}"
