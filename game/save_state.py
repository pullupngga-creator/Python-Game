"""Full game-state serialisation for save / load and mid-game resume."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from .logger import get_logger


SAVE_FILE = Path.home() / ".pykiller" / "save.json"


@dataclass
class GameSnapshot:
    """Frozen snapshot of all gameplay state needed to resume."""
    # Core
    score: int = 0
    wave: int = 1
    frame: int = 0
    difficulty: float = 0.0

    # Player
    player_x: float = 0.0
    player_y: float = 0.0
    player_hp: int = 100
    player_max_hp: int = 100
    player_powerups: dict[str, int] = field(default_factory=dict)
    player_shield: bool = False

    # Combo
    combo_count: int = 0
    combo_timer: int = 0

    # Enemies (list of dicts: type, x, y, hp, speed)
    enemies: list[dict[str, Any]] = field(default_factory=list)

    # Boss (dict or None)
    boss: dict[str, Any] | None = None

    # On-screen power-ups (list of dicts: type, x, y)
    powerups: list[dict[str, Any]] = field(default_factory=list)

    # Run statistics
    stats: dict[str, int] = field(default_factory=dict)

    # Achievement IDs that have been unlocked
    achievements_unlocked: list[str] = field(default_factory=list)

    # Difficulty preset name for reconstruction
    difficulty_preset: str = "normal"


class SaveStateManager:
    """Capture, persist, and restore full game state."""

    def __init__(self) -> None:
        self._logger = get_logger()

    # ── capture ─────────────────────────────────────────────────────────

    def save_snapshot(self, game: Any) -> GameSnapshot:
        """Build a :class:`GameSnapshot` from the live *game* object."""
        snap = GameSnapshot()
        snap.score = game.score
        snap.wave = game.wave_manager.current_wave
        snap.frame = game.frame
        snap.difficulty = game.difficulty

        snap.player_x = game.player.x
        snap.player_y = game.player.y
        snap.player_hp = game.player.hp
        snap.player_max_hp = game.player.max_hp
        snap.player_powerups = dict(game.player.active_powerups)
        snap.player_shield = game.player.has_shield

        snap.combo_count = game.combo_count
        snap.combo_timer = game.combo_timer

        # Enemies
        for en in game.enemies:
            if en.alive:
                snap.enemies.append({
                    "type": getattr(en, "enemy_type", "standard"),
                    "x": en.x,
                    "y": en.y,
                    "hp": en.hp,
                    "speed": en.speed,
                })

        # Boss
        if game.boss and game.boss.alive:
            snap.boss = {
                "x": game.boss.x,
                "y": game.boss.y,
                "hp": game.boss.hp,
                "max_hp": game.boss.max_hp,
                "phase": game.boss.phase,
            }

        # Power-ups on screen
        for p in game.powerups:
            if p.alive:
                snap.powerups.append({"type": p.type, "x": p.x, "y": p.y})

        # Stats
        snap.stats = {
            "enemies_killed": game.stats_enemies_killed,
            "shots_fired": game.stats_shots_fired,
            "max_combo": game.stats_max_combo,
            "powerups_collected": game.stats_powerups_collected,
            "time_survived": game.stats_time_survived,
        }

        # Achievements
        snap.achievements_unlocked = [
            a_id for a_id, a in game.achievements.achievements.items() if a.unlocked
        ]

        snap.difficulty_preset = game.config.difficulty.name

        return snap

    # ── persist ─────────────────────────────────────────────────────────

    def write_to_disk(self, snapshot: GameSnapshot, path: Path | None = None) -> bool:
        """Serialise *snapshot* to JSON on disk."""
        path = path or SAVE_FILE
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = asdict(snapshot)
            path.write_text(json.dumps(data, indent=2))
            self._logger.debug(f"Game state saved to {path}")
            return True
        except (IOError, OSError, PermissionError) as exc:
            self._logger.warning(f"Failed to save game state: {exc}")
            return False

    def load_from_disk(self, path: Path | None = None) -> GameSnapshot | None:
        """Deserialise a :class:`GameSnapshot` from disk."""
        path = path or SAVE_FILE
        try:
            if not path.exists():
                return None
            raw = path.read_text()
            if not raw.strip():
                return None
            data = json.loads(raw)
            snap = GameSnapshot(**data)
            self._logger.debug(f"Game state loaded from {path}")
            return snap
        except (json.JSONDecodeError, IOError, PermissionError, TypeError, ValueError) as exc:
            self._logger.warning(f"Failed to load game state: {exc}")
            return None

    # ── restore ─────────────────────────────────────────────────────────

    def restore(self, game: Any, snapshot: GameSnapshot) -> None:
        """Apply *snapshot* to a live *game* object, resuming play."""
        from .config import ALL_PRESETS, GameConfig, PRESET_MAP
        from .entities import BulletPool, ParticlePool, create_enemy
        from .spatial import SpatialGrid
        from .powerups import PowerUp
        from .waves import Boss

        # Config
        preset = PRESET_MAP.get(snapshot.difficulty_preset)
        if preset is None:
            preset = ALL_PRESETS[1]  # NORMAL
        game.config = GameConfig.for_difficulty(preset)

        # Pools
        game.bullet_pool = BulletPool()
        game.particle_pool = ParticlePool()
        game.grid = SpatialGrid()

        # Core
        game.score = snapshot.score
        game.frame = snapshot.frame
        game.difficulty = snapshot.difficulty

        # Player
        game.player.x = snapshot.player_x
        game.player.y = snapshot.player_y
        game.player.hp = snapshot.player_hp
        game.player.max_hp = snapshot.player_max_hp
        game.player.active_powerups = dict(snapshot.player_powerups)
        game.player.has_shield = snapshot.player_shield
        game.player.bullet_pool = game.bullet_pool

        # Combo
        game.combo_count = snapshot.combo_count
        game.combo_timer = snapshot.combo_timer

        # Enemies
        game.enemies = []
        for e_data in snapshot.enemies:
            en = create_enemy(e_data.get("type", "standard"),
                              game.difficulty, game.bullet_pool, game.config)
            en.x = e_data.get("x", en.x)
            en.y = e_data.get("y", en.y)
            en.hp = e_data.get("hp", en.hp)
            en.speed = e_data.get("speed", en.speed)
            game.enemies.append(en)

        # Boss
        if snapshot.boss:
            game.boss = Boss(game.difficulty, game.bullet_pool, game.config)
            game.boss.x = snapshot.boss.get("x", game.boss.x)
            game.boss.y = snapshot.boss.get("y", game.boss.y)
            game.boss.hp = snapshot.boss.get("hp", game.boss.hp)
            game.boss.max_hp = snapshot.boss.get("max_hp", game.boss.max_hp)
        else:
            game.boss = None

        # Power-ups
        game.powerups = []
        for p_data in snapshot.powerups:
            game.powerups.append(PowerUp(p_data["x"], p_data["y"], p_data["type"]))

        # Wave
        game.wave_manager.start_wave(snapshot.wave)

        # Stats
        s = snapshot.stats
        game.stats_enemies_killed = s.get("enemies_killed", 0)
        game.stats_shots_fired = s.get("shots_fired", 0)
        game.stats_max_combo = s.get("max_combo", 0)
        game.stats_powerups_collected = s.get("powerups_collected", 0)
        game.stats_time_survived = s.get("time_survived", 0)

        # Achievements – re-mark unlocked ones
        for a_id in snapshot.achievements_unlocked:
            ach = game.achievements.achievements.get(a_id)
            if ach:
                ach.unlocked = True

        self._logger.info(f"Game state restored: wave {snapshot.wave}, score {snapshot.score}")

    # ── convenience ─────────────────────────────────────────────────────

    def auto_save(self, game: Any) -> None:
        """Quick save (called on wave completion)."""
        snap = self.save_snapshot(game)
        self.write_to_disk(snap)

    def has_save(self) -> bool:
        return SAVE_FILE.exists() and SAVE_FILE.stat().st_size > 2

    def delete_save(self) -> None:
        """Remove the save file (e.g. after loading)."""
        try:
            SAVE_FILE.unlink(missing_ok=True)
        except OSError:
            pass
