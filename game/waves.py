"""Wave system and Boss class for PYKILLER."""

from __future__ import annotations

import math
import random

import pygame

from .constants import (
    B_R, B_SPD, BOSS_HP_BASE, BOSS_TARGET_Y, BOSS_W, BOSS_H,
    C_ORANGE, C_PURPLE, C_RED, C_WHITE, C_YELLOW,
    EB_SPD, E_BASE_SHOOT, E_SHOOT_DIFF_SCALE, E_W, E_H, H, HOMING_BASE,
    HOMING_DIFF_SCALE, INVINCIBILITY_FRAMES, MAX_DIFFICULTY, P_H, P_SPEED,
    P_W, W,
)
from .config import GameConfig
from .entities import Bullet, BulletPool


class Boss:
    """Large boss enemy with multi-phase HP and attack patterns."""

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        self._w = BOSS_W
        self._h = BOSS_H
        self.x: float = W / 2
        self.y: float = -self._h
        self.target_y = BOSS_TARGET_Y
        hp_base = BOSS_HP_BASE + int(difficulty * 40)
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp: int = max(1, int(hp_base * hp_mult))
        self.max_hp = self.hp
        self.phase = 1
        self.bullets: list[Bullet] = []
        self.bullet_pool = bullet_pool
        self.config = config
        self._move_timer = 0
        self._attack_timer = 0
        self._move_dir = 1
        self.color = C_RED
        self._entering = True

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def rect(self) -> pygame.Rect:
        hw = self._w // 2 - 5
        hh = self._h // 2 - 5
        return pygame.Rect(self.x - hw, self.y - hh, hw * 2, hh * 2)

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        # Entry animation
        if self._entering:
            self.y += 2
            if self.y >= self.target_y:
                self.y = self.target_y
                self._entering = False
            self._update_bullets()
            return

        # Movement: horizontal sweeps
        self._move_timer += 1
        if self._move_timer > 120:
            self._move_dir *= -1
            self._move_timer = 0
        self.x += self._move_dir * 2
        self.x = max(self._w, min(W - self._w, self.x))

        # Attack patterns based on HP phase
        hp_ratio = self.hp / self.max_hp if self.max_hp else 0.0
        self._attack_timer += 1

        if hp_ratio > 0.66:
            # Phase 1: aimed shots
            if self._attack_timer > 60:
                self._aimed_shot(px, py, sounds)
                self._attack_timer = 0
        elif hp_ratio > 0.33:
            # Phase 2: spread shots
            if self._attack_timer > 45:
                self._spread_shot(sounds)
                self._attack_timer = 0
        else:
            # Phase 3: aggressive - both patterns + faster
            if self._attack_timer > 30:
                if random.random() < 0.5:
                    self._aimed_shot(px, py, sounds)
                else:
                    self._spread_shot(sounds)
                self._attack_timer = 0

        self._update_bullets()

    def _aimed_shot(self, px: float, py: float, sounds: dict) -> None:
        """Fire an aimed shot at the player."""
        adx = px - self.x
        ady = py - self.y
        dist = math.sqrt(adx * adx + ady * ady)
        if dist > 0:
            ndx = (adx / dist) * EB_SPD
            ndy = (ady / dist) * EB_SPD
            b = self.bullet_pool.acquire(self.x, self.y + self._h / 2,
                                         ndy, C_ORANGE, ndx)
            self.bullets.append(b)

    def _spread_shot(self, sounds: dict) -> None:
        """Fire a 5-bullet spread pattern."""
        for angle_deg in (-30, -15, 0, 15, 30):
            rad = math.radians(angle_deg)
            bdx = math.sin(rad) * EB_SPD
            bdy = math.cos(rad) * EB_SPD
            b = self.bullet_pool.acquire(self.x, self.y + self._h / 2,
                                         bdy, C_PURPLE, bdx)
            self.bullets.append(b)

    def _update_bullets(self) -> None:
        alive_bullets: list[Bullet] = []
        for b in self.bullets:
            if b.alive:
                b.update()
                alive_bullets.append(b)
            else:
                self.bullet_pool.release(b)
        self.bullets = alive_bullets

    def cleanup(self) -> None:
        """Release all bullets back to the pool."""
        for b in self.bullets:
            self.bullet_pool.release(b)
        self.bullets.clear()

    def draw(self, surf: pygame.Surface) -> None:
        # Draw large boss ship
        hw, hh = self._w // 2, self._h // 2
        
        # Main body
        body = [
            (self.x, self.y - hh),
            (self.x - hw, self.y + hh // 2),
            (self.x - hw // 2, self.y + hh),
            (self.x + hw // 2, self.y + hh),
            (self.x + hw, self.y + hh // 2),
        ]
        pygame.draw.polygon(surf, self.color, body)
        pygame.draw.polygon(surf, (150, 30, 30), body, 3)

        # Core glow
        pygame.draw.circle(surf, C_YELLOW, (int(self.x), int(self.y)), 15)
        pygame.draw.circle(surf, C_WHITE, (int(self.x), int(self.y)), 8)

        # Draw bullets
        for b in self.bullets:
            b.draw(surf)


class WaveManager:
    """Manages wave progression and enemy spawning."""

    def __init__(self, config: GameConfig | None = None) -> None:
        self.config = config
        self.current_wave = 1
        self.wave_timer = 0
        self.banner_timer = 0
        self.showing_banner = False
        self.boss_incoming = False
        self._boss_spawned = False  # guard: only spawn boss once per boss wave
        self.enemies_spawned = 0
        self.enemies_to_spawn = 0
        self.spawn_interval = 60

    def start_wave(self, wave_num: int) -> None:
        """Start a new wave."""
        self.current_wave = wave_num
        self.banner_timer = 180  # 3 seconds
        self.showing_banner = True
        self.boss_incoming = (wave_num % 5 == 0)
        self._boss_spawned = False
        
        if self.boss_incoming:
            self.enemies_to_spawn = 0
        else:
            # Calculate enemies based on wave
            count_mult = self.config.difficulty.enemy_count_mult if self.config else 1.0
            base_enemies = int((5 + wave_num * 2) * count_mult)
            self.enemies_to_spawn = min(base_enemies, 30)
            self.spawn_interval = max(30, 90 - wave_num * 3)
        
        self.enemies_spawned = 0
        self.wave_timer = 0

    def update(self) -> tuple[bool, str | None]:
        """
        Update wave manager. Returns (should_spawn, enemy_type).
        Returns (False, None) if no spawn, (True, "boss") for boss spawn.
        """
        if self.showing_banner:
            self.banner_timer -= 1
            if self.banner_timer <= 0:
                self.showing_banner = False
            return False, None

        if self.boss_incoming:
            # Boss spawns once after banner ends, guarded by _boss_spawned flag
            if not self._boss_spawned:
                self._boss_spawned = True
                return True, "boss"
            return False, None

        # Regular wave spawning
        if self.enemies_spawned < self.enemies_to_spawn:
            self.wave_timer += 1
            if self.wave_timer >= self.spawn_interval:
                self.wave_timer = 0
                self.enemies_spawned += 1
                return True, self._get_enemy_type()
        
        return False, None

    def _get_enemy_type(self) -> str:
        """Get weighted random enemy type based on wave."""
        types = ["scout", "standard"]
        weights = [1.0, 1.0]
        
        if self.current_wave >= 3:
            types.append("bomber")
            weights.append(0.6)
        if self.current_wave >= 5:
            types.append("sniper")
            weights.append(0.4)
        
        return random.choices(types, weights=weights)[0]

    def is_wave_complete(self, enemies_remaining: int) -> bool:
        """Check if current wave is complete."""
        if self.boss_incoming:
            return enemies_remaining == 0
        return self.enemies_spawned >= self.enemies_to_spawn and enemies_remaining == 0

    def get_banner_text(self) -> str:
        """Get the banner text to display."""
        if self.boss_incoming:
            return "BOSS INCOMING"
        return f"WAVE {self.current_wave}"
