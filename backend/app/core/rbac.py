"""Permission matrix of SRS section 2.3. The backend check is the control; the UI only hides buttons."""
from typing import Dict, FrozenSet

_VIEW = {"view", "profile"}
_USER = _VIEW | {"control", "circulation", "alerts.ack", "schedules"}
_ADMIN = _USER | {"settings", "dose", "calibrate", "maintenance", "schedules.high_power", "admin"}

ROLES: Dict[str, FrozenSet[str]] = {
    "admin": frozenset(_ADMIN),
    "user": frozenset(_USER),
    "viewer": frozenset(_VIEW),
}
