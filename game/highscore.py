"""High score persistence for PYKILLER."""

from __future__ import annotations

import json
from pathlib import Path

SCORE_FILE = Path.home() / ".pykiller" / "scores.json"

_MAX_REASONABLE_SCORE = 100_000_000  # sanity cap to reject corrupt files


def load_high_score() -> int:
    """Read the best score from disk. Returns 0 if file missing or invalid."""
    try:
        data = json.loads(SCORE_FILE.read_text())
        if not isinstance(data, dict):
            return 0
        score = int(data.get("high_score", 0))
        if score < 0 or score > _MAX_REASONABLE_SCORE:
            return 0
        return score
    except (FileNotFoundError, json.JSONDecodeError, ValueError, KeyError):
        return 0


def save_high_score(score: int) -> bool:
    """Save *score* if it exceeds the current best. Returns True if new record."""
    if score < 0:
        return False
    current = load_high_score()
    if score <= current:
        return False
    SCORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCORE_FILE.write_text(json.dumps({"high_score": score}, indent=2))
    return True
