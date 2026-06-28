"""Achievement tracking and notification system."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from .logger import get_logger

from .constants import (
    C_CYAN, C_GREEN, C_ORANGE, C_PINK, C_PURPLE, C_RED, C_WHITE, C_YELLOW,
    TOAST_DURATION,
)


ACHIEVEMENTS_FILE = Path.home() / ".pykiller" / "achievements.json"


@dataclass
class Achievement:
    """A single achievement definition."""
    id: str
    name: str
    description: str
    color: tuple
    unlocked: bool = False


# ── Achievement definitions ────────────────────────────────────────────────────

_ACHIEVEMENT_DEFS: list[dict] = [
    {"id": "first_blood", "name": "First Blood",
     "description": "Kill your first enemy", "color": C_RED},
    {"id": "combo_5", "name": "Combo Master",
     "description": "Reach 5x combo", "color": C_ORANGE},
    {"id": "combo_8", "name": "Unstoppable",
     "description": "Reach 8x combo", "color": C_YELLOW},
    {"id": "survive_5", "name": "Survivor",
     "description": "Survive 5 minutes", "color": C_GREEN},
    {"id": "boss_slayer", "name": "Boss Slayer",
     "description": "Defeat a boss", "color": C_PURPLE},
    {"id": "wave_10", "name": "Veteran",
     "description": "Reach wave 10", "color": C_CYAN},
    {"id": "no_damage", "name": "Untouchable",
     "description": "Complete a wave without damage", "color": C_WHITE},
    {"id": "collector", "name": "Collector",
     "description": "Collect 10 powerups in one run", "color": C_PINK},
]


class AchievementManager:
    """Manages achievement definitions, progress tracking, and toast notifications."""

    def __init__(self) -> None:
        self.achievements: dict[str, Achievement] = {}
        for d in _ACHIEVEMENT_DEFS:
            self.achievements[d["id"]] = Achievement(**d)
        self._pending_toasts: list[Achievement] = []
        self._toast_timer: int = 0
        self._current_toast: Achievement | None = None
        self._dirty: bool = False  # True when an achievement was unlocked since last save
        self.load_progress()

    # ── Persistence ───────────────────────────────────────────────────────

    def load_progress(self) -> None:
        """Load unlocked achievements from disk."""
        logger = get_logger()
        try:
            raw = ACHIEVEMENTS_FILE.read_text()
            if not raw.strip():
                logger.debug("Achievements file is empty, using defaults")
                return
            data = json.loads(raw)
            if isinstance(data, dict):
                for aid, unlocked in data.items():
                    if aid in self.achievements and unlocked is True:
                        self.achievements[aid].unlocked = True
                logger.debug(f"Achievements loaded from {ACHIEVEMENTS_FILE}")
        except (FileNotFoundError, json.JSONDecodeError, IOError) as e:
            logger.debug(f"Failed to load achievements: {e}")

    def save_progress(self) -> None:
        """Persist unlocked achievements to disk (only if dirty)."""
        logger = get_logger()
        if not self._dirty:
            return
        ACHIEVEMENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = {a.id: a.unlocked for a in self.achievements.values()}
        try:
            ACHIEVEMENTS_FILE.write_text(json.dumps(data, indent=2))
            self._dirty = False
            logger.debug(f"Achievements saved to {ACHIEVEMENTS_FILE}")
        except (IOError, OSError, PermissionError) as e:
            logger.warning(f"Failed to save achievements: {e}")

    # ── Checking ──────────────────────────────────────────────────────────

    def check(self, event_type: str, data: dict[str, int | bool] | None = None) -> None:
        """Check if an event triggers any achievements.

        Supported event types:
          - "enemy_killed" (data: {"total": int})
          - "combo"        (data: {"count": int})
          - "boss_defeated"
          - "wave_complete"(data: {"wave": int, "damage_taken_this_wave": int})
          - "time_survived"(data: {"seconds": int})
          - "powerup"      (data: {"total": int})
        """
        data = data or {}
        checks: dict[str, callable[[], bool]] = {
            "first_blood": lambda: data.get("total", 0) >= 1,
            "combo_5": lambda: data.get("count", 0) >= 5,
            "combo_8": lambda: data.get("count", 0) >= 8,
            "survive_5": lambda: data.get("seconds", 0) >= 300,
            "boss_slayer": lambda: True,
            "wave_10": lambda: data.get("wave", 0) >= 10,
            "no_damage": lambda: data.get("damage_taken_this_wave", 0) == 0,
            "collector": lambda: data.get("total", 0) >= 10,
        }

        event_map: dict[str, list[str]] = {
            "enemy_killed": ["first_blood"],
            "combo": ["combo_5", "combo_8"],
            "boss_defeated": ["boss_slayer"],
            "wave_complete": ["wave_10", "no_damage"],
            "time_survived": ["survive_5"],
            "powerup": ["collector"],
        }

        for ach_id in event_map.get(event_type, []):
            ach = self.achievements.get(ach_id)
            if ach and not ach.unlocked:
                check_fn = checks.get(ach_id)
                if check_fn and check_fn():
                    ach.unlocked = True
                    self._dirty = True
                    self._pending_toasts.append(ach)
                    # Auto-persist immediately on unlock
                    self.save_progress()

    # ── Toast notifications ───────────────────────────────────────────────

    def update_toasts(self) -> None:
        """Advance toast animation state (call once per frame)."""
        if self._current_toast and self._toast_timer > 0:
            self._toast_timer -= 1
            if self._toast_timer <= 0:
                self._current_toast = None

        if self._current_toast is None and self._pending_toasts:
            self._current_toast = self._pending_toasts.pop(0)
            self._toast_timer = TOAST_DURATION

    def get_current_toast(self) -> Achievement | None:
        return self._current_toast

    def get_toast_timer(self) -> int:
        return self._toast_timer

    # ── Reset for new run ─────────────────────────────────────────────────

    def reset_run_state(self) -> None:
        """Clear pending toasts (call when starting a new game)."""
        self._pending_toasts.clear()
        self._current_toast = None
        self._toast_timer = 0
