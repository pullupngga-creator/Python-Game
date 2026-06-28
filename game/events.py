"""Lightweight publish/subscribe event bus for decoupled communication."""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Callable

from .logger import get_logger


# Well-known event types (not enforced, but documented for consistency)
ENEMY_KILLED = "enemy_killed"
BOSS_DEFEATED = "boss_defeated"
PLAYER_DAMAGED = "player_damaged"
PLAYER_DIED = "player_died"
WAVE_STARTED = "wave_started"
WAVE_COMPLETED = "wave_completed"
POWERUP_COLLECTED = "powerup_collected"
COMBO_CHANGED = "combo_changed"
SCORE_CHANGED = "score_changed"
GAME_OVER = "game_over"
GAME_PAUSED = "game_paused"
GAME_RESUMED = "game_resumed"
GAME_STARTED = "game_started"


class EventBus:
    """Central pub/sub event bus.

    Handlers are called synchronously in priority order (lower number = higher
    priority, called first).  Exceptions in handlers are caught and logged so
    one bad subscriber cannot break the whole bus.
    """

    def __init__(self) -> None:
        # event_type -> list of (priority, handler)
        self._handlers: dict[str, list[tuple[int, Callable]]] = defaultdict(list)
        self._logger = get_logger()

    # ── subscribe / unsubscribe ─────────────────────────────────────────

    def subscribe(self, event_type: str, handler: Callable,
                  priority: int = 0) -> None:
        """Register *handler* for *event_type*.

        Lower *priority* values are called first.
        """
        entry = (priority, handler)
        bucket = self._handlers[event_type]
        bucket.append(entry)
        bucket.sort(key=lambda e: e[0])

    def unsubscribe(self, event_type: str, handler: Callable) -> None:
        """Remove *handler* from *event_type*."""
        bucket = self._handlers.get(event_type)
        if bucket:
            self._handlers[event_type] = [
                (p, h) for p, h in bucket if h is not handler
            ]

    # ── emit ────────────────────────────────────────────────────────────

    def emit(self, event_type: str, data: dict[str, Any] | None = None) -> None:
        """Dispatch *event_type* to all registered handlers."""
        bucket = self._handlers.get(event_type)
        if not bucket:
            return
        payload = data or {}
        for _priority, handler in bucket:
            try:
                handler(payload)
            except Exception:
                self._logger.exception(
                    f"Handler {handler!r} raised on event '{event_type}'"
                )

    # ── housekeeping ────────────────────────────────────────────────────

    def clear(self, event_type: str | None = None) -> None:
        """Remove all handlers, or only those for *event_type*."""
        if event_type is None:
            self._handlers.clear()
        else:
            self._handlers.pop(event_type, None)

    def handler_count(self, event_type: str) -> int:
        """Return the number of handlers registered for *event_type*."""
        return len(self._handlers.get(event_type, []))

    def __repr__(self) -> str:
        total = sum(len(v) for v in self._handlers.values())
        return f"<EventBus events={len(self._handlers)} handlers={total}>"
