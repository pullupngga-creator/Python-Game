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
from .rendering import _draw_enemy, _draw_player, _draw_scout, _draw_bomber, _draw_sniper, surface_cache


# ── Starfield ──────────────────────────────────────────────────────────────────
# Pre-rendered star dot surfaces cached per (size, brightness) pair.
_STAR_DOT_CACHE: dict[tuple[int, int], pygame.Surface] = {}


def _get_star_dot(size: int, bright: int) -> pygame.Surface:
    """Return a cached star dot surface."""
    key = (size, bright)
    surf = _STAR_DOT_CACHE.get(key)
    if surf is None:
        c = (min(255, bright), min(255, bright), min(255, bright + 30))
        d = size * 2 + 1
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        pygame.draw.circle(surf, c, (size, size), size)
        _STAR_DOT_CACHE[key] = surf
    return surf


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


def draw_star_layer(surf: pygame.Surface, stars: list[Star], layer: int) -> None:
    """Batch-draw all stars of a given layer using cached dot surfaces."""
    for s in stars:
        if s.layer == layer:
            dot = _get_star_dot(s.size, s.bright)
            surf.blit(dot, (int(s.x) - s.size, int(s.y) - s.size))


# ── Nebulae ───────────────────────────────────────────────────────────────────
class Nebula:
    """Large semi-transparent colored circles for depth effect."""
    
    __slots__ = ("x", "y", "radius", "color", "dx", "dy", "_cached_surf")
    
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
        # Pre-render nebula surface once
        self._cached_surf = self._build_surface(self.radius, self.color)

    @staticmethod
    def _build_surface(radius: float, color: tuple) -> pygame.Surface:
        """Build a cached nebula surface."""
        r_int = int(radius)
        s = pygame.Surface((r_int * 2, r_int * 2), pygame.SRCALPHA)
        r, g, b = color
        pygame.draw.circle(s, (r, g, b, 30), (r_int, r_int), r_int)
        pygame.draw.circle(s, (r, g, b, 20), (r_int, r_int), int(r_int * 0.7))
        return s
    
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
        # Blit from pre-rendered cache instead of creating surface each frame
        surf.blit(
            self._cached_surf,
            (int(self.x - self.radius), int(self.y - self.radius)),
            special_flags=pygame.BLEND_ADD,
        )


# ── Shockwave ─────────────────────────────────────────────────────────────────
# Pre-render a unit shockwave ring that gets scaled at draw time.
_SHOCKWAVE_BASE_SIZE = 128

def _build_shockwave_base() -> pygame.Surface:
    """Build a base shockwave ring surface for scaling."""
    size = _SHOCKWAVE_BASE_SIZE
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    pygame.draw.circle(surf, (255, 255, 255, 255), (center, center), center - 1, 3)
    return surf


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
            # Use cached base surface and scale, instead of creating new surface each frame
            base = surface_cache.get_or_create("shockwave_base", _build_shockwave_base)
            target_size = int(self.radius * 2)
            if target_size > 2:
                scaled = pygame.transform.scale(base, (target_size, target_size))
                scaled.set_alpha(alpha)
                # Tint with color
                tint = pygame.Surface((target_size, target_size), pygame.SRCALPHA)
                r, g, b = self.color
                tint.fill((r, g, b, 0))
                scaled.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                surf.blit(scaled, (int(self.x - self.radius), int(self.y - self.radius)))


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


# ── Pre-rendered particle dot surfaces (keyed by (r,g,b,size)) ─────────────────
_PARTICLE_DOT_CACHE: dict[tuple[int, int, int, int], pygame.Surface] = {}


def _get_particle_dot(r: int, g: int, b: int, size: int) -> pygame.Surface:
    """Return a cached filled-circle surface for a particle."""
    key = (r, g, b, size)
    surf = _PARTICLE_DOT_CACHE.get(key)
    if surf is None:
        # Keep cache bounded
        if len(_PARTICLE_DOT_CACHE) > 512:
            _PARTICLE_DOT_CACHE.clear()
        d = size * 2 + 1
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        pygame.draw.circle(surf, (r, g, b, 255), (size, size), size)
        _PARTICLE_DOT_CACHE[key] = surf
    return surf


# ── Damage Numbers ─────────────────────────────────────────────────────────────

