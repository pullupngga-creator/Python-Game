"""Entity classes for PYKILLER: Star, Particle, Bullet, Player, Enemy, and helpers."""

from __future__ import annotations

import math
import random

import pygame

from .audio import play
from .constants import (
    B_R, B_SPD, C_CYAN, C_GREEN, C_ORANGE, C_RED, C_WHITE, C_PURPLE,
    DIAGONAL_FACTOR,
    E_BASE_SHOOT, E_SHOOT_DIFF_SCALE, E_W, E_H, EB_SPD,
    ENTITY_BOUNDARY_MARGIN, ENEMY_KILL_SCORE_BASE, ENEMY_PALETTES, H, HOMING_BASE, HOMING_DIFF_SCALE,
    INVINCIBILITY_FRAMES, MAX_PARTICLES, N_STARS, P_H, P_HP_MAX, P_SHOOT_CD,
    P_SPEED, P_START_Y, P_W, PARTICLE_FRICTION, PARTICLE_GRAVITY, PART_LIFE, W,
    SCOUT_W, SCOUT_H, SCOUT_SPEED_MULT,
    BOMBER_W, BOMBER_H, BOMBER_SHOOT_INTERVAL, BOMBER_HP_BASE,
    SNIPER_W, SNIPER_H, SNIPER_SHOOT_INTERVAL, SNIPER_STOP_Y,
    POWERUP_HEALTH_RESTORE, POWERUP_SPEED_MULT, POWERUP_SPREAD_ANGLE,
)
from .config import GameConfig
from .powerups import PowerUpType
from .rendering import _draw_enemy, _draw_player, _draw_scout, _draw_bomber, _draw_sniper


# ── Starfield ──────────────────────────────────────────────────────────────────
class Star:
    __slots__ = ("x", "y", "speed", "size", "bright", "layer")

    def __init__(self, rand_y: bool = True, layer: int = 1) -> None:
        self.layer = layer
        self.reset(random.uniform(0, H) if rand_y else 0.0)

    def reset(self, y: float = 0.0) -> None:
        self.x = random.uniform(0, W)
        self.y = y
        # Layer-based speed: 1=far/slow, 2=mid, 3=near/fast
        if self.layer == 1:
            self.speed = random.uniform(0.3, 0.8)
            self.size = 1
            self.bright = int(55 + self.speed * 40)
        elif self.layer == 2:
            self.speed = random.uniform(1.0, 1.8)
            self.size = 2
            self.bright = int(80 + self.speed * 50)
        else:  # layer 3
            self.speed = random.uniform(2.0, 3.5)
            self.size = 3
            self.bright = int(120 + self.speed * 40)

    def update(self) -> None:
        self.y += self.speed
        if self.y > H:
            self.reset()

    def draw(self, surf: pygame.Surface) -> None:
        c = (min(255, self.bright), min(255, self.bright), min(255, self.bright + 30))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), self.size)


# ── Nebulae ───────────────────────────────────────────────────────────────────
class Nebula:
    """Large semi-transparent colored circles for depth effect."""
    
    __slots__ = ("x", "y", "radius", "color", "dx", "dy")
    
    # Nebula color palette (purple/blue/pink)
    NEBULA_COLORS = [
        (100, 50, 150),
        (80, 80, 180),
        (150, 50, 120),
        (60, 60, 160),
        (120, 70, 140),
    ]
    
    def __init__(self) -> None:
        self.x = random.uniform(0, W)
        self.y = random.uniform(0, H)
        self.radius = random.uniform(40, 100)
        self.color = random.choice(self.NEBULA_COLORS)
        self.dx = random.uniform(-0.2, 0.2)
        self.dy = random.uniform(0.1, 0.4)
    
    def update(self) -> None:
        self.x += self.dx
        self.y += self.dy
        
        # Wrap around screen
        if self.x < -self.radius:
            self.x = W + self.radius
        elif self.x > W + self.radius:
            self.x = -self.radius
        if self.y > H + self.radius:
            self.y = -self.radius
    
    def draw(self, surf: pygame.Surface) -> None:
        # Draw with additive blending for glow effect
        s = pygame.Surface((int(self.radius * 2), int(self.radius * 2)), pygame.SRCALPHA)
        r, g, b = self.color
        pygame.draw.circle(s, (r, g, b, 30), (int(self.radius), int(self.radius)), int(self.radius))
        pygame.draw.circle(s, (r, g, b, 20), (int(self.radius), int(self.radius)), int(self.radius * 0.7))
        surf.blit(s, (self.x - self.radius, self.y - self.radius), special_flags=pygame.BLEND_ADD)


