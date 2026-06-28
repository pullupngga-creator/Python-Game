"""Weapon system – multiple weapon types for the player."""

from __future__ import annotations

import math
import random
from enum import Enum, auto
from typing import TYPE_CHECKING, Any

from .constants import B_SPD, C_CYAN, C_PURPLE, C_GREEN, C_ORANGE, C_PINK

if TYPE_CHECKING:
    from .entities import Bullet, BulletPool


class WeaponType(Enum):
    BASIC = auto()
    SPREAD = auto()
    PIERCING = auto()
    RAPID = auto()
    HOMING = auto()


# Color per weapon type (for HUD / bullet tinting)
WEAPON_COLORS: dict[WeaponType, tuple] = {
    WeaponType.BASIC:    C_CYAN,
    WeaponType.SPREAD:   C_GREEN,
    WeaponType.PIERCING: C_PURPLE,
    WeaponType.RAPID:    C_CYAN,
    WeaponType.HOMING:   C_ORANGE,
}


# ── Base class ────────────────────────────────────────────────────────────────

class Weapon:
    """Base weapon interface.  Subclasses override ``cooldown`` and ``fire``."""

    weapon_type: WeaponType = WeaponType.BASIC
    cooldown: int = 16  # frames between shots (matches P_SHOOT_CD)

    def fire(
        self,
        x: float,
        y: float,
        bullet_pool: "BulletPool",
        enemies: "list[Any] | None" = None,
    ) -> "list[Bullet]":
        """Fire and return the bullets created."""
        raise NotImplementedError


# ── Concrete weapons ──────────────────────────────────────────────────────────

class BasicWeapon(Weapon):
    """Single forward bullet – the default weapon."""

    weapon_type = WeaponType.BASIC
    cooldown = 16

    def fire(self, x, y, bullet_pool, enemies=None):
        b = bullet_pool.acquire(x, y, -B_SPD, C_CYAN)
        return [b]


class SpreadWeapon(Weapon):
    """5-bullet fan spanning a 40° arc."""

    weapon_type = WeaponType.SPREAD
    cooldown = 20  # slightly slower to balance DPS

    _ANGLES = [-20, -10, 0, 10, 20]

    def fire(self, x, y, bullet_pool, enemies=None):
        bullets = []
        for deg in self._ANGLES:
            rad = math.radians(deg)
            bdx = math.sin(rad) * B_SPD
            bdy = -math.cos(rad) * B_SPD
            b = bullet_pool.acquire(x, y, bdy, C_GREEN, bdx)
            bullets.append(b)
        return bullets


class PiercingWeapon(Weapon):
    """Single bullet that passes through up to 3 enemies."""

    weapon_type = WeaponType.PIERCING
    cooldown = 18

    PIERCE_COUNT = 3

    def fire(self, x, y, bullet_pool, enemies=None):
        b = bullet_pool.acquire(x, y, -B_SPD, C_PURPLE)
        # Tag bullet so collision loop knows to keep it alive
        b.piercing = True
        b.pierce_remaining = self.PIERCE_COUNT
        return [b]


class RapidFireWeapon(Weapon):
    """Single bullet with very short cooldown (4 frames vs 16 default)."""

    weapon_type = WeaponType.RAPID
    cooldown = 4

    def fire(self, x, y, bullet_pool, enemies=None):
        # Small random spread for visual interest
        jitter = random.uniform(-0.5, 0.5)
        b = bullet_pool.acquire(x, y, -B_SPD, C_CYAN, jitter)
        return [b]


class HomingWeapon(Weapon):
    """Bullet that gently steers toward the nearest enemy."""

    weapon_type = WeaponType.HOMING
    cooldown = 22  # slow rate to compensate for tracking

    def fire(self, x, y, bullet_pool, enemies=None):
        b = bullet_pool.acquire(x, y, -B_SPD * 0.85, C_ORANGE)
        b.homing = True
        # Pick nearest enemy as initial target
        target = self._nearest(x, y, enemies)
        b.homing_target = target
        return [b]

    @staticmethod
    def _nearest(x: float, y: float, enemies: "list[Any] | None"):
        if not enemies:
            return None
        best = None
        best_d2 = float("inf")
        for en in enemies:
            if not getattr(en, "alive", False) or getattr(en, "hp", 0) <= 0:
                continue
            dx = en.x - x
            dy = en.y - y
            d2 = dx * dx + dy * dy
            if d2 < best_d2:
                best_d2 = d2
                best = en
        return best


# ── Factory helper ────────────────────────────────────────────────────────────

_WEAPON_MAP: dict[WeaponType, type[Weapon]] = {
    WeaponType.BASIC:    BasicWeapon,
    WeaponType.SPREAD:   SpreadWeapon,
    WeaponType.PIERCING: PiercingWeapon,
    WeaponType.RAPID:    RapidFireWeapon,
    WeaponType.HOMING:   HomingWeapon,
}


def create_weapon(wtype: WeaponType) -> Weapon:
    """Instantiate a weapon by type."""
    cls = _WEAPON_MAP.get(wtype, BasicWeapon)
    return cls()
