"""Input recording and deterministic replay for PYKILLER.

Records per-frame keyboard state during gameplay and plays it back by
feeding the recorded input into the game loop instead of real keyboard
events.  Replays are stored as compact JSON files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .logger import get_logger


REPLAY_DIR = Path.home() / ".pykiller" / "replays"


@dataclass
class ReplayFrame:
    """A single frame of recorded input."""
    frame: int
    keys: list[int]  # list of pressed key constants
    events: list[dict[str, Any]] = field(default_factory=list)  # notable events


class ReplayRecorder:
    """Records per-frame input data during a game session."""

    def __init__(self) -> None:
        self._frames: list[dict[str, Any]] = []
        self._recording = False
        self._metadata: dict[str, Any] = {}
        self._logger = get_logger()

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start_recording(self, metadata: dict[str, Any] | None = None) -> None:
        """Begin recording. *metadata* is stored in the replay header."""
        self._frames.clear()
        self._metadata = dict(metadata or {})
        self._recording = True
        self._logger.debug("Replay recording started")

    def stop_recording(self) -> None:
        self._recording = False
        self._logger.debug(f"Replay recording stopped ({len(self._frames)} frames)")

    def record_frame(self, frame: int, keys: tuple[int, ...],
                     events: list[dict[str, Any]] | None = None) -> None:
        """Record one frame of input.  Call every physics tick."""
        if not self._recording:
            return
        self._frames.append({
            "f": frame,
            "k": list(keys),
            "e": events or [],
        })

    # ── persistence ─────────────────────────────────────────────────────

    def save_replay(self, path: Path | None = None) -> Path | None:
        """Write the recorded replay to disk.

        Returns the path written to, or ``None`` on failure.
        """
        if not self._frames:
            self._logger.warning("No frames to save")
            return None
        if path is None:
            REPLAY_DIR.mkdir(parents=True, exist_ok=True)
            ts = self._metadata.get("timestamp", "unknown")
            path = REPLAY_DIR / f"replay_{ts}.json"
        try:
            data = {
                "version": 1,
                "metadata": self._metadata,
                "frames": self._frames,
            }
            path.write_text(json.dumps(data, indent=0, separators=(",", ":")))
            self._logger.debug(f"Replay saved to {path} ({len(self._frames)} frames)")
            return path
        except (IOError, OSError, PermissionError) as exc:
            self._logger.warning(f"Failed to save replay: {exc}")
            return None

    def frame_count(self) -> int:
        return len(self._frames)

    def reset(self) -> None:
        self._frames.clear()
        self._recording = False
        self._metadata.clear()


class ReplayPlayer:
    """Plays back a recorded replay by feeding stored input to the game."""

    def __init__(self, replay_data: dict[str, Any]) -> None:
        self._frames: dict[int, dict[str, Any]] = {}
        for f in replay_data.get("frames", []):
            self._frames[f["f"]] = f
        self._metadata = replay_data.get("metadata", {})
        self._max_frame = max(self._frames) if self._frames else 0
        self._logger = get_logger()
        self._logger.debug(
            f"ReplayPlayer initialised with {len(self._frames)} frames "
            f"(max frame {self._max_frame})"
        )

    @property
    def metadata(self) -> dict[str, Any]:
        return dict(self._metadata)

    def get_frame_input(self, frame: int) -> dict[str, Any] | None:
        """Return the recorded input for *frame*, or ``None`` if missing."""
        return self._frames.get(frame)

    def get_keys_for_frame(self, frame: int) -> list[int]:
        """Convenience: return only the key list for *frame*."""
        f = self._frames.get(frame)
        return f["k"] if f else []

    def is_finished(self, current_frame: int) -> bool:
        return current_frame > self._max_frame

    # ── persistence ─────────────────────────────────────────────────────

    @classmethod
    def load_from_file(cls, path: Path) -> ReplayPlayer | None:
        """Load a replay from a JSON file."""
        logger = get_logger()
        try:
            raw = path.read_text()
            data = json.loads(raw)
            return cls(data)
        except (json.JSONDecodeError, IOError, PermissionError) as exc:
            logger.warning(f"Failed to load replay from {path}: {exc}")
            return None

    @classmethod
    def list_replays(cls) -> list[Path]:
        """Return all saved replay file paths."""
        if not REPLAY_DIR.exists():
            return []
        return sorted(REPLAY_DIR.glob("*.json"))
