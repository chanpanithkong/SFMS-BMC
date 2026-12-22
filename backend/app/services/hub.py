"""Open WebSocket connections. One backend process serves them all (C-05)."""
import asyncio
import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set

from fastapi import WebSocket


@dataclass(eq=False)
class Connection:
    ws: WebSocket
    user_id: uuid.UUID
    family: str
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=500))


class Hub:
    def __init__(self) -> None:
        self.connections: Set[Connection] = set()
        self.closers: List[Callable[[uuid.UUID, Optional[str]], None]] = []  # other open connections of a session, such as live video

    def broadcast(self, event: str, data: Dict[str, Any]) -> None:
        if not self.connections:
            return
        text = json.dumps({"event": event, "data": data}, ensure_ascii=False, separators=(",", ":"))  # once for all clients
        for conn in list(self.connections):
            try:
                conn.queue.put_nowait(text)
            except asyncio.QueueFull:  # a stalled client reconnects and reloads the current state
                self._stop(conn)

    def close(self, user_id: uuid.UUID, family: Optional[str] = None) -> None:
        """Close all connections of a user, or only those of one session."""
        for closer in self.closers:
            closer(user_id, family)
        for conn in list(self.connections):
            if conn.user_id == user_id and (family is None or conn.family == family):
                self._stop(conn)

    def _stop(self, conn: Connection) -> None:
        self.connections.discard(conn)
        while not conn.queue.empty():
            conn.queue.get_nowait()
        conn.queue.put_nowait(None)


hub = Hub()
