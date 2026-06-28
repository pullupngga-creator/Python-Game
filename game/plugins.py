"""Dynamic plugin registry for enemy types, power-up types, and weapons.

Replaces the hardcoded ``_ENEMY_FACTORY`` dict in *entities.py* and the
``_POWERUP_CONFIG`` dict in *powerups.py* with a registry that supports
runtime registration of new types (e.g. from mods or future DLC).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable

from .logger import get_logger


# ── Registration records ──────────────────────────────────────────────────────

@dataclass
class EnemyRegistration:
    """Metadata for a registered enemy type."""
    type_id: str
    factory: Callable[..., Any]  # (difficulty, bullet_pool, config) -> Enemy
    min_wave: int = 1
    weight: float = 1.0
    description: str = ""


@dataclass
class PowerUpRegistration:
    """Metadata for a registered power-up type."""
    type_id: str
    factory: Callable[..., Any] | None = None  # (x, y, type_id) -> PowerUp
    config: dict[str, Any] = field(default_factory=dict)
    weight: float = 1.0
    description: str = ""


@dataclass
class WeaponRegistration:
    """Metadata for a registered weapon type."""
    type_id: str
    fire_fn: Callable[..., None] | None = None  # (player, bullet_pool, sounds) -> None
    config: dict[str, Any] = field(default_factory=dict)
    description: str = ""


# ── Registry ──────────────────────────────────────────────────────────────────

class PluginRegistry:
    """Central registry for pluggable game content.

    All built-in types are pre-registered by :meth:`register_defaults`.
    External code (mods, tests, CLI tools) can call the ``register_*``
    methods to add new types at runtime.
    """

    def __init__(self) -> None:
        self._enemies: dict[str, EnemyRegistration] = {}
        self._powerups: dict[str, PowerUpRegistration] = {}
        self._weapons: dict[str, WeaponRegistration] = {}
        self._logger = get_logger()

    # ── enemy types ─────────────────────────────────────────────────────

    def register_enemy(self, type_id: str, factory: Callable,
                       min_wave: int = 1, weight: float = 1.0,
                       description: str = "") -> None:
        self._enemies[type_id] = EnemyRegistration(
            type_id=type_id, factory=factory,
            min_wave=min_wave, weight=weight,
            description=description,
        )

    def create_enemy(self, type_id: str, difficulty: float,
                     bullet_pool: Any, config: Any = None) -> Any:
        """Instantiate an enemy of the given *type_id*."""
        reg = self._enemies.get(type_id)
        if reg is None:
            self._logger.warning(f"Unknown enemy type '{type_id}', falling back to 'standard'")
            reg = self._enemies.get("standard")
            if reg is None:
                raise ValueError("No 'standard' enemy registered")
        return reg.factory(difficulty, bullet_pool, config)

    def get_enemy_types(self, current_wave: int) -> list[tuple[str, float]]:
        """Return (type_id, weight) pairs available at *current_wave*."""
        return [
            (r.type_id, r.weight)
            for r in self._enemies.values()
            if current_wave >= r.min_wave
        ]

    def get_random_enemy_type(self, current_wave: int) -> str:
        """Pick a weighted-random enemy type for the current wave."""
        pairs = self.get_enemy_types(current_wave)
        if not pairs:
            return "standard"
        types, weights = zip(*pairs)
        return random.choices(list(types), weights=list(weights))[0]

    def enemy_type_ids(self) -> list[str]:
        return list(self._enemies)

    # ── power-up types ──────────────────────────────────────────────────

    def register_powerup(self, type_id: str, config: dict[str, Any] | None = None,
                         factory: Callable | None = None,
                         weight: float = 1.0,
                         description: str = "") -> None:
        self._powerups[type_id] = PowerUpRegistration(
            type_id=type_id, factory=factory,
            config=config or {}, weight=weight,
            description=description,
        )

    def create_powerup(self, type_id: str, x: float, y: float) -> Any:
        """Instantiate a power-up of the given *type_id*."""
        reg = self._powerups.get(type_id)
        if reg is None:
            raise ValueError(f"Unknown power-up type '{type_id}'")
        if reg.factory is not None:
            return reg.factory(x, y, type_id)
        # Fall back to the default PowerUp constructor
        from .powerups import PowerUp
        return PowerUp(x, y, type_id)

    def get_random_powerup_type(self) -> str:
        """Pick a weighted-random power-up type."""
        pairs = [(r.type_id, r.weight) for r in self._powerups.values()]
        if not pairs:
            raise ValueError("No power-up types registered")
        types, weights = zip(*pairs)
        return random.choices(list(types), weights=list(weights))[0]

    def get_powerup_config(self, type_id: str) -> dict[str, Any]:
        reg = self._powerups.get(type_id)
        return reg.config if reg else {}

    def powerup_type_ids(self) -> list[str]:
        return list(self._powerups)

    # ── weapon types ────────────────────────────────────────────────────

    def register_weapon(self, type_id: str, fire_fn: Callable | None = None,
                        config: dict[str, Any] | None = None,
                        description: str = "") -> None:
        self._weapons[type_id] = WeaponRegistration(
            type_id=type_id, fire_fn=fire_fn,
            config=config or {}, description=description,
        )

    def fire_weapon(self, type_id: str, player: Any,
                    bullet_pool: Any, sounds: Any) -> None:
        reg = self._weapons.get(type_id)
        if reg is None:
            raise ValueError(f"Unknown weapon type '{type_id}'")
        if reg.fire_fn is not None:
            reg.fire_fn(player, bullet_pool, sounds)

    def weapon_type_ids(self) -> list[str]:
        return list(self._weapons)

    # ── bulk helpers ────────────────────────────────────────────────────

    def register_defaults(self) -> None:
        """Register all built-in enemy, power-up, and weapon types."""
        self._register_default_enemies()
        self._register_default_powerups()
        self._register_default_weapons()

    def _register_default_enemies(self) -> None:
        from .entities import Scout, StandardEnemy, Bomber, Sniper
        self.register_enemy("scout", Scout, min_wave=1, weight=1.0,
                            description="Fast zigzag, no shooting")
        self.register_enemy("standard", StandardEnemy, min_wave=1, weight=1.0,
                            description="Classic homing enemy")
        self.register_enemy("bomber", Bomber, min_wave=3, weight=0.6,
                            description="Slow heavy, 3-bullet spread")
        self.register_enemy("sniper", Sniper, min_wave=5, weight=0.4,
                            description="Stationary, aimed shots")

    def _register_default_powerups(self) -> None:
        from .powerups import PowerUpType
        self.register_powerup(PowerUpType.SPREAD_SHOT,
                              config={"color": (0, 210, 255), "duration": 8 * 60, "shape": "triangle"},
                              weight=0.3, description="Triple bullet spread")
        self.register_powerup(PowerUpType.SHIELD,
                              config={"color": (175, 55, 255), "duration": 0, "shape": "circle"},
                              weight=0.2, description="One-hit shield")
        self.register_powerup(PowerUpType.HEALTH,
                              config={"color": (50, 255, 100), "duration": 0, "shape": "square"},
                              weight=0.3, description="Restore health")
        self.register_powerup(PowerUpType.SPEED_BOOST,
                              config={"color": (255, 155, 25), "duration": 6 * 60, "shape": "diamond"},
                              weight=0.2, description="Temporary speed boost")

    def _register_default_weapons(self) -> None:
        from .entities import BulletPool
        from .audio import play
        from .constants import B_SPD, C_CYAN, P_H, POWERUP_SPREAD_ANGLE
        from .powerups import PowerUpType
        import math

        def _fire_standard(player: Any, pool: Any, sounds: Any) -> None:
            b = pool.acquire(player.x, player.y - P_H / 2, -B_SPD, C_CYAN)
            player.bullets.append(b)
            player.shots_fired += 1
            play(sounds, "shoot")

        def _fire_spread(player: Any, pool: Any, sounds: Any) -> None:
            for angle in (-POWERUP_SPREAD_ANGLE, 0, POWERUP_SPREAD_ANGLE):
                rad = math.radians(angle)
                bdx = math.sin(rad) * B_SPD
                bdy = -math.cos(rad) * B_SPD
                b = pool.acquire(player.x, player.y - P_H / 2, bdy, C_CYAN, bdx)
                player.bullets.append(b)
            player.shots_fired += 3
            play(sounds, "shoot")

        self.register_weapon("standard", _fire_standard,
                             description="Single forward shot")
        self.register_weapon("spread", _fire_spread,
                             description="Triple spread shot")

    def __repr__(self) -> str:
        return (f"<PluginRegistry enemies={len(self._enemies)} "
                f"powerups={len(self._powerups)} weapons={len(self._weapons)}>")
