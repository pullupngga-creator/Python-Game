"""Ship and HUD drawing helpers with surface caching."""

from __future__ import annotations

import random
from typing import Any

import pygame

from .constants import (
    C_CYAN, C_CYAN_D, C_DARK_GREY, C_GREEN, C_GREY, C_ORANGE,
    C_PURPLE, C_RED, C_WHITE, C_YELLOW,
    BOSS_BAR_H, BOSS_BAR_W, BOSS_BAR_Y,
    BOMBER_W, BOMBER_H, COMBO_TIMEOUT, E_W, E_H, H, P_H, P_HP_MAX, P_W,
    SCOUT_W, SCOUT_H, SNIPER_W, SNIPER_H, W,
    SWARM_W, SWARM_H, STEALTH_W, STEALTH_H, SHIELD_W, SHIELD_H,
    HUD_BAR_H, HUD_BAR_W, HUD_BAR_X, HUD_BAR_Y,
)


# ── Surface Cache ─────────────────────────────────────────────────────────────
class SurfaceCache:
    """Global cache for pre-rendered surfaces, keyed by arbitrary hashable keys."""

    def __init__(self, max_size: int = 256) -> None:
        self._cache: dict[Any, pygame.Surface] = {}
        self._max_size = max_size

    def get_or_create(self, key: Any, factory) -> pygame.Surface:
        """Return cached surface or create via factory callable."""
        surf = self._cache.get(key)
        if surf is not None:
            return surf
        if len(self._cache) >= self._max_size:
            # Evict oldest entry (dicts preserve insertion order in Python 3.7+)
            oldest = next(iter(self._cache))
            del self._cache[oldest]
        surf = factory()
        self._cache[key] = surf
        return surf

    def clear(self) -> None:
        self._cache.clear()


surface_cache = SurfaceCache()


def _draw_player(surf: pygame.Surface, cx: int, cy: int, thrust: float) -> None:
    hw, hh = P_W // 2, P_H // 2

    # Pre-rendered body (cached – never changes)
    body_key = "player_body"
    body_surf = surface_cache.get_or_create(body_key, lambda: _build_player_body())

    # Flame variant based on thrust bucket
    if thrust > 0.7:
        flame_key = "player_flame_high"
    elif thrust > 0.3:
        flame_key = "player_flame_med"
    elif thrust > 0.05:
        flame_key = "player_flame_low"
    else:
        flame_key = None  # no flame

    # Blit body
    bx = cx - body_surf.get_width() // 2
    by = cy - body_surf.get_height() // 2
    surf.blit(body_surf, (bx, by))

    # Blit flame (if any)
    if flame_key:
        flame_surf = surface_cache.get_or_create(flame_key,
                                                  lambda k=flame_key: _build_player_flame(k))
        fx = cx - flame_surf.get_width() // 2
        fy = cy + hh - 5 - flame_surf.get_height() // 2
        surf.blit(flame_surf, (fx, fy))


