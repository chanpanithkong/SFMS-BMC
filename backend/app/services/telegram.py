"""Telegram texts in English and Khmer (FR-ALERT-07, FR-ALERT-08)."""
import html
from datetime import datetime
from typing import Any, Dict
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


def render_both(payload: Dict[str, Any]) -> str:
    return render(payload, "en") + "\n\n" + render(payload, "km")


LINK_REPLIES = {
    "linked": "✅ Telegram is linked. You will receive alerts here.\n✅ Telegram បានភ្ជាប់។ អ្នកនឹងទទួលបានការជូនដំណឹងនៅទីនេះ។",
    "invalid": "This code is not valid or has expired.\nលេខកូដនេះមិនត្រឹមត្រូវ ឬផុតកំណត់។",
}