# ── Shockwave ─────────────────────────────────────────────────────────────────
class Shockwave:
    """Expanding circle outline that fades over time."""
    
    __slots__ = ("x", "y", "radius", "color", "life", "max_life")
    
    def __init__(self, x: float, y: float, color: tuple) -> None:
        self.x = x
        self.y = y
        self.radius = 5
        self.color = color
        self.life = 15
        self.max_life = 15
    
    @property
    def alive(self) -> bool:
        return self.life > 0
    
    def update(self) -> None:
        self.life -= 1
        self.radius += 3
    
    def draw(self, surf: pygame.Surface) -> None:
        alpha = int(255 * (self.life / self.max_life))
        if alpha > 0:
            s = pygame.Surface((int(self.radius * 2), int(self.radius * 2)), pygame.SRCALPHA)
            r, g, b = self.color
            pygame.draw.circle(s, (r, g, b, alpha), (int(self.radius), int(self.radius)), int(self.radius), 2)
            surf.blit(s, (self.x - self.radius, self.y - self.radius))


# ── Particle ───────────────────────────────────────────────────────────────────
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "active")

    def __init__(self, x: float = 0.0, y: float = 0.0, color: tuple = (0, 0, 0),
                 active: bool = True) -> None:
        self.active = active
        if active:
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(1.0, 5.5)
            self.x = x; self.y = y
            self.vx = math.cos(ang) * spd
            self.vy = math.sin(ang) * spd
            self.life = self.max_life = PART_LIFE
            self.color = color
        else:
            self.x = 0.0; self.y = 0.0
            self.vx = 0.0; self.vy = 0.0
            self.life = 0; self.max_life = PART_LIFE
            self.color = (0, 0, 0)

    @property
    def alive(self) -> bool:
        return self.active and self.life > 0

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.vy += PARTICLE_GRAVITY
        self.vx *= PARTICLE_FRICTION
        self.life -= 1

    def draw(self, surf: pygame.Surface) -> None:
        a = self.life / self.max_life
        c = tuple(int(ch * a) for ch in self.color)
        sz = max(1, int(a * 4))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), sz)


# ── Bullet ─────────────────────────────────────────────────────────────────────
class Bullet:
    def __init__(self, x: float = 0.0, y: float = 0.0, dy: float = 0.0,
                 color: tuple = (0, 0, 0), dx: float = 0.0,
                 active: bool = True) -> None:
        self.x = x; self.y = float(y)
        self.dx = dx; self.dy = dy
        self.color = color
        self.active = active
        self.trail: list[tuple[float, float]] = []  # bullet trail positions

    @property
    def alive(self) -> bool:
        m = ENTITY_BOUNDARY_MARGIN
        return self.active and -m < self.x < W + m and -m < self.y < H + m

    def update(self) -> None:
        self.trail.append((self.x, self.y))
        if len(self.trail) > 4:
            self.trail.pop(0)
        self.x += self.dx
        self.y += self.dy

    def rect(self) -> pygame.Rect:
        r = B_R + 2
        return pygame.Rect(self.x - r, self.y - r, r * 2, r * 2)

    def draw(self, surf: pygame.Surface) -> None:
        # Draw trail
        if len(self.trail) > 1:
            for i in range(len(self.trail) - 1):
                alpha = int(255 * (i / len(self.trail)) * 0.5)
                start = self.trail[i]
                end = self.trail[i + 1]
                pygame.draw.line(surf, (*self.color, alpha), start, end, 2)
        
        glow = tuple(min(255, c + 70) for c in self.color)
        pygame.draw.circle(surf, glow, (int(self.x), int(self.y)), B_R + 2)
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), B_R)
        pygame.draw.circle(surf, C_WHITE, (int(self.x), int(self.y)), max(1, B_R - 2))


