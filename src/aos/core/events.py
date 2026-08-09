from __future__ import annotations

import asyncio
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable

from .ids import new_event_id


@dataclass
class Event:
    type: str
    data: dict[str, Any] = field(default_factory=dict)
    session_id: str | None = None
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=new_event_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "data": self.data,
            "session_id": self.session_id,
            "ts": self.ts,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


class EventBus:
    """Thread-safe pub/sub. Subscribers are asyncio.Queues (for WebSockets)
    or plain callables (for tests/sinks)."""

    def __init__(self) -> None:
        self._subs: set[asyncio.Queue[Event]] = set()
        self._callbacks: list[Callable[[Event], None]] = []
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(self, event: Event) -> None:
        with self._lock:
            subscribers = list(self._subs)
            callbacks = list(self._callbacks)
        if self._loop is not None:
            for q in subscribers:
                self._loop.call_soon_threadsafe(q.put_nowait, event)
        else:
            for q in subscribers:
                q.put_nowait(event)
        for cb in callbacks:
            cb(event)

    def on_event(self, callback: Callable[[Event], None]) -> None:
        with self._lock:
            self._callbacks.append(callback)

    def emit(self, type: str, data: dict[str, Any] | None = None, session_id: str | None = None) -> Event:
        event = Event(type=type, data=data or {}, session_id=session_id)
        self.publish(event)
        return event

    async def subscribe(self, session_id: str | None = None) -> AsyncIterator[Event]:
        q: asyncio.Queue[Event] = asyncio.Queue()
        with self._lock:
            self._subs.add(q)
        try:
            while True:
                event = await q.get()
                if session_id is None or event.session_id == session_id:
                    yield event
        finally:
            with self._lock:
                self._subs.discard(q)