class DamageNumber:
    """Floating score text that pops outward from a hit point.

    Velocity is initialised from the bullet's direction so the number
    flies away from the impact rather than always floating upward.
    Velocity decays by 0.88× each frame so the pop is snappy and the
    drift short-lived.  Alpha fades linearly from full to zero over
    ``max_life`` frames.
    """

    __slots__ = ("text", "x", "y", "vx", "vy", "color", "life", "max_life")

    #: Velocity decay factor applied every frame.
    _DECAY: float = 0.88
    #: Initial speed in pixels-per-frame.
    _SPEED: float = 3.8

    def __init__(
        self,
        text: str,
        x: float,
        y: float,
        bullet_dx: float,
        bullet_dy: float,
        color: tuple,
        life: int = 42,
    ) -> None:
        self.text = text
        self.x = x
        self.y = y
        self.color = color
        self.life = life
        self.max_life = life

        # Derive outward direction from the bullet's velocity vector.
        # Normalise, then scale to _SPEED.
        mag = math.sqrt(bullet_dx * bullet_dx + bullet_dy * bullet_dy)
        if mag < 0.001:
            # Fallback: float straight up when direction is unknown.
            self.vx = 0.0
            self.vy = -self._SPEED
        else:
            self.vx = (bullet_dx / mag) * self._SPEED
            self.vy = (bullet_dy / mag) * self._SPEED

    @property
    def alive(self) -> bool:
        return self.life > 0

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.vx *= self._DECAY
        self.vy *= self._DECAY
        self.life -= 1


# Pre-keyed font surface cache for damage number text
_DMG_TEXT_CACHE: dict[tuple[str, tuple, int], pygame.Surface] = {}