# ── Object Pools ───────────────────────────────────────────────────────────────
class BulletPool:
    """Pre-allocated pool of Bullet objects to avoid per-frame allocation."""

    def __init__(self, size: int = 200) -> None:
        self._pool: list[Bullet] = [Bullet(active=False) for _ in range(size)]

    def acquire(self, x: float, y: float, dy: float, color: tuple,
                dx: float = 0.0) -> Bullet:
        """Activate and configure a pooled bullet. Falls back to new if exhausted."""
        for b in self._pool:
            if not b.active:
                b.x = x; b.y = float(y)
                b.dx = dx; b.dy = dy
                b.color = color
                b.active = True
                return b
        return Bullet(x, y, dy, color, dx)

    def release(self, bullet: Bullet) -> None:
        """Deactivate a bullet, returning it to the pool."""
        bullet.active = False


class ParticlePool:
    """Pre-allocated pool of Particle objects to avoid per-frame allocation."""

    def __init__(self, size: int = 400) -> None:
        self._pool: list[Particle] = [Particle(active=False) for _ in range(size)]

    def acquire(self, x: float, y: float, color: tuple) -> Particle:
        """Activate and configure a pooled particle. Falls back to new if exhausted."""
        for p in self._pool:
            if not p.active:
                ang = random.uniform(0, 2 * math.pi)
                spd = random.uniform(1.0, 5.5)
                p.x = x; p.y = y
                p.vx = math.cos(ang) * spd
                p.vy = math.sin(ang) * spd
                p.life = p.max_life = PART_LIFE
                p.color = color
                p.active = True
                return p
        return Particle(x, y, color)

    def release(self, particle: Particle) -> None:
        """Deactivate a particle, returning it to the pool."""
        particle.active = False

    def explode(self, parts: list[Particle], x: float, y: float,
                color: tuple, n: int = 24) -> None:
        """Spawn an explosion using pooled particles."""
        for _ in range(n):
            parts.append(self.acquire(x, y, color))
        for _ in range(n // 3):
            parts.append(self.acquire(x, y, C_WHITE))
        if len(parts) > MAX_PARTICLES:
            excess = parts[:-MAX_PARTICLES]
            for p in excess:
                self.release(p)
            del parts[:-MAX_PARTICLES]


# ── Player entity ──────────────────────────────────────────────────────────────
class Player:
    def __init__(self, bullet_pool: BulletPool, config: GameConfig | None = None) -> None:
        self.config = config
        cfg = config or GameConfig()
        self.x: float = W / 2
        self.y: float = P_START_Y
        self.hp: int = cfg.effective_player_hp
        self.max_hp: int = cfg.effective_player_hp
        self.shoot_cd: int = 0
        self.invincible: int = 0
        self.thrust: float = 0.0
        self.bullets: list[Bullet] = []
        self.bullet_pool = bullet_pool
        self.active_powerups: dict[str, int] = {}  # type -> remaining frames
        self.has_shield: bool = False
        self.trail: list[tuple[float, float]] = []  # engine trail positions
        self.shots_fired: int = 0  # statistics tracking
        self.god_mode: bool = False  # debug toggle

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def rect(self) -> pygame.Rect:
        hw, hh = P_W // 2 - 4, P_H // 2 - 4
        return pygame.Rect(self.x - hw, self.y - hh, hw * 2, hh * 2)

    def update(self, keys, sounds: dict) -> None:
        dx = dy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]: dx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]: dx += 1
        if keys[pygame.K_UP] or keys[pygame.K_w]: dy -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]: dy += 1

        if dx and dy:
            dx *= DIAGONAL_FACTOR; dy *= DIAGONAL_FACTOR

        # Apply speed boost if active
        speed_mult = POWERUP_SPEED_MULT if PowerUpType.SPEED_BOOST in self.active_powerups else 1.0
        self.x = max(P_W / 2, min(W - P_W / 2, self.x + dx * P_SPEED * speed_mult))
        self.y = max(P_H / 2, min(H - P_H / 2, self.y + dy * P_SPEED * speed_mult))

        # Update engine trail (only when moving)
        if dx != 0 or dy != 0:
            self.trail.append((self.x, self.y))
            if len(self.trail) > 6:
                self.trail.pop(0)

        # thrust animation
        target = 0.85 if dy < 0 else (0.35 if dy > 0 else 0.18)
        self.thrust += (target - self.thrust) * 0.2

        # Update power-up timers
        expired = []
        for ptype, frames in self.active_powerups.items():
            self.active_powerups[ptype] = frames - 1
            if self.active_powerups[ptype] <= 0:
                expired.append(ptype)
        for ptype in expired:
            del self.active_powerups[ptype]

        # shooting
        if self.shoot_cd > 0:
            self.shoot_cd -= 1
        if keys[pygame.K_SPACE] and self.shoot_cd == 0:
            if PowerUpType.SPREAD_SHOT in self.active_powerups:
                # Triple bullet spread
                for angle in (-POWERUP_SPREAD_ANGLE, 0, POWERUP_SPREAD_ANGLE):
                    rad = math.radians(angle)
                    bdx = math.sin(rad) * B_SPD
                    bdy = -math.cos(rad) * B_SPD
                    b = self.bullet_pool.acquire(self.x, self.y - P_H / 2, bdy, C_CYAN, bdx)
                    self.bullets.append(b)
                self.shots_fired += 3
            else:
                # Single bullet
                b = self.bullet_pool.acquire(self.x, self.y - P_H / 2, -B_SPD, C_CYAN)
                self.bullets.append(b)
                self.shots_fired += 1
            self.shoot_cd = P_SHOOT_CD
            play(sounds, "shoot")

        if self.invincible > 0:
            self.invincible -= 1

        alive_bullets: list[Bullet] = []
        for b in self.bullets:
            if b.alive:
                b.update()
                alive_bullets.append(b)
            else:
                self.bullet_pool.release(b)
        self.bullets = alive_bullets

    def hit(self, dmg: int, sounds: dict) -> None:
        if self.god_mode:
            return
        if self.invincible > 0:
            return
        if self.has_shield:
            self.has_shield = False
            self.invincible = INVINCIBILITY_FRAMES
            play(sounds, "hurt")
            return
        self.hp = max(0, self.hp - dmg)
        self.invincible = INVINCIBILITY_FRAMES
        play(sounds, "hurt")

    def draw(self, surf: pygame.Surface) -> None:
        if self.invincible > 0 and (self.invincible // 4) % 2:
            return
        
        # Draw engine trail
        for i, (tx, ty) in enumerate(self.trail):
            alpha = int(255 * (i / len(self.trail)) * 0.3)
            size = int(8 * (i / len(self.trail)))
            if size > 0:
                s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
                pygame.draw.circle(s, (0, 210, 255, alpha), (size, size), size)
                surf.blit(s, (tx - size, ty - size))
        
        _draw_player(surf, int(self.x), int(self.y), self.thrust)
        for b in self.bullets:
            b.draw(surf)
        # Draw shield if active
        if self.has_shield:
            pygame.draw.circle(surf, C_PURPLE, (int(self.x), int(self.y)), 35, 3)
            # Inner glow
            s = pygame.Surface((70, 70), pygame.SRCALPHA)
            pygame.draw.circle(s, (175, 55, 255, 50), (35, 35), 32)
            surf.blit(s, (self.x - 35, self.y - 35))


# ── Enemy entities ─────────────────────────────────────────────────────────────
class Enemy:
    """Base class for all enemy types."""

    enemy_type: str = "standard"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        self._w = E_W
        self._h = E_H
        self.config = config
        self.x: float = random.uniform(self._w, W - self._w)
        self.y: float = float(-self._h)
        self.color = random.choice(ENEMY_PALETTES)
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        base = 1.1 + difficulty * 0.22
        self.speed = random.uniform(base, base + 1.1) * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp: int = max(1, int(1 * hp_mult))
        self.bob_t = random.uniform(0, 2 * math.pi)
        self.bullets: list[Bullet] = []
        self.bullet_pool = bullet_pool

    @property
    def alive(self) -> bool:
        return self.y < H + self._h and self.hp > 0

    def rect(self) -> pygame.Rect:
        hw = self._w // 2 - 3
        hh = self._h // 2 - 3
        return pygame.Rect(self.x - hw, self.y - hh, hw * 2, hh * 2)

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055

        # gentle homing
        self.x += (px - self.x) * HOMING_BASE * (1 + difficulty * HOMING_DIFF_SCALE)
        self.x = max(self._w, min(W - self._w, self.x))

        # random shooting
        shoot_mult = self.config.difficulty.enemy_shoot_mult if self.config else 1.0
        if random.random() < E_BASE_SHOOT * (1 + difficulty * E_SHOOT_DIFF_SCALE) * shoot_mult:
            b = self.bullet_pool.acquire(self.x, self.y + self._h / 2, EB_SPD, C_RED)
            self.bullets.append(b)
            play(sounds, "eshoot")

        self._update_bullets()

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
        """Release all bullets back to the pool (call before discarding enemy)."""
        for b in self.bullets:
            self.bullet_pool.release(b)
        self.bullets.clear()

    def draw(self, surf: pygame.Surface) -> None:
        bob = math.sin(self.bob_t) * 2.5
        _draw_enemy(surf, int(self.x), int(self.y), self.color, bob)
        for b in self.bullets:
            b.draw(surf)


class Scout(Enemy):
    """Fast zigzag enemy – no shooting, low HP."""

    enemy_type = "scout"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = SCOUT_W
        self._h = SCOUT_H
        self.color = C_GREEN
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * SCOUT_SPEED_MULT * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int(1 * hp_mult))
        self._zigzag_phase = random.uniform(0, 2 * math.pi)

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055
        self._zigzag_phase += 0.12

        # zigzag: sine wave on x
        self.x += math.sin(self._zigzag_phase) * 3.0
        self.x = max(self._w, min(W - self._w, self.x))

        # no shooting for scouts
        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        bob = math.sin(self.bob_t) * 2.5
        _draw_scout(surf, int(self.x), int(self.y), bob)
        for b in self.bullets:
            b.draw(surf)


