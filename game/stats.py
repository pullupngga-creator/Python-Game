"""Statistics tracking and persistence for PYKILLER."""

from __future__ import annotations

import json
from pathlib import Path


STATS_FILE = Path.home() / ".pykiller" / "stats.json"

_DEFAULT_STATS = {
    "enemies_killed": 0,
    "shots_fired": 0,
    "max_combo": 0,
    "powerups_collected": 0,
    "time_survived": 0,
}

_REQUIRED_KEYS = set(_DEFAULT_STATS.keys())


def _validate_stats(data: dict) -> dict:
    """Return a clean stats dict, falling back to defaults for any missing/invalid keys."""
    result = {}
    for key, default in _DEFAULT_STATS.items():
        val = data.get(key, default)
        result[key] = val if isinstance(val, int) else default
    return result


def load_stats() -> dict:
    """Load best statistics from file."""
    if not STATS_FILE.exists():
        return dict(_DEFAULT_STATS)
    try:
        with open(STATS_FILE, "r") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            return dict(_DEFAULT_STATS)
        return _validate_stats(raw)
    except (json.JSONDecodeError, IOError):
        return dict(_DEFAULT_STATS)


def save_stats(stats: dict) -> dict:
    """Save statistics if they beat the best records."""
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
        except IOError:
            pass

    return best