def _get_dmg_surf(
    text: str,
    color: tuple,
    alpha: int,
    font: pygame.font.Font,
) -> pygame.Surface:
    """Return a cached (or freshly rendered) damage-number text surface."""
    # Round alpha to 8-step buckets to limit cache churn.
    alpha_bucket = (alpha // 8) * 8
    key = (text, color, alpha_bucket)
    surf = _DMG_TEXT_CACHE.get(key)
    if surf is None:
        if len(_DMG_TEXT_CACHE) > 256:
            _DMG_TEXT_CACHE.clear()
        r, g, b = color[0], color[1], color[2]
        fade_r = int(r * alpha_bucket / 255)
        fade_g = int(g * alpha_bucket / 255)
        fade_b = int(b * alpha_bucket / 255)
        surf = font.render(text, True, (fade_r, fade_g, fade_b))
        _DMG_TEXT_CACHE[key] = surf
    return surf


def draw_damage_numbers(
    surf: pygame.Surface,
    numbers: list[DamageNumber],
    font: pygame.font.Font,
) -> None:
    """Batch-draw all live damage numbers onto *surf*."""
    for dn in numbers:
        alpha = int(255 * (dn.life / dn.max_life))
        if alpha <= 0:
            continue
        text_surf = _get_dmg_surf(dn.text, dn.color, alpha, font)
        surf.blit(
            text_surf,
            (int(dn.x) - text_surf.get_width() // 2,
             int(dn.y) - text_surf.get_height() // 2),
        )


def draw_particles_batch(surf: pygame.Surface, particles: list[Particle]) -> None:
    """Batch-draw particles using cached dot surfaces instead of per-particle draw.circle."""
    for p in particles:
        a = p.life / p.max_life
        r = int(p.color[0] * a)
        g = int(p.color[1] * a)
        b = int(p.color[2] * a)
        sz = max(1, int(a * 4))
        dot = _get_particle_dot(r, g, b, sz)
        surf.blit(dot, (int(p.x) - sz, int(p.y) - sz))


# ── Pre-rendered bullet surfaces ────────────────────────────────────────────────
# Bullet glow and core are the same every frame; pre-render once.
_BULLET_GLOW_SURF: pygame.Surface | None = None
_BULLET_CORE_SURF: pygame.Surface | None = None

def _get_bullet_glow_surf() -> pygame.Surface:
    global _BULLET_GLOW_SURF
    if _BULLET_GLOW_SURF is None:
        size = (B_R + 2) * 2
        _BULLET_GLOW_SURF = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(_BULLET_GLOW_SURF, (255, 255, 255, 255), (size // 2, size // 2), B_R + 2)
    return _BULLET_GLOW_SURF


def _get_bullet_core_surf() -> pygame.Surface:
    global _BULLET_CORE_SURF
    if _BULLET_CORE_SURF is None:
        size = max(2, (B_R - 2) * 2)
        _BULLET_CORE_SURF = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(_BULLET_CORE_SURF, C_WHITE, (size // 2, size // 2), max(1, B_R - 2))
    return _BULLET_CORE_SURF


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
        # Piercing / homing flags (set by weapon system)
        self.piercing: bool = False
        self.pierce_remaining: int = 0
        self.homing: bool = False
        self.homing_target: Any = None

    @property
    def alive(self) -> bool:
        m = ENTITY_BOUNDARY_MARGIN
        return self.active and -m < self.x < W + m and -m < self.y < H + m

    def update(self) -> None:
        self.trail.append((self.x, self.y))
        if len(self.trail) > 4:
            self.trail.pop(0)
        # Homing steering
        if self.homing and self.homing_target is not None:
            t = self.homing_target
            if getattr(t, "alive", False) and getattr(t, "hp", 0) > 0:
                import math as _m
                adx = t.x - self.x
                ady = t.y - self.y
                desired_angle = _m.atan2(ady, adx)
                speed = _m.sqrt(self.dx * self.dx + self.dy * self.dy)
                if speed < 0.001:
                    speed = B_SPD
                current_angle = _m.atan2(self.dy, self.dx)
                diff = desired_angle - current_angle
                # Normalise to [-pi, pi]
                diff = (diff + _m.pi) % (2 * _m.pi) - _m.pi
                turn = 0.08  # radians per frame
                turn = max(-turn, min(turn, diff))
                new_angle = current_angle + turn
                self.dx = _m.cos(new_angle) * speed
                self.dy = _m.sin(new_angle) * speed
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
        
        # Use cached glow + core surfaces tinted with bullet color
        glow_surf = _get_bullet_glow_surf()
        # Tint glow with bullet color
        tinted_glow = glow_surf.copy()
        r, g, b = self.color
        glow_c = (min(255, r + 70), min(255, g + 70), min(255, b + 70))
        tint = pygame.Surface(tinted_glow.get_size(), pygame.SRCALPHA)
        tint.fill((*glow_c, 0))
        tinted_glow.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        cx, cy = int(self.x), int(self.y)
        gr = B_R + 2
        surf.blit(tinted_glow, (cx - gr, cy - gr))
        pygame.draw.circle(surf, self.color, (cx, cy), B_R)
        core_surf = _get_bullet_core_surf()
        cr = core_surf.get_width() // 2
        surf.blit(core_surf, (cx - cr, cy - cr))


# ── Object Pools ───────────────────────────────────────────────────────────────
# Dynamic growth batch size when pool is exhausted
_POOL_GROW_BATCH = 50


class BulletPool:
    """Dynamically-sized pool of Bullet objects to avoid per-frame allocation.

    Grows in batches when exhausted and tracks peak usage statistics.
    """

    def __init__(self, size: int = 200) -> None:
        self._pool: list[Bullet] = [Bullet(active=False) for _ in range(size)]
        self._initial_size = size
        self.peak_usage: int = 0
        self._active_count: int = 0

    def acquire(self, x: float, y: float, dy: float, color: tuple,
                dx: float = 0.0) -> Bullet:
        """Activate and configure a pooled bullet. Grows pool if exhausted."""
        for b in self._pool:
            if not b.active:
                b.x = x; b.y = float(y)
                b.dx = dx; b.dy = dy
                b.color = color
                b.active = True
                self._active_count += 1
                if self._active_count > self.peak_usage:
                    self.peak_usage = self._active_count
                return b
        # Pool exhausted – grow by batch
        self._pool.extend(Bullet(active=False) for _ in range(_POOL_GROW_BATCH))
        b = self._pool[-1]
        b.x = x; b.y = float(y)
        b.dx = dx; b.dy = dy
        b.color = color
        b.active = True
        self._active_count += 1
        if self._active_count > self.peak_usage:
            self.peak_usage = self._active_count
        return b

    def release(self, bullet: Bullet) -> None:
        """Deactivate a bullet, returning it to the pool."""
        if bullet.active:
            bullet.active = False
            self._active_count = max(0, self._active_count - 1)


class ParticlePool:
    """Dynamically-sized pool of Particle objects to avoid per-frame allocation.

    Grows in batches when exhausted and tracks peak usage statistics.
    """

    def __init__(self, size: int = 400) -> None:
        self._pool: list[Particle] = [Particle(active=False) for _ in range(size)]
        self._initial_size = size
        self.peak_usage: int = 0
        self._active_count: int = 0

    def acquire(self, x: float, y: float, color: tuple) -> Particle:
        """Activate and configure a pooled particle. Grows pool if exhausted."""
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
                self._active_count += 1
                if self._active_count > self.peak_usage:
                    self.peak_usage = self._active_count
                return p
        # Pool exhausted – grow by batch
        self._pool.extend(Particle(active=False) for _ in range(_POOL_GROW_BATCH))
        p = self._pool[-1]
        ang = random.uniform(0, 2 * math.pi)
        spd = random.uniform(1.0, 5.5)
        p.x = x; p.y = y
        p.vx = math.cos(ang) * spd
        p.vy = math.sin(ang) * spd
        p.life = p.max_life = PART_LIFE
        p.color = color
        p.active = True
        self._active_count += 1
        if self._active_count > self.peak_usage:
            self.peak_usage = self._active_count
        return p

    def release(self, particle: Particle) -> None:
        """Deactivate a particle, returning it to the pool."""
        if particle.active:
            particle.active = False
            self._active_count = max(0, self._active_count - 1)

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
        self._components = None  # lazy ECS component bag
        # Weapon system (default: basic single bullet)
        from .weapons import BasicWeapon
        self.weapon: "Weapon" = BasicWeapon()
        self._base_shoot_cd: int = P_SHOOT_CD  # baseline for upgrades

    @property
    def components(self):
        """Lazy component bag for ECS integration."""
        if self._components is None:
            from .components import build_player_components
            self._components = build_player_components(self)
        return self._components

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def rect(self) -> pygame.Rect:
        hw, hh = P_W // 2 - 4, P_H // 2 - 4
        return pygame.Rect(self.x - hw, self.y - hh, hw * 2, hh * 2)

    def set_weapon(self, weapon: "Weapon") -> None:
        """Swap the player's current weapon."""
        self.weapon = weapon

    def update(self, keys, sounds: dict, enemies: list | None = None,
               input_mgr: "InputManager | None" = None) -> None:
        # Keyboard movement (digital)
        kx = dy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]: kx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]: kx += 1
        if keys[pygame.K_UP] or keys[pygame.K_w]: dy -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]: dy += 1

        # Gamepad movement (analog) via InputManager
        dx = float(kx)
        dy_f = float(dy)
        if input_mgr is not None:
            gdx, gdy = input_mgr.get_movement()
            # Use the larger magnitude input (gamepad or keyboard)
            if abs(gdx) > abs(dx):
                dx = gdx
            if abs(gdy) > abs(dy_f):
                dy_f = gdy

        # Normalise diagonal keyboard movement
        if kx and dy and input_mgr is None or (abs(dx) > 0.9 and abs(dy_f) > 0.9 and abs(dx) < 1.1 and abs(dy_f) < 1.1):
            dx *= DIAGONAL_FACTOR
            dy_f *= DIAGONAL_FACTOR

        # Apply speed boost if active
        speed_mult = POWERUP_SPEED_MULT if PowerUpType.SPEED_BOOST in self.active_powerups else 1.0
        self.x = max(P_W / 2, min(W - P_W / 2, self.x + dx * P_SPEED * speed_mult))
        self.y = max(P_H / 2, min(H - P_H / 2, self.y + dy_f * P_SPEED * speed_mult))

        # Update engine trail (only when moving)
        if dx != 0 or dy_f != 0:
            self.trail.append((self.x, self.y))
            if len(self.trail) > 6:
                self.trail.pop(0)

        # thrust animation
        target = 0.85 if dy_f < 0 else (0.35 if dy_f > 0 else 0.18)
        self.thrust += (target - self.thrust) * 0.2

        # Update power-up timers
        expired = []
        for ptype, frames in self.active_powerups.items():
            self.active_powerups[ptype] = frames - 1
            if self.active_powerups[ptype] <= 0:
                expired.append(ptype)
        for ptype in expired:
            del self.active_powerups[ptype]

        # shooting – delegate to weapon system (keyboard Space or gamepad shoot)
        shooting = keys[pygame.K_SPACE]
        if input_mgr is not None:
            shooting = shooting or input_mgr.is_shooting()
        if self.shoot_cd > 0:
            self.shoot_cd -= 1
        if shooting and self.shoot_cd == 0:
            fired = self.weapon.fire(
                self.x, self.y - P_H / 2, self.bullet_pool, enemies)
            for b in fired:
                self.bullets.append(b)
            self.shots_fired += len(fired)
            self.shoot_cd = self.weapon.cooldown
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
        
        # Draw engine trail using cached dot surfaces
        for i, (tx, ty) in enumerate(self.trail):
            alpha = int(255 * (i / len(self.trail)) * 0.3)
            size = int(8 * (i / len(self.trail)))
            if size > 0:
                key = ("trail_dot", size)
                dot_surf = surface_cache.get_or_create(
                    key, lambda s=size: self._make_trail_surf(s)
                )
                dot_surf.set_alpha(alpha)
                surf.blit(dot_surf, (int(tx - size), int(ty - size)))
        
        _draw_player(surf, int(self.x), int(self.y), self.thrust)
        for b in self.bullets:
            b.draw(surf)
        # Draw shield if active
        if self.has_shield:
            pygame.draw.circle(surf, C_PURPLE, (int(self.x), int(self.y)), 35, 3)
            # Inner glow (cached)
            shield_surf = surface_cache.get_or_create(
                "shield_glow", lambda: self._make_shield_surf()
            )
            surf.blit(shield_surf, (int(self.x - 35), int(self.y - 35)))

    @staticmethod
    def _make_trail_surf(size: int) -> pygame.Surface:
        s = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (0, 210, 255, 255), (size, size), size)
        return s

    @staticmethod
    def _make_shield_surf() -> pygame.Surface:
        s = pygame.Surface((70, 70), pygame.SRCALPHA)
        pygame.draw.circle(s, (175, 55, 255, 50), (35, 35), 32)
        return s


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
        self._components = None  # lazy ECS component bag

    @property
    def components(self):
        """Lazy component bag for ECS integration."""
        if self._components is None:
            from .components import build_enemy_components
            self._components = build_enemy_components(self)
        return self._components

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
            if difficulty >= 4:
                types.append("swarm")
                weights.append(0.5)
            if difficulty >= 5:
                types.append("sniper")
                weights.append(0.4)
            if difficulty >= 6:
                types.append("stealth")
                weights.append(0.35)
            if difficulty >= 8:
                types.append("shieldbearer")
                weights.append(0.3)
            return random.choices(types, weights=weights)[0]
        return None


_ENEMY_FACTORY: dict[str, type[Enemy]] = {
    "scout": Scout,
    "standard": StandardEnemy,
    "bomber": Bomber,
    "sniper": Sniper,
}

# Lazy registration flag – new enemy types are registered on first use to avoid circular imports
_NEW_TYPES_REGISTERED = False


def _ensure_new_types_registered() -> None:
    global _NEW_TYPES_REGISTERED
    if _NEW_TYPES_REGISTERED:
        return
    _NEW_TYPES_REGISTERED = True
    try:
        from .enemy_types import SwarmEnemy, StealthEnemy, ShieldBearer
        _ENEMY_FACTORY["swarm"] = SwarmEnemy
        _ENEMY_FACTORY["stealth"] = StealthEnemy
        _ENEMY_FACTORY["shieldbearer"] = ShieldBearer
    except ImportError:
        pass  # enemy_types module not available


def create_enemy(enemy_type: str, difficulty: float,
                 bullet_pool: BulletPool,
                 config: GameConfig | None = None) -> Enemy:
    """Factory function to create an enemy of the given type."""
    _ensure_new_types_registered()
    cls = _ENEMY_FACTORY.get(enemy_type, StandardEnemy)
    return cls(difficulty, bullet_pool, config)
