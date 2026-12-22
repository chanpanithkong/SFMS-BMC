"""Facebook Messenger texts (English and Khmer) and webhook helpers."""
import hashlib
import hmac
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services.telegram import ICONS, LOCAL, WORDS, _duration

CODE = re.compile(r"^(?:(?:/start|link)\s+)?([A-HJ-NP-Z2-9]{10})$")
SUMMARY = {"en": "🌙 During your quiet hours: {n} messages", "km": "🌙 ក្នុងម៉ោងស្ងាត់របស់អ្នក៖ សារ {n}"}
LIMIT = 1900  # Facebook Messenger allows 2000 characters in one text message

LINK_REPLIES = {
    "linked": "✅ Facebook Messenger is linked. You will receive alerts here.\n✅ Facebook Messenger បានភ្ជាប់។ អ្នកនឹងទទួលបានការជូនដំណឹងនៅទីនេះ។",
    "invalid": "This code is not valid or has expired.\nលេខកូដនេះមិនត្រឹមត្រូវ ឬផុតកំណត់។",
}


def render(payload: Dict[str, Any], lang: str) -> str:
    w, d, kind = WORDS[lang], payload["details"], payload["kind"]
    names = d.get("names") or {}
    local = datetime.fromisoformat(payload["ts"].replace("Z", "+00:00")).astimezone(LOCAL)
    severity = f"{ICONS[payload['severity']]} {w[payload['severity']]}"
    head = {"alert": severity, "recovery": f"✅ {w['recovery']} ({w[payload['severity']]})", "test": f"🔔 {w['test']} – {severity}"}[kind]
    devices = d.get(f"devices_{lang}")
    unit = f" {d['unit']}" if d.get("unit") else ""
    value = f"{d['value']:g}{unit}" if isinstance(d.get("value"), (int, float)) else w["none"]
    limit = f"{d.get('operator') or '≤'} {d['threshold']:g}{unit}" if isinstance(d.get("threshold"), (int, float)) else w["none"]
    lines = [
        head,
        str(d.get(f"title_{lang}") or ""),
        f"{w['zone']}: {names.get(f'zone_{lang}') or w['none']}",
        f"{w['device']}: {', '.join(devices) if devices else (names.get(f'device_{lang}') or w['server'])}",
        f"{w['value']}: {value}",
        f"{w['limit']}: {limit}",
        f"{w['time']}: {local:%d/%m/%Y %H:%M} (GMT+7)",
    ]
    if kind == "recovery":
        lines.append(f"{w['lasted']}: {_duration(payload.get('duration_sec', 0), w)}")
    elif kind == "alert" and d.get(f"hint_{lang}"):
        lines.append(str(d[f"hint_{lang}"]))
    return "\n".join(lines)[:LIMIT]


def caption(payload: Dict[str, Any], lang: str) -> str:
    """Plain-text caption sent alongside an alert photo on Messenger."""
    local = datetime.fromisoformat(payload["ts"].replace("Z", "+00:00")).astimezone(LOCAL)
    return (
        f"{ICONS[payload['severity']]} {payload['details'].get(f'title_{lang}') or ''}\n"
        f"📷 {payload['camera'][f'name_{lang}'] or ''} · {local:%d/%m/%Y %H:%M:%S}"
    )[:LIMIT]


def render_both(payload: Dict[str, Any]) -> str:
    return (render(payload, "en") + "\n\n" + render(payload, "km"))[:LIMIT]


def summaries(messages: List[str], lang: str) -> List[str]:
    """Pack held messages into as few Messenger messages as fit, count first."""
    parts, current = [], SUMMARY[lang].format(n=len(messages))
    for message in messages:
        if len(current) + len(message) + 2 > LIMIT:
            parts.append(current)
            current = ""
        current = f"{current}\n\n{message}" if current else message[:LIMIT]
    return parts + [current]


def verify_signature(body: bytes, header: Optional[str], app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 header (sha256=<hex>) in constant time."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(app_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header, expected)


def extract_code(event: Dict[str, Any]) -> Optional[str]:
    """Extract a one-time link code from a Messenger message, postback, or m.me referral."""
    message = event.get("message") or {}
    if message.get("is_echo"):
        return None
    candidates = [
        message.get("text"),
        (event.get("referral") or {}).get("ref"),
        ((event.get("postback") or {}).get("referral") or {}).get("ref"),
        (event.get("postback") or {}).get("payload"),
    ]
    for raw in candidates:
        if isinstance(raw, str):
            match = CODE.match(raw.strip())
            if match:
                return match.group(1)
    return None
