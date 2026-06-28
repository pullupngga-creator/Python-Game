"""JSON-based wave pattern editor and custom wave manager for PYKILLER.

Provides:
* :class:`WaveDefinition` – dataclass describing a single wave.
* :class:`WaveEditor`     – load / save / validate wave pattern files.
* :class:`CustomWaveManager` – drop-in replacement for :class:`WaveManager`
  that uses user-defined wave definitions instead of procedural formulas.

CLI usage::

    python -m game.wave_editor --create-default my_waves.json
    python -m game.wave_editor --validate     my_waves.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from .logger import get_logger


# ── Wave definition ───────────────────────────────────────────────────────────

@dataclass
class WaveDefinition:
    """Description of a single wave's enemy composition."""
    wave_num: int = 1
    is_boss: bool = False

    # Each entry: {"type": "scout", "count": 5, "spawn_interval": 45, "delay": 0}
    enemies: list[dict[str, Any]] = field(default_factory=list)

    # Only used when *is_boss* is True.
    # {"hp_base": 200, "hp_per_difficulty": 40}
    boss_config: dict[str, Any] | None = None


# ── Editor ────────────────────────────────────────────────────────────────────

class WaveEditor:
    """Load, save, create, and validate wave pattern files."""

    def __init__(self) -> None:
        self._logger = get_logger()

    # ── I/O ─────────────────────────────────────────────────────────────

    def load_pattern(self, path: Path) -> list[WaveDefinition]:
        """Parse a JSON file into a list of :class:`WaveDefinition`."""
        try:
            raw = path.read_text()
            data = json.loads(raw)
            defs: list[WaveDefinition] = []
            for entry in data.get("waves", []):
                defs.append(WaveDefinition(**entry))
            self._logger.debug(f"Loaded {len(defs)} wave definitions from {path}")
            return defs
        except (json.JSONDecodeError, IOError, TypeError) as exc:
            self._logger.warning(f"Failed to load wave pattern from {path}: {exc}")
            return []

    def save_pattern(self, definitions: list[WaveDefinition],
                     path: Path) -> bool:
        """Serialise *definitions* to a JSON file."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {"waves": [asdict(d) for d in definitions]}
            path.write_text(json.dumps(data, indent=2))
            self._logger.debug(f"Saved {len(definitions)} wave definitions to {path}")
            return True
        except (IOError, OSError, PermissionError) as exc:
            self._logger.warning(f"Failed to save wave pattern: {exc}")
            return False

    # ── default pattern ─────────────────────────────────────────────────

    def create_default(self, num_waves: int = 20) -> list[WaveDefinition]:
        """Generate a sensible default pattern matching the procedural logic."""
        defs: list[WaveDefinition] = []
        for wave in range(1, num_waves + 1):
            is_boss = (wave % 5 == 0)
            d = WaveDefinition(wave_num=wave, is_boss=is_boss)
            if is_boss:
                d.boss_config = {"hp_base": 200, "hp_per_difficulty": 40}
            else:
                enemies: list[dict[str, Any]] = []
                count = min(5 + wave * 2, 30)
                # Build type weights matching WaveManager._get_enemy_type
                enemies.append({"type": "scout", "count": count // 3,
                                "spawn_interval": max(30, 90 - wave * 3), "delay": 0})
                enemies.append({"type": "standard", "count": count // 3,
                                "spawn_interval": max(30, 90 - wave * 3), "delay": 0})
                if wave >= 3:
                    enemies.append({"type": "bomber", "count": count // 6,
                                    "spawn_interval": max(30, 90 - wave * 3), "delay": 0})
                if wave >= 5:
                    enemies.append({"type": "sniper", "count": max(1, count // 8),
                                    "spawn_interval": max(30, 90 - wave * 3), "delay": 0})
                d.enemies = enemies
            defs.append(d)
        return defs

    # ── validation ──────────────────────────────────────────────────────

    def validate(self, definitions: list[WaveDefinition]) -> list[str]:
        """Return a list of error strings (empty = valid)."""
        errors: list[str] = []
        valid_types = {"scout", "standard", "bomber", "sniper"}
        seen_waves: set[int] = set()

        for d in definitions:
            if d.wave_num in seen_waves:
                errors.append(f"Duplicate wave number: {d.wave_num}")
            seen_waves.add(d.wave_num)

            if d.wave_num < 1:
                errors.append(f"Invalid wave number: {d.wave_num}")

            if d.is_boss:
                if d.boss_config is None:
                    errors.append(f"Wave {d.wave_num}: boss wave with no boss_config")
            else:
                total_count = 0
                for e in d.enemies:
                    etype = e.get("type", "")
                    if etype not in valid_types:
                        errors.append(
                            f"Wave {d.wave_num}: unknown enemy type '{etype}' "
                            f"(valid: {', '.join(sorted(valid_types))})"
                        )
                    cnt = e.get("count", 0)
                    if cnt < 0:
                        errors.append(f"Wave {d.wave_num}: negative enemy count {cnt}")
                    total_count += cnt
                    interval = e.get("spawn_interval", 0)
                    if interval < 0:
                        errors.append(f"Wave {d.wave_num}: negative spawn interval")
                if total_count == 0 and not d.is_boss:
                    errors.append(f"Wave {d.wave_num}: no enemies defined")

        return errors

    # ── CLI ─────────────────────────────────────────────────────────────

    def cli(self, args: list[str] | None = None) -> int:
        """Simple CLI entry point.

        Usage:
            --create-default <path>  Generate default wave file
            --validate <path>        Validate an existing wave file
        """
        args = args or sys.argv[1:]
        if not args:
            print("Usage: python -m game.wave_editor --create-default <path> | --validate <path>")
            return 1

        if args[0] == "--create-default" and len(args) >= 2:
            defs = self.create_default()
            path = Path(args[1])
            if self.save_pattern(defs, path):
                print(f"Created default wave pattern with {len(defs)} waves at {path}")
                return 0
            print("Failed to save pattern")
            return 1

        if args[0] == "--validate" and len(args) >= 2:
            path = Path(args[1])
            defs = self.load_pattern(path)
            if not defs:
                print(f"Could not load wave pattern from {path}")
                return 1
            errors = self.validate(defs)
            if errors:
                print(f"Validation failed ({len(errors)} error(s)):")
                for e in errors:
                    print(f"  - {e}")
                return 1
            print(f"Validation passed: {len(defs)} waves OK")
            return 0

        print("Unknown arguments")
        return 1


# ── Custom wave manager ───────────────────────────────────────────────────────

class CustomWaveManager:
    """Drop-in replacement for :class:`~waves.WaveManager` driven by
    :class:`WaveDefinition` patterns instead of procedural formulas.
    """

    def __init__(self, definitions: list[WaveDefinition],
                 config: Any = None) -> None:
        self.config = config
        self._defs = {d.wave_num: d for d in definitions}
        self.current_wave = 1
        self.wave_timer = 0
        self.banner_timer = 0
        self.showing_banner = False
        self.boss_incoming = False
        self._boss_spawned = False

        # Spawning state
        self._spawn_queue: list[dict[str, Any]] = []
        self._spawn_timer = 0
        self._spawn_index = 0
        self.enemies_spawned = 0
        self.enemies_to_spawn = 0

    # ── public API (same as WaveManager) ────────────────────────────────

    def start_wave(self, wave_num: int) -> None:
        self.current_wave = wave_num
        self.banner_timer = 180
        self.showing_banner = True
        self._boss_spawned = False
        self._spawn_queue.clear()
        self._spawn_index = 0
        self._spawn_timer = 0
        self.enemies_spawned = 0
        self.wave_timer = 0

        defn = self._defs.get(wave_num)
        if defn is None:
            # Fallback: generate procedural-like counts
            defn = WaveDefinition(
                wave_num=wave_num,
                is_boss=(wave_num % 5 == 0),
                enemies=[{"type": "standard", "count": min(5 + wave_num * 2, 30),
                          "spawn_interval": max(30, 90 - wave_num * 3), "delay": 0}],
            )

        self.boss_incoming = defn.is_boss
        if not defn.is_boss:
            # Flatten enemy list into a spawn queue
            for entry in defn.enemies:
                count = entry.get("count", 1)
                interval = entry.get("spawn_interval", 60)
                delay = entry.get("delay", 0)
                for i in range(count):
                    self._spawn_queue.append({
                        "type": entry.get("type", "standard"),
                        "interval": interval,
                        "delay": delay if i == 0 else 0,
                    })
            self.enemies_to_spawn = len(self._spawn_queue)
        else:
            self.enemies_to_spawn = 0

    def update(self) -> tuple[bool, str | None]:
        if self.showing_banner:
            self.banner_timer -= 1
            if self.banner_timer <= 0:
                self.showing_banner = False
            return False, None

        if self.boss_incoming:
            if not self._boss_spawned:
                self._boss_spawned = True
                return True, "boss"
            return False, None

        # Regular wave spawning
        if self._spawn_index < len(self._spawn_queue):
            entry = self._spawn_queue[self._spawn_index]
            delay = entry.get("delay", 0)
            if delay > 0:
                self._spawn_timer += 1
                if self._spawn_timer >= delay:
                    self._spawn_timer = 0
                    self._spawn_index += 1
                    self.enemies_spawned += 1
                    return True, entry["type"]
                return False, None

            self._spawn_timer += 1
            interval = entry.get("interval", 60)
            if self._spawn_timer >= interval:
                self._spawn_timer = 0
                self._spawn_index += 1
                self.enemies_spawned += 1
                return True, entry["type"]

        return False, None

    def is_wave_complete(self, enemies_remaining: int) -> bool:
        if self.boss_incoming:
            return enemies_remaining == 0
        return self._spawn_index >= len(self._spawn_queue) and enemies_remaining == 0

    def get_banner_text(self) -> str:
        if self.boss_incoming:
            return "BOSS INCOMING"
        return f"WAVE {self.current_wave}"


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    sys.exit(WaveEditor().cli())
