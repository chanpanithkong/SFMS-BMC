"""Server time. Tests move `clock.shift` to check hold times and delays without waiting."""
from datetime import datetime, timedelta, timezone


class Clock:
    shift = timedelta(0)

    def now(self) -> datetime:
        return datetime.now(timezone.utc) + self.shift


clock = Clock()


def iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if value else None
