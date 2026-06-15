"""Ship and HUD drawing helpers."""

from __future__ import annotations

import random

import pygame

from .constants import (
    C_CYAN, C_CYAN_D, C_DARK_GREY, C_GREEN, C_GREY, C_ORANGE,
    C_PURPLE, C_RED, C_WHITE, C_YELLOW,
    BOSS_BAR_H, BOSS_BAR_W, BOSS_BAR_Y,
    BOMBER_W, BOMBER_H, COMBO_TIMEOUT, E_W, E_H, H, P_H, P_HP_MAX, P_W,
    SCOUT_W, SCOUT_H, SNIPER_W, SNIPER_H, W,
    HUD_BAR_H, HUD_BAR_W, HUD_BAR_X, HUD_BAR_Y,
)


def _draw_player(surf: pygame.Surface, cx: int, cy: int, thrust: float) -> None:
    hw, hh = P_W // 2, P_H // 2

    # Main body polygon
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

    # Cockpit
    cock = [
        (cx, cy - hh + 8),
        (cx - hw // 3, cy + 2),
        (cx, cy + 6),
        (cx + hw // 3, cy + 2),
    ]
    pygame.draw.polygon(surf, (70, 215, 255), cock)

    # Engine flame
    if thrust > 0.05:
        fh = int(6 + thrust * 14)
        fw = 9
        fc = (255, 140, 20) if random.random() > 0.4 else (255, 60, 0)
        flame = [
            (cx - fw // 2, cy + hh - 5),
            (cx, cy + hh - 5 + fh),
            (cx + fw // 2, cy + hh - 5),
        ]
        pygame.draw.polygon(surf, fc, flame)


def _draw_enemy(surf: pygame.Surface, cx: int, cy: int, color: tuple,
                bob: float) -> None:
    cy_b = cy + int(bob)
    hw, hh = E_W // 2, E_H // 2
    dark = tuple(max(0, c - 80) for c in color)

    body = [
        (cx, cy_b + hh),
        (cx - hw, cy_b - hh),
        (cx - hw // 2, cy_b - hh // 2),
        (cx, cy_b - hh + 6),
        (cx + hw // 2, cy_b - hh // 2),
        (cx + hw, cy_b - hh),
    ]
    pygame.draw.polygon(surf, color, body)
    pygame.draw.polygon(surf, dark, body, 2)

    cock = [
        (cx, cy_b + hh - 8),
        (cx - hw // 3, cy_b - 2),
        (cx, cy_b - 6),
        (cx + hw // 3, cy_b - 2),
    ]
    pygame.draw.polygon(surf, tuple(min(255, c + 55) for c in color), cock)


def _draw_scout(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a small diamond-shaped scout enemy."""
    cy_b = cy + int(bob)
    hw, hh = SCOUT_W // 2, SCOUT_H // 2
    diamond = [
        (cx, cy_b - hh),
        (cx + hw, cy_b),
        (cx, cy_b + hh),
        (cx - hw, cy_b),
    ]
    pygame.draw.polygon(surf, C_GREEN, diamond)
    pygame.draw.polygon(surf, (30, 180, 60), diamond, 2)
    # inner glow
    pygame.draw.circle(surf, C_WHITE, (cx, cy_b), 3)


def _draw_bomber(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a wide hexagon-shaped bomber enemy."""
    cy_b = cy + int(bob)
    hw, hh = BOMBER_W // 2, BOMBER_H // 2
    hexagon = [
        (cx - hw // 2, cy_b - hh),
        (cx + hw // 2, cy_b - hh),
        (cx + hw, cy_b),
        (cx + hw // 2, cy_b + hh),
        (cx - hw // 2, cy_b + hh),
        (cx - hw, cy_b),
    ]
    pygame.draw.polygon(surf, C_PURPLE, hexagon)
    pygame.draw.polygon(surf, (120, 35, 190), hexagon, 2)
    # core glow
    pygame.draw.circle(surf, (220, 140, 255), (cx, cy_b), hw // 3)


def _draw_sniper(surf: pygame.Surface, cx: int, cy: int, bob: float) -> None:
    """Draw a thin tall triangle-shaped sniper enemy."""
    cy_b = cy + int(bob)
    hw, hh = SNIPER_W // 2, SNIPER_H // 2
    triangle = [
        (cx, cy_b + hh),
        (cx - hw, cy_b - hh),
        (cx + hw, cy_b - hh),
    ]
    pygame.draw.polygon(surf, C_RED, triangle)
    pygame.draw.polygon(surf, C_ORANGE, triangle, 2)
    # targeting eye
    pygame.draw.circle(surf, C_ORANGE, (cx, cy_b - hh // 2), 3)


def draw_boss_hp_bar(surf: pygame.Surface, boss) -> None:
    """Draw the boss HP bar centred near the top of the screen."""
    boss_bar_x = (W - BOSS_BAR_W) // 2
    boss_ratio = boss.hp / boss.max_hp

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
    ratio = player_hp / max_hp
    fc = C_GREEN if ratio > 0.5 else (C_ORANGE if ratio > 0.25 else C_RED)

    pygame.draw.rect(surf, C_DARK_GREY, (bx - 2, by - 2, bw + 4, bh + 4),
                     border_radius=4)
    pygame.draw.rect(surf, (30, 30, 50), (bx, by, bw, bh), border_radius=3)
    if ratio > 0:
        pygame.draw.rect(surf, fc,
                         (bx, by, int(bw * ratio), bh), border_radius=3)
    pygame.draw.rect(surf, C_GREY, (bx, by, bw, bh), 1, border_radius=3)

    hp_s = sfont.render(f"HP {player_hp}", True, C_WHITE)
    surf.blit(hp_s, (bx + bw + 10, by))

    sc_s = font.render(f"{score:07d}", True, C_YELLOW)
    surf.blit(sc_s, (W - sc_s.get_width() - 18, 12))

    wave_s = sfont.render(f"WAVE {wave_num}", True, C_CYAN_D)
    surf.blit(wave_s, (W // 2 - wave_s.get_width() // 2, 14))

    # Combo display
    if combo_count > 1:
        combo_mult = min(combo_count, 8)
        # Scale and fade based on timer
        timer_ratio = combo_timer / COMBO_TIMEOUT  # 0 to 1
        scale = 1.0 + 0.3 * timer_ratio
        alpha = int(255 * timer_ratio)
        
        combo_text = f"x{combo_mult}"
        combo_surf = font.render(combo_text, True, C_ORANGE)
        
        # Scale the text
        scaled_w = int(combo_surf.get_width() * scale)
        scaled_h = int(combo_surf.get_height() * scale)
        if scaled_w > 0 and scaled_h > 0:
            combo_scaled = pygame.transform.scale(combo_surf, (scaled_w, scaled_h))
            combo_scaled.set_alpha(alpha)
            surf.blit(combo_scaled, (W // 2 - scaled_w // 2, 45))
