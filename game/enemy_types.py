"""Additional enemy types: Swarm, Stealth, ShieldBearer."""

from __future__ import annotations

import math
import random

import pygame

from .constants import (
    B_SPD, EB_SPD, E_BASE_SHOOT, E_SHOOT_DIFF_SCALE,
    HOMING_BASE, HOMING_DIFF_SCALE, H, W,
    C_GREEN, C_RED, C_PURPLE, C_CYAN, C_ORANGE, C_WHITE,
    SWARM_W, SWARM_H, SWARM_SPEED_MULT, SWARM_GROUP_SIZE,
    STEALTH_W, STEALTH_H, STEALTH_CYCLE_FRAMES,
    SHIELD_W, SHIELD_H, SHIELD_HP_BASE, SHIELD_ARC_DEG,
)
from .entities import Enemy, BulletPool
from .config import GameConfig


# ── SwarmEnemy ────────────────────────────────────────────────────────────────

class SwarmEnemy(Enemy):
    """Small fast enemy that spawns in groups and moves in sine-wave formations."""

    enemy_type = "swarm"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = SWARM_W
        self._h = SWARM_H
        self.color = C_GREEN
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * SWARM_SPEED_MULT * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int(1 * hp_mult))
        self._zigzag_phase = random.uniform(0, 2 * math.pi)
        self._formation_offset = random.uniform(-1, 1)  # horizontal spread

    @property
    def alive(self) -> bool:
        return self.y < H + self._h and self.hp > 0

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055
        self._zigzag_phase += 0.18  # faster sine than scout

        # Tight sine-wave with formation offset
        self.x += math.sin(self._zigzag_phase) * 2.5 + self._formation_offset * 0.4
        self.x = max(self._w, min(W - self._w, self.x))
        # Swarm enemies do NOT shoot
        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        from .rendering import _draw_swarm
        bob = math.sin(self.bob_t) * 2.5
        _draw_swarm(surf, int(self.x), int(self.y), bob)
        for b in self.bullets:
            b.draw(surf)


# ── StealthEnemy ──────────────────────────────────────────────────────────────

class StealthEnemy(Enemy):
    """Enemy that blinks visible/invisible on a ~2 second cycle.

    Invisible enemies are drawn at low alpha and cannot be damaged.
    """

    enemy_type = "stealth"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = STEALTH_W
        self._h = STEALTH_H
        self.color = C_CYAN
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * 0.9 * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int(2 * hp_mult))
        # Visibility cycle: 0..STEALTH_CYCLE_FRAMES*2-1
        self._cycle_pos = random.randint(0, STEALTH_CYCLE_FRAMES * 2 - 1)
        self._shoot_timer = random.randint(0, 90)

    @property
    def is_visible(self) -> bool:
        """True during the visible half of the cycle."""
        return self._cycle_pos < STEALTH_CYCLE_FRAMES

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055
        self._cycle_pos = (self._cycle_pos + 1) % (STEALTH_CYCLE_FRAMES * 2)

        # Gentle homing (less aggressive)
        self.x += (px - self.x) * HOMING_BASE * 0.6
        self.x = max(self._w, min(W - self._w, self.x))

        # Shoots only when visible
        if self.is_visible:
            shoot_mult = self.config.difficulty.enemy_shoot_mult if self.config else 1.0
            self._shoot_timer -= 1
            if self._shoot_timer <= 0 and self.y > 0:
                from .audio import play
                b = self.bullet_pool.acquire(self.x, self.y + self._h / 2, EB_SPD, C_CYAN)
                self.bullets.append(b)
                play(sounds, "eshoot")
                self._shoot_timer = 90

        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        from .rendering import _draw_stealth
        bob = math.sin(self.bob_t) * 2.5
        alpha = 255 if self.is_visible else 40
        _draw_stealth(surf, int(self.x), int(self.y), bob, alpha)
        for b in self.bullets:
            b.draw(surf)


# ── ShieldBearer ──────────────────────────────────────────────────────────────

class ShieldBearer(Enemy):
    """Heavy enemy with a front-facing shield arc.

    Bullets hitting within SHIELD_ARC_DEG of the front (direction of travel,
    i.e. below the enemy) are blocked.  Vulnerable from behind.
    """

    enemy_type = "shieldbearer"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = SHIELD_W
        self._h = SHIELD_H
        self.color = C_PURPLE
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * 0.65 * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int(SHIELD_HP_BASE * hp_mult))
        self._shoot_timer = random.randint(0, 100)
        self._shield_arc_rad = math.radians(SHIELD_ARC_DEG / 2)

    def shield_blocks(self, bullet) -> bool:
        """Return True if this enemy's shield blocks the given bullet.

        The shield covers the front (direction of travel = +Y).
        We compare the bullet's approach angle to the enemy's forward vector.
        """
        bdx = bullet.x - self.x
        bdy = bullet.y - self.y
        if bdx == 0 and bdy == 0:
            return True
        angle = math.atan2(bdy, bdx)
        # Forward direction is +Y (downward) = pi/2
        forward_angle = math.pi / 2
        diff = abs(angle - forward_angle)
        if diff > math.pi:
            diff = 2 * math.pi - diff
        return diff <= self._shield_arc_rad

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055

        # Slow homing
        self.x += (px - self.x) * HOMING_BASE * 0.5
        self.x = max(self._w, min(W - self._w, self.x))

        # Shoots 3-bullet volley
        self._shoot_timer -= 1
        if self._shoot_timer <= 0 and self.y > 0:
            from .audio import play
            for angle_deg in (-25, 0, 25):
                rad = math.radians(angle_deg)
                bdx = math.sin(rad) * EB_SPD
                bdy = math.cos(rad) * EB_SPD
                b = self.bullet_pool.acquire(self.x, self.y + self._h / 2,
                                             bdy, C_PURPLE, bdx)
                self.bullets.append(b)
            play(sounds, "eshoot")
            self._shoot_timer = 100

        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        from .rendering import _draw_shieldbearer
        bob = math.sin(self.bob_t) * 2.5
        _draw_shieldbearer(surf, int(self.x), int(self.y), bob)
        for b in self.bullets:
            b.draw(surf)


# ── Swarm spawn helper ────────────────────────────────────────────────────────

def spawn_swarm(difficulty: float, bullet_pool: BulletPool,
                config: GameConfig | None = None) -> list[SwarmEnemy]:
    """Create a group of SwarmEnemy instances with formation offsets."""
    group = []
    for i in range(SWARM_GROUP_SIZE):
        e = SwarmEnemy(difficulty, bullet_pool, config)
        e._formation_offset = (i - SWARM_GROUP_SIZE / 2) * 0.5
        # Spread horizontally
        e.x = random.uniform(SWARM_W * 2, W - SWARM_W * 2)
        e.y = float(-SWARM_H - i * 20)  # stagger vertically
        group.append(e)
    return group