def _build_player_body() -> pygame.Surface:
    """Pre-render the static player ship body (no flame)."""
    hw, hh = P_W // 2, P_H // 2
    w, h = P_W + 4, P_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    body = [
        (cx, cy - hh),
        (cx - hw, cy + hh),
        (cx - hw // 2, cy + hh // 2),
        (cx, cy + hh - 6),
        (cx + hw // 2, cy + hh // 2),
        (cx + hw, cy + hh),
    ]
    pygame.draw.polygon(surf, C_CYAN, body)
    pygame.draw.polygon(surf, C_CYAN_D, body, 2)
    cock = [
        (cx, cy - hh + 8),
        (cx - hw // 3, cy + 2),
        (cx, cy + 6),
        (cx + hw // 3, cy + 2),
    ]
    pygame.draw.polygon(surf, (70, 215, 255), cock)
    return surf


def _build_player_flame(flame_key: str) -> pygame.Surface:
    """Pre-render one of three flame variants."""
    if flame_key == "player_flame_high":
        fh = 18
        fc = (255, 140, 20)
    elif flame_key == "player_flame_med":
        fh = 12
        fc = (255, 100, 10)
    else:
        fh = 7
        fc = (255, 60, 0)
    fw = 9
    w, h = fw + 2, fh + 2
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2
    flame = [
        (cx - fw // 2, 0),
        (cx, fh),
        (cx + fw // 2, 0),
    ]
    pygame.draw.polygon(surf, fc, flame)
    return surf


# ── Cached enemy surfaces ─────────────────────────────────────────────────────
# Pre-render each enemy type once; the bob offset is applied at blit time.

def _build_enemy_surface(color: tuple) -> pygame.Surface:
    """Pre-render a standard enemy to a cached surface."""
    w, h = E_W + 4, E_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = E_W // 2, E_H // 2
    dark = tuple(max(0, c - 80) for c in color)
    body = [
        (cx, cy + hh),
        (cx - hw, cy - hh),
        (cx - hw // 2, cy - hh // 2),
        (cx, cy - hh + 6),
        (cx + hw // 2, cy - hh // 2),
        (cx + hw, cy - hh),
    ]
    pygame.draw.polygon(surf, color, body)
    pygame.draw.polygon(surf, dark, body, 2)
    cock = [
        (cx, cy + hh - 8),
        (cx - hw // 3, cy - 2),
        (cx, cy - 6),
        (cx + hw // 3, cy - 2),
    ]
    pygame.draw.polygon(surf, tuple(min(255, c + 55) for c in color), cock)
    return surf


def _build_scout_surface() -> pygame.Surface:
    """Pre-render a scout enemy to a cached surface."""
    w, h = SCOUT_W + 4, SCOUT_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = SCOUT_W // 2, SCOUT_H // 2
    diamond = [(cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)]
    pygame.draw.polygon(surf, C_GREEN, diamond)
    pygame.draw.polygon(surf, (30, 180, 60), diamond, 2)
    pygame.draw.circle(surf, C_WHITE, (cx, cy), 3)
    return surf


def _build_bomber_surface() -> pygame.Surface:
    """Pre-render a bomber enemy to a cached surface."""
    w, h = BOMBER_W + 4, BOMBER_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = BOMBER_W // 2, BOMBER_H // 2
    hexagon = [
        (cx - hw // 2, cy - hh),
        (cx + hw // 2, cy - hh),
        (cx + hw, cy),
        (cx + hw // 2, cy + hh),
        (cx - hw // 2, cy + hh),
        (cx - hw, cy),
    ]
    pygame.draw.polygon(surf, C_PURPLE, hexagon)
    pygame.draw.polygon(surf, (120, 35, 190), hexagon, 2)
    pygame.draw.circle(surf, (220, 140, 255), (cx, cy), hw // 3)
    return surf


def _build_sniper_surface() -> pygame.Surface:
    """Pre-render a sniper enemy to a cached surface."""
    w, h = SNIPER_W + 4, SNIPER_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = SNIPER_W // 2, SNIPER_H // 2
    triangle = [(cx, cy + hh), (cx - hw, cy - hh), (cx + hw, cy - hh)]
    pygame.draw.polygon(surf, C_RED, triangle)
    pygame.draw.polygon(surf, C_ORANGE, triangle, 2)
    pygame.draw.circle(surf, C_ORANGE, (cx, cy - hh // 2), 3)
    return surf


def _draw_enemy(surf: pygame.Surface, cx: int, cy: int, color: tuple,
                bob: float) -> None:
    key = ("enemy", color)
    cached = surface_cache.get_or_create(key, lambda: _build_enemy_surface(color))
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def _draw_scout(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a small diamond-shaped scout enemy from cache."""
    cached = surface_cache.get_or_create("scout", _build_scout_surface)
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def _draw_bomber(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a wide hexagon-shaped bomber enemy from cache."""
    cached = surface_cache.get_or_create("bomber", _build_bomber_surface)
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def _draw_sniper(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a thin tall triangle-shaped sniper enemy from cache."""
    cached = surface_cache.get_or_create("sniper", _build_sniper_surface)
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


# ── New enemy type surfaces ────────────────────────────────────────────────────

def _build_swarm_surface() -> pygame.Surface:
    """Pre-render a tiny diamond-shaped swarm enemy."""
    w, h = SWARM_W + 4, SWARM_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = SWARM_W // 2, SWARM_H // 2
    diamond = [(cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)]
    pygame.draw.polygon(surf, C_GREEN, diamond)
    pygame.draw.polygon(surf, (30, 180, 60), diamond, 2)
    return surf


def _build_stealth_surface() -> pygame.Surface:
    """Pre-render a stealth enemy (inverted triangle with scan line)."""
    w, h = STEALTH_W + 4, STEALTH_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = STEALTH_W // 2, STEALTH_H // 2
    body = [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx, cy + hh)]
    pygame.draw.polygon(surf, C_CYAN, body)
    pygame.draw.polygon(surf, (0, 140, 180), body, 2)
    # Scan line
    pygame.draw.line(surf, C_WHITE, (cx - hw // 2, cy - hh // 2),
                     (cx + hw // 2, cy - hh // 2), 1)
    return surf


def _build_shieldbearer_surface() -> pygame.Surface:
    """Pre-render a shieldbearer enemy (wide pentagon with shield arc)."""
    import math
    w, h = SHIELD_W + 4, SHIELD_H + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2
    hw, hh = SHIELD_W // 2, SHIELD_H // 2
    # Pentagon body
    pent = [
        (cx - hw, cy),
        (cx - hw // 2, cy - hh),
        (cx + hw // 2, cy - hh),
        (cx + hw, cy),
        (cx, cy + hh),
    ]
    pygame.draw.polygon(surf, C_PURPLE, pent)
    pygame.draw.polygon(surf, (120, 35, 190), pent, 2)
    # Front shield arc (bottom)
    pygame.draw.arc(surf, C_WHITE,
                    (cx - hw - 2, cy - 4, (hw + 2) * 2, hh + 4),
                    math.pi, 2 * math.pi, 3)
    return surf


def _draw_swarm(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a tiny diamond-shaped swarm enemy from cache."""
    cached = surface_cache.get_or_create("swarm", _build_swarm_surface)
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def _draw_stealth(surf: pygame.Surface, cx: int, cy: int, bob: float,
                  alpha: int = 255) -> None:
    """Draw a stealth enemy from cache with variable alpha."""
    cached = surface_cache.get_or_create("stealth", _build_stealth_surface)
    cy_b = cy + int(bob)
    if alpha < 255:
        # Apply alpha to a copy to avoid corrupting the cache
        tmp = cached.copy()
        tmp.set_alpha(alpha)
        surf.blit(tmp, (cx - tmp.get_width() // 2, cy_b - tmp.get_height() // 2))
    else:
        surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def _draw_shieldbearer(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a shieldbearer enemy from cache."""
    cached = surface_cache.get_or_create("shieldbearer", _build_shieldbearer_surface)
    cy_b = cy + int(bob)
    surf.blit(cached, (cx - cached.get_width() // 2, cy_b - cached.get_height() // 2))


def draw_boss_hp_bar(surf: pygame.Surface, boss) -> None:
    """Draw the boss HP bar centred near the top of the screen."""
    boss_bar_x = (W - BOSS_BAR_W) // 2
    boss_ratio = boss.hp / boss.max_hp if boss.max_hp else 0.0

    pygame.draw.rect(surf, C_DARK_GREY,
                     (boss_bar_x - 2, BOSS_BAR_Y - 2, BOSS_BAR_W + 4, BOSS_BAR_H + 4),
                     border_radius=4)
    pygame.draw.rect(surf, (30, 30, 50),
                     (boss_bar_x, BOSS_BAR_Y, BOSS_BAR_W, BOSS_BAR_H),
                     border_radius=3)
    if boss_ratio > 0:
        boss_color = C_GREEN if boss_ratio > 0.5 else (C_ORANGE if boss_ratio > 0.25 else C_RED)
        pygame.draw.rect(surf, boss_color,
                         (boss_bar_x, BOSS_BAR_Y, int(BOSS_BAR_W * boss_ratio), BOSS_BAR_H),
                         border_radius=3)
    pygame.draw.rect(surf, C_GREY,
                     (boss_bar_x, BOSS_BAR_Y, BOSS_BAR_W, BOSS_BAR_H), 1,
                     border_radius=3)


def draw_hud(surf: pygame.Surface, player_hp: int, score: int,
             difficulty: float, font, sfont, combo_count: int = 0,
             combo_timer: int = 0, wave_num: int = 1,
             max_hp: int = P_HP_MAX) -> None:
    """Draw the heads-up display (HP bar, score, wave indicator, combo)."""
    bw, bh = HUD_BAR_W, HUD_BAR_H
    bx, by = HUD_BAR_X, HUD_BAR_Y
    ratio = player_hp / max_hp if max_hp else 0.0
    fc = C_GREEN if ratio > 0.5 else (C_ORANGE if ratio > 0.25 else C_RED)

    pygame.draw.rect(surf, C_DARK_GREY, (bx - 2, by - 2, bw + 4, bh + 4),
                     border_radius=4)
    pygame.draw.rect(surf, (30, 30, 50), (bx, by, bw, bh), border_radius=3)
    if ratio > 0:
        pygame.draw.rect(surf, fc,
                         (bx, by, int(bw * ratio), bh), border_radius=3)
    pygame.draw.rect(surf, C_GREY, (bx, by, bw, bh), 1, border_radius=3)

    # Cached text surfaces (only re-render when value changes)
    hp_key = ("hud_hp", player_hp)
    hp_s = surface_cache.get_or_create(
        hp_key, lambda: sfont.render(f"HP {player_hp}", True, C_WHITE)
    )
    surf.blit(hp_s, (bx + bw + 10, by))

    sc_key = ("hud_score", score)
    sc_s = surface_cache.get_or_create(
        sc_key, lambda: font.render(f"{score:07d}", True, C_YELLOW)
    )
    surf.blit(sc_s, (W - sc_s.get_width() - 18, 12))

    wave_key = ("hud_wave", wave_num)
    wave_s = surface_cache.get_or_create(
        wave_key, lambda: sfont.render(f"WAVE {wave_num}", True, C_CYAN_D)
    )
    surf.blit(wave_s, (W // 2 - wave_s.get_width() // 2, 14))

    # Combo display
    if combo_count > 1:
        combo_mult = min(combo_count, 8)
        # Scale and fade based on timer
        timer_ratio = combo_timer / COMBO_TIMEOUT if COMBO_TIMEOUT else 0.0  # 0 to 1
        scale = 1.0 + 0.3 * timer_ratio
        alpha = int(255 * timer_ratio)
        
        combo_text = f"x{combo_mult}"
        combo_key = ("hud_combo", combo_mult)
        combo_surf = surface_cache.get_or_create(
            combo_key, lambda: font.render(combo_text, True, C_ORANGE)
        )
        
        # Scale the text
        scaled_w = int(combo_surf.get_width() * scale)
        scaled_h = int(combo_surf.get_height() * scale)
        if scaled_w > 0 and scaled_h > 0:
            combo_scaled = pygame.transform.scale(combo_surf, (scaled_w, scaled_h))
            combo_scaled.set_alpha(alpha)
            surf.blit(combo_scaled, (W // 2 - scaled_w // 2, 45))
