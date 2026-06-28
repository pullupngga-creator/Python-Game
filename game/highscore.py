"""High score persistence for PYKILLER."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from .config import HighScoreData
from .logger import get_logger

SCORE_FILE = Path.home() / ".pykiller" / "scores.json"

_MAX_REASONABLE_SCORE = 100_000_000  # sanity cap to reject corrupt files


def load_high_score() -> int:
    """Read the best score from disk. Returns 0 if file missing or invalid."""
    logger = get_logger()
    try:
        if not SCORE_FILE.exists():
            return 0
        raw = SCORE_FILE.read_text()
        if not raw.strip():
            logger.debug("High score file is empty")
            return 0
        data = json.loads(raw)
        if not isinstance(data, dict):
            logger.warning(f"Invalid high score format in {SCORE_FILE}")
            return 0
        score = int(data.get("high_score", 0))
        if score < 0 or score > _MAX_REASONABLE_SCORE:
            logger.warning(f"High score {score} exceeds reasonable bounds")
            return 0
        logger.debug(f"High score loaded: {score}")
        return score
    except (FileNotFoundError, json.JSONDecodeError, ValueError, KeyError,
            PermissionError, IOError) as e:
        logger.debug(f"Failed to load high score: {e}")
        return 0


def save_high_score(score: int) -> bool:
    """Save *score* if it exceeds the current best. Returns True if new record."""
    logger = get_logger()
    if score < 0:
        logger.warning(f"Attempted to save negative score: {score}")
        return False
    current = load_high_score()
    if score <= current:
        return False
    SCORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        data: HighScoreData = {"high_score": score}
        SCORE_FILE.write_text(json.dumps(data, indent=2))
        logger.info(f"New high score saved: {score}")
        return True
    except (IOError, OSError, PermissionError) as e:
        logger.warning(f"Failed to save high score: {e}")
        return False