class StandardEnemy(Enemy):
    """Classic enemy – gentle homing, occasional shots."""

    enemy_type = "standard"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        base_hp = 1 if difficulty < 3 else (2 if difficulty < 7 else 3)
        self.hp = max(1, int(base_hp * hp_mult))


class Bomber(Enemy):
    """Slow heavy enemy – fires 3-bullet spread."""

    enemy_type = "bomber"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = BOMBER_W
        self._h = BOMBER_H
        self.color = C_PURPLE
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * 0.6 * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int((BOMBER_HP_BASE + (1 if difficulty >= 7 else 0)) * hp_mult))
        self._shoot_timer = random.randint(0, BOMBER_SHOOT_INTERVAL)

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        self.y += self.speed
        self.bob_t += 0.055

        # gentle homing (slower than standard)
        self.x += (px - self.x) * HOMING_BASE * (1 + difficulty * HOMING_DIFF_SCALE) * 0.5
        self.x = max(self._w, min(W - self._w, self.x))

        # 3-bullet spread on interval
        self._shoot_timer -= 1
        if self._shoot_timer <= 0 and self.y > 0:
            for angle_deg in (-20, 0, 20):
                rad = math.radians(angle_deg)
                bdx = math.sin(rad) * EB_SPD
                bdy = math.cos(rad) * EB_SPD
                b = self.bullet_pool.acquire(self.x, self.y + self._h / 2,
                                             bdy, C_PURPLE, bdx)
                self.bullets.append(b)
            play(sounds, "eshoot")
            self._shoot_timer = BOMBER_SHOOT_INTERVAL

        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        bob = math.sin(self.bob_t) * 2.5
        _draw_bomber(surf, int(self.x), int(self.y), bob)
        for b in self.bullets:
            b.draw(surf)


