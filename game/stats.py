"""Statistics tracking and persistence for PYKILLER."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TypedDict

from .config import StatsData
from .logger import get_logger


STATS_FILE = Path.home() / ".pykiller" / "stats.json"

_DEFAULT_STATS: StatsData = {
    "enemies_killed": 0,
    "shots_fired": 0,
    "max_combo": 0,
    "powerups_collected": 0,
    "time_survived": 0,
}

_REQUIRED_KEYS = set(_DEFAULT_STATS.keys())


def _validate_stats(data: dict) -> StatsData:
    """Return a clean stats dict, falling back to defaults for any missing/invalid keys."""
    result: StatsData = {}
    for key, default in _DEFAULT_STATS.items():
        val = data.get(key, default)
        result[key] = val if isinstance(val, int) else default
    return result


def load_stats() -> dict[str, int]:
    """Load best statistics from file."""
    logger = get_logger()
    if not STATS_FILE.exists():
        logger.debug("Stats file not found, using defaults")
        return dict(_DEFAULT_STATS)
    try:
        raw = STATS_FILE.read_text()
        if not raw.strip():
            logger.debug("Stats file is empty, using defaults")
            return dict(_DEFAULT_STATS)
        data = json.loads(raw)
        if not isinstance(data, dict):
            logger.warning(f"Invalid stats format in {STATS_FILE}")
            return dict(_DEFAULT_STATS)
        logger.debug(f"Statistics loaded from {STATS_FILE}")
        return _validate_stats(data)
    except (json.JSONDecodeError, IOError, PermissionError, ValueError) as e:
        logger.warning(f"Failed to load statistics: {e}")
        return dict(_DEFAULT_STATS)


def save_stats(stats: dict[str, int]) -> dict[str, int]:
    """Save statistics if they beat the best records."""
    logger = get_logger()
    best = load_stats()
    updated = False

    for key in _REQUIRED_KEYS:
        if stats.get(key, 0) > best.get(key, 0):
            best[key] = stats.get(key, 0)
            updated = True

    if updated:
        STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(STATS_FILE, "w") as f:
                json.dump(best, f)
            logger.debug(f"Statistics saved to {STATS_FILE}")
        except (IOError, PermissionError) as e:
            logger.warning(f"Failed to save statistics: {e}")

    return best
