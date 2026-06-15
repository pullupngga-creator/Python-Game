"""High score persistence for PYKILLER."""

from __future__ import annotations

import json
from pathlib import Path

SCORE_FILE = Path.home() / ".pykiller" / "scores.json"


def load_high_score() -> int:
    """Read the best score from disk. Returns 0 if file missing or invalid."""
    try:
        data = json.loads(SCORE_FILE.read_text())
        return int(data.get("high_score", 0))
    except (FileNotFoundError, json.JSONDecodeError, ValueError, KeyError):
        return 0


def save_high_score(score: int) -> bool:
    """Save *score* if it exceeds the current best. Returns True if new record."""
    current = load_high_score()
    if score <= current:
        return False
    SCORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCORE_FILE.write_text(json.dumps({"high_score": score}, indent=2))
    return True