class Sniper(Enemy):
    """Stationary enemy – moves to y≈150 then fires aimed shots at player."""

    enemy_type = "sniper"

    def __init__(self, difficulty: float, bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> None:
        super().__init__(difficulty, bullet_pool, config)
        self._w = SNIPER_W
        self._h = SNIPER_H
        self.color = C_RED
        base = 1.1 + difficulty * 0.22
        spd_mult = config.difficulty.enemy_speed_mult if config else 1.0
        self.speed = random.uniform(base, base + 1.1) * 0.3 * spd_mult
        hp_mult = config.difficulty.enemy_hp_mult if config else 1.0
        self.hp = max(1, int(2 * hp_mult))
        self._shoot_timer = random.randint(0, SNIPER_SHOOT_INTERVAL)
        self._stopped = False

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def update(self, px: float, py: float, difficulty: float, sounds: dict) -> None:
        if not self._stopped:
            self.y += self.speed
            if self.y >= SNIPER_STOP_Y:
                self.y = SNIPER_STOP_Y
                self._stopped = True

        self.bob_t += 0.055

        # slight horizontal drift toward player
        self.x += (px - self.x) * 0.01
        self.x = max(self._w, min(W - self._w, self.x))

        # aimed shooting on interval
        self._shoot_timer -= 1
        if self._shoot_timer <= 0 and self._stopped:
            adx = px - self.x
            ady = py - self.y
            dist = math.sqrt(adx * adx + ady * ady)
            if dist > 0:
                ndx = (adx / dist) * EB_SPD
                ndy = (ady / dist) * EB_SPD
                b = self.bullet_pool.acquire(self.x, self.y + self._h / 2,
                                             ndy, C_ORANGE, ndx)
                self.bullets.append(b)
                play(sounds, "eshoot")
            self._shoot_timer = SNIPER_SHOOT_INTERVAL

        self._update_bullets()

    def draw(self, surf: pygame.Surface) -> None:
        bob = math.sin(self.bob_t) * 2.5
        _draw_sniper(surf, int(self.x), int(self.y), bob)
        for b in self.bullets:
            b.draw(surf)


# ── Helpers ────────────────────────────────────────────────────────────────────
class ScreenShake:
    def __init__(self) -> None:
        self.frames = 0; self.intensity = 0

    def trigger(self, intensity: int = 8, frames: int = 14) -> None:
        self.frames = frames; self.intensity = intensity

    def offset(self) -> tuple[int, int]:
        if self.frames <= 0:
            return (0, 0)
        self.frames -= 1
        s = self.intensity * (self.frames / 14)
        return (int(random.uniform(-s, s)), int(random.uniform(-s, s)))


class SpawnCtrl:
    def __init__(self) -> None:
        self.timer = 0

    def tick(self, difficulty: float) -> str | None:
        """Return enemy type to spawn, or None if not time yet."""
        interval = max(22, int(95 - difficulty * 6))
        self.timer += 1
        if self.timer >= interval:
            self.timer = 0
            types: list[str] = ["scout", "standard"]
            weights: list[float] = [1.0, 1.0]
            if difficulty >= 3:
                types.append("bomber")
                weights.append(0.6)
            if difficulty >= 5:
                types.append("sniper")
                weights.append(0.4)
            return random.choices(types, weights=weights)[0]
        return None


_ENEMY_FACTORY: dict[str, type[Enemy]] = {
    "scout": Scout,
    "standard": StandardEnemy,
    "bomber": Bomber,
    "sniper": Sniper,
}


def create_enemy(enemy_type: str, difficulty: float,
                 bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> Enemy:
    """Factory function to create an enemy of the given type."""
    cls = _ENEMY_FACTORY.get(enemy_type, StandardEnemy)
    return cls(difficulty, bullet_pool, config)
