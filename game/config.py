"""Centralized game configuration and difficulty presets."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import TypedDict

from .logger import get_logger


class ConfigData(TypedDict):
    """Typed dictionary for configuration file data."""
    difficulty: str
    sfx_volume: float
    music_volume: float


class StatsData(TypedDict):
    """Typed dictionary for statistics data."""
    enemies_killed: int
    shots_fired: int
    max_combo: int
    powerups_collected: int
    time_survived: int


class HighScoreData(TypedDict):
    """Typed dictionary for high score data."""
    high_score: int


class AchievementData(TypedDict):
    """Typed dictionary for achievement data."""
    id: str
    name: str
    description: str
    color: tuple[int, int, int]

from .constants import (
    BOMBER_HP_BASE, BOMBER_SHOOT_INTERVAL, BOSS_HP_BASE,
    COMBO_TIMEOUT, E_BASE_SHOOT, E_SHOOT_DIFF_SCALE,
    ENEMY_KILL_SCORE_BASE, FPS, HOMING_BASE, HOMING_DIFF_SCALE, H, W,
    INVINCIBILITY_FRAMES, MAX_DIFFICULTY,
    P_HP_MAX, P_SHOOT_CD, P_SPEED,
    PLAYER_COLLISION_DAMAGE, PLAYER_HIT_DAMAGE,
    POWERUP_DROP_CHANCE, POWERUP_HEALTH_RESTORE, POWERUP_SPEED_MULT,
    SCOUT_SPEED_MULT, SNIPER_SHOOT_INTERVAL, TRANSITION_SPEED,
    TUTORIAL_DURATION,
)


CONFIG_FILE = Path.home() / ".pykiller" / "config.json"


@dataclass(frozen=True)
class DifficultyPreset:
    """A named difficulty configuration."""
    name: str
    display_name: str
    description: str
    enemy_speed_mult: float = 1.0
    enemy_hp_mult: float = 1.0
    enemy_shoot_mult: float = 1.0
    enemy_count_mult: float = 1.0
    powerup_drop_chance: float = POWERUP_DROP_CHANCE
    player_hp: int = P_HP_MAX
    combo_timeout: int = COMBO_TIMEOUT
    score_mult: float = 1.0


# ── Pre-defined presets ────────────────────────────────────────────────────────

EASY = DifficultyPreset(
    name="easy",
    display_name="EASY",
    description="Slower enemies, more powerups, 150 HP",
    enemy_speed_mult=0.7,
    enemy_hp_mult=0.7,
    enemy_shoot_mult=0.6,
    enemy_count_mult=0.8,
    powerup_drop_chance=0.25,
    player_hp=150,
    combo_timeout=120,
    score_mult=0.75,
)

NORMAL = DifficultyPreset(
    name="normal",
    display_name="NORMAL",
    description="Standard balance, 100 HP",
    enemy_speed_mult=1.0,
    enemy_hp_mult=1.0,
    enemy_shoot_mult=1.0,
    enemy_count_mult=1.0,
    powerup_drop_chance=POWERUP_DROP_CHANCE,
    player_hp=P_HP_MAX,
    combo_timeout=COMBO_TIMEOUT,
    score_mult=1.0,
)

HARD = DifficultyPreset(
    name="hard",
    display_name="HARD",
    description="Faster enemies, fewer powerups, 75 HP",
    enemy_speed_mult=1.3,
    enemy_hp_mult=1.4,
    enemy_shoot_mult=1.4,
    enemy_count_mult=1.2,
    powerup_drop_chance=0.10,
    player_hp=75,
    combo_timeout=70,
    score_mult=1.5,
)

EXPERT = DifficultyPreset(
    name="expert",
    display_name="EXPERT",
    description="Brutal. 50 HP, no continues.",
    enemy_speed_mult=1.6,
    enemy_hp_mult=1.8,
    enemy_shoot_mult=1.8,
    enemy_count_mult=1.4,
    powerup_drop_chance=0.06,
    player_hp=50,
    combo_timeout=55,
    score_mult=2.0,
)

ALL_PRESETS: list[DifficultyPreset] = [EASY, NORMAL, HARD, EXPERT]
PRESET_MAP: dict[str, DifficultyPreset] = {p.name: p for p in ALL_PRESETS}


@dataclass
class GameConfig:
    """Central configuration for a game session."""

    # Difficulty
    difficulty: DifficultyPreset = field(default_factory=lambda: NORMAL)

    # Window
    width: int = W
    height: int = H
    fps: int = FPS

    # Player base values (before difficulty scaling)
    player_speed: float = P_SPEED
    player_shoot_cd: int = P_SHOOT_CD
    player_hit_damage: int = PLAYER_HIT_DAMAGE
    player_collision_damage: int = PLAYER_COLLISION_DAMAGE
    invincibility_frames: int = INVINCIBILITY_FRAMES

    # Enemy base values
    enemy_base_shoot: float = E_BASE_SHOOT
    enemy_shoot_diff_scale: float = E_SHOOT_DIFF_SCALE
    homing_base: float = HOMING_BASE
    homing_diff_scale: float = HOMING_DIFF_SCALE
    max_difficulty: float = MAX_DIFFICULTY

    # Scoring
    enemy_kill_score_base: int = ENEMY_KILL_SCORE_BASE

    # Power-ups
    powerup_health_restore: int = POWERUP_HEALTH_RESTORE
    powerup_speed_mult: float = POWERUP_SPEED_MULT

    # Boss
    boss_hp_base: int = BOSS_HP_BASE

    # Timing / UI
    transition_speed: int = TRANSITION_SPEED
    tutorial_duration: int = TUTORIAL_DURATION

    # Audio volumes (persisted)
    sfx_volume: float = 0.8
    music_volume: float = 0.8

    # Computed properties ─────────────────────────────────────────────────────

    @property
    def effective_player_hp(self) -> int:
        return self.difficulty.player_hp

    @property
    def effective_powerup_drop(self) -> float:
        return self.difficulty.powerup_drop_chance

    @property
    def effective_combo_timeout(self) -> int:
        return self.difficulty.combo_timeout

    @property
    def effective_score_mult(self) -> float:
        return self.difficulty.score_mult

    # Factory ────────────────────────────────────────────────────────────────

    @classmethod
    def for_difficulty(cls, preset: DifficultyPreset, **overrides: float | str | int) -> GameConfig:
        """Create a GameConfig for the given difficulty preset."""
        cfg = cls(difficulty=preset)
        for k, v in overrides.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)
        return cfg

    # Persistence ────────────────────────────────────────────────────────────

    def save(self) -> None:
        """Persist player preferences to disk."""
        logger = get_logger()
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        data: ConfigData = {
            "difficulty": self.difficulty.name,
            "sfx_volume": self.sfx_volume,
            "music_volume": self.music_volume,
        }
        try:
            CONFIG_FILE.write_text(json.dumps(data, indent=2))
            logger.debug(f"Configuration saved to {CONFIG_FILE}")
        except (IOError, OSError, PermissionError) as e:
            logger.warning(f"Failed to save configuration: {e}")

    @classmethod
    def load(cls) -> GameConfig:
        """Load saved preferences, falling back to defaults."""
        logger = get_logger()
        try:
            if not CONFIG_FILE.exists():
                logger.debug("Config file not found, using defaults")
                return cls()
            raw = CONFIG_FILE.read_text()
            if not raw.strip():
                logger.debug("Config file is empty, using defaults")
                return cls()
            data = json.loads(raw)
            if not isinstance(data, dict):
                logger.warning(f"Invalid configuration format in {CONFIG_FILE}")
                return cls()
            preset_name = data.get("difficulty", "normal")
            preset = PRESET_MAP.get(preset_name, NORMAL)
            cfg = cls(difficulty=preset)
            cfg.sfx_volume = cls._clamp_volume(data.get("sfx_volume", 0.8))
            cfg.music_volume = cls._clamp_volume(data.get("music_volume", 0.8))
            logger.debug(f"Configuration loaded from {CONFIG_FILE}")
            return cfg
        except (FileNotFoundError, json.JSONDecodeError, IOError, ValueError,
                PermissionError) as e:
            logger.debug(f"Using default configuration: {e}")
            return cls()

    @staticmethod
    def _clamp_volume(value: float) -> float:
        """Clamp a volume value to the valid 0.0-1.0 range."""
        if not isinstance(value, (int, float)) or value != value:  # NaN check
            return 0.8
        return max(0.0, min(1.0, float(value)))
