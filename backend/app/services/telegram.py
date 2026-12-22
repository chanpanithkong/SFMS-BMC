"""Telegram texts in English and Khmer (FR-ALERT-07, FR-ALERT-08)."""
import html
from datetime import datetime
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("Asia/Phnom_Penh")
ICONS = {"info": "ℹ️", "warning": "⚠️", "critical": "🚨"}
WORDS = {
    "en": {"info": "INFO", "warning": "WARNING", "critical": "CRITICAL", "recovery": "RECOVERED", "test": "TEST MESSAGE", "zone": "Zone", "device": "Device",
           "value": "Value", "limit": "Limit", "time": "Time", "lasted": "Lasted", "server": "Server", "none": "none", "min": "min", "sec": "s", "h": "h"},
    "km": {"info": "ព័ត៌មាន", "warning": "ព្រមាន", "critical": "ធ្ងន់ធ្ងរ", "recovery": "ធម្មតាវិញ", "test": "សារសាកល្បង", "zone": "តំបន់", "device": "ឧបករណ៍",
           "value": "តម្លៃ", "limit": "ដែនកំណត់", "time": "ម៉ោង", "lasted": "រយៈពេល", "server": "ម៉ាស៊ីនបម្រើ", "none": "គ្មាន", "min": "នាទី", "sec": "វិនាទី",
           "h": "ម៉ោង"},
}


def _duration(seconds: int, words: Dict[str, str]) -> str:
    hours, minutes = seconds // 3600, seconds % 3600 // 60
    if hours:
        return f"{hours} {words['h']} {minutes} {words['min']}"
    return f"{minutes} {words['min']}" if minutes else f"{seconds} {words['sec']}"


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
        f"<b>{head}</b>",
        f"<b>{html.escape(str(d.get(f'title_{lang}') or ''))}</b>",
        f"{w['zone']}: {html.escape(str(names.get(f'zone_{lang}') or w['none']))}",
        f"{w['device']}: {html.escape(', '.join(devices) if devices else str(names.get(f'device_{lang}') or w['server']))}",
        f"{w['value']}: {html.escape(value)}",
        f"{w['limit']}: {html.escape(limit)}",
        f"{w['time']}: {local:%d/%m/%Y %H:%M} (GMT+7)",
    ]
    if kind == "recovery":
        lines.append(f"{w['lasted']}: {_duration(payload.get('duration_sec', 0), w)}")
    elif kind == "alert" and d.get(f"hint_{lang}"):
        lines.append(html.escape(d[f"hint_{lang}"]))
    return "\n".join(lines)


def caption(payload: Dict[str, Any], lang: str) -> str:
    """Under a photo of an alert: what happened, which camera, and when the photo was taken (FR-CAM-10)."""
    local = datetime.fromisoformat(payload["ts"].replace("Z", "+00:00")).astimezone(LOCAL)
    return (f"{ICONS[payload['severity']]} <b>{html.escape(str(payload['details'].get(f'title_{lang}') or ''))}</b>\n"
            f"📷 {html.escape(str(payload['camera'][f'name_{lang}'] or ''))} · {local:%d/%m/%Y %H:%M:%S}")


def render_both(payload: Dict[str, Any]) -> str:
    return render(payload, "en") + "\n\n" + render(payload, "km")


def quiet_now(start: Optional[str], end: Optional[str], now: datetime) -> bool:
    """True inside the user's quiet hours, local time. 22:00 to 06:00 runs over midnight (FR-ALERT-15)."""
    if not start or not end:
        return False
    current = now.astimezone(LOCAL).strftime("%H:%M")
    return start <= current < end if start < end else current >= start or current < end


SUMMARY = {"en": "🌙 <b>During your quiet hours: {n} messages</b>", "km": "🌙 <b>ក្នុងម៉ោងស្ងាត់របស់អ្នក៖ សារ {n}</b>"}
LIMIT = 4000  # Telegram allows 4096 characters in one message


def summaries(messages: List[str], lang: str) -> List[str]:
    """The held messages in as few Telegram messages as fit, the count first."""
    parts, current = [], SUMMARY[lang].format(n=len(messages))
    for message in messages:
        if len(current) + len(message) + 2 > LIMIT:
            parts.append(current)
            current = ""
        current = f"{current}\n\n{message}" if current else message[:LIMIT]
    return parts + [current]


LINK_REPLIES = {
    "linked": "✅ Telegram is linked. You will receive alerts here.\n✅ Telegram បានភ្ជាប់។ អ្នកនឹងទទួលបានការជូនដំណឹងនៅទីនេះ។",
    "invalid": "This code is not valid or has expired.\nលេខកូដនេះមិនត្រឹមត្រូវ ឬផុតកំណត់។",
}
