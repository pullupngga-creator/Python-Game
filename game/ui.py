"""UI screens: title, pause overlay, game-over."""

from __future__ import annotations

import math

import pygame

from .constants import (
    C_BG, C_BLACK, C_CYAN, C_CYAN_D, C_GREEN, C_GREY, C_ORANGE, C_PURPLE,
    C_RED, C_WHITE, C_YELLOW, H, W,
)
from .config import ALL_PRESETS, DifficultyPreset


def draw_title_screen(surf: pygame.Surface, fonts: dict, tick: int,
                      high_score: int, volume: float = 0.8) -> None:
    """Animated title screen with starfield background."""
    bigfont = fonts["big"]
    font = fonts["med"]
    sfont = fonts["small"]

    # Pulsing / color-cycling title
    pulse = 0.5 + 0.5 * math.sin(tick * 0.04)
    r = int(0 + 255 * pulse)
    g = int(210 * (1 - pulse * 0.5))
    b = 255
    title_surf = bigfont.render("P Y K I L L E R", True, (r, g, b))
    # subtle vertical bob
    y_off = int(math.sin(tick * 0.03) * 6)
    surf.blit(title_surf,
              (W // 2 - title_surf.get_width() // 2, H // 2 - 140 + y_off))

    # Subtitle
    sub = font.render("SPACE  SHOOTER", True, C_CYAN_D)
    surf.blit(sub, (W // 2 - sub.get_width() // 2, H // 2 - 70))

    # Control instructions
    ctrl = sfont.render("WASD / Arrows = Move  |  SPACE = Shoot  |  P = Pause",
                        True, C_WHITE)
    surf.blit(ctrl, (W // 2 - ctrl.get_width() // 2, H // 2 + 10))

    # Blinking "Press SPACE to start"
    if (tick // 30) % 2 == 0:
        start = font.render("Press  SPACE  to  start", True, C_YELLOW)
        surf.blit(start, (W // 2 - start.get_width() // 2, H // 2 + 70))

    # High score
    if high_score > 0:
        hs = font.render(f"HIGH  SCORE  {high_score:07d}", True, C_YELLOW)
        surf.blit(hs, (W // 2 - hs.get_width() // 2, H // 2 + 130))

    # Volume display (top-right)
    vol_text = sfont.render("VOLUME", True, C_WHITE)
    surf.blit(vol_text, (W - vol_text.get_width() - 20, 20))
    
    # Volume bar
    bar_w = 100
    bar_h = 8
    bar_x = W - bar_w - 20
    bar_y = 40
    
    # Background
    pygame.draw.rect(surf, (30, 30, 50), (bar_x, bar_y, bar_w, bar_h), border_radius=2)
    # Fill
    fill_w = int(bar_w * volume)
    fill_color = C_GREEN if volume > 0.5 else (C_YELLOW if volume > 0.25 else C_RED)
    pygame.draw.rect(surf, fill_color, (bar_x, bar_y, fill_w, bar_h), border_radius=2)
    # Border
    pygame.draw.rect(surf, C_WHITE, (bar_x, bar_y, bar_w, bar_h), 1, border_radius=2)
    
    # Volume control hint
    vol_hint = sfont.render("+ / -  to  adjust", True, C_CYAN_D)
    surf.blit(vol_hint, (W - vol_hint.get_width() - 20, bar_y + 15))


def draw_difficulty_selector(surf: pygame.Surface, fonts: dict,
                              selected_index: int) -> None:
    """Draw difficulty preset selector on the title screen."""
    font = fonts["med"]
    sfont = fonts["small"]

    header = sfont.render("DIFFICULTY", True, C_WHITE)
    surf.blit(header, (W // 2 - header.get_width() // 2, H // 2 + 110))

    # Draw preset boxes
    box_w = 120
    box_h = 50
    total_w = len(ALL_PRESETS) * box_w + (len(ALL_PRESETS) - 1) * 12
    start_x = (W - total_w) // 2
    y = H // 2 + 130

    preset_colors = [C_GREEN, C_CYAN, C_ORANGE, C_RED]

    for i, preset in enumerate(ALL_PRESETS):
        bx = start_x + i * (box_w + 12)
        is_selected = (i == selected_index)
        color = preset_colors[i]

        # Box background
        bg_color = (*color, 40) if is_selected else (20, 20, 35)
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        if is_selected:
            box_surf.fill((*color[:3], 40))
        else:
            box_surf.fill((20, 20, 35))
        surf.blit(box_surf, (bx, y))

        # Border
        border_color = color if is_selected else C_CYAN_D
        pygame.draw.rect(surf, border_color, (bx, y, box_w, box_h),
                         2 if is_selected else 1, border_radius=4)

        # Name
        name_color = color if is_selected else C_GREY
        name_surf = sfont.render(preset.display_name, True, name_color)
        surf.blit(name_surf, (bx + (box_w - name_surf.get_width()) // 2, y + 8))

        # Score multiplier
        mult_text = f"x{preset.score_mult:.1f}"
        mult_surf = sfont.render(mult_text, True, C_YELLOW if is_selected else C_CYAN_D)
        surf.blit(mult_surf, (bx + (box_w - mult_surf.get_width()) // 2, y + 28))

    # Description of selected preset
    desc = ALL_PRESETS[selected_index].description
    desc_surf = sfont.render(desc, True, C_WHITE)
    surf.blit(desc_surf, (W // 2 - desc_surf.get_width() // 2, y + box_h + 10))

    # Navigation hint
    nav = sfont.render("< > to select", True, C_CYAN_D)
    surf.blit(nav, (W // 2 - nav.get_width() // 2, y + box_h + 30))


def draw_pause_overlay(surf: pygame.Surface, fonts: dict) -> None:
    """Semi-transparent overlay shown when the game is paused."""
    ov = pygame.Surface((W, H), pygame.SRCALPHA)
    ov.fill((0, 0, 10, 160))
    surf.blit(ov, (0, 0))

    bigfont = fonts["big"]
    font = fonts["med"]
    sfont = fonts["small"]

    txt = bigfont.render("PAUSED", True, C_WHITE)
    surf.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 60))

    hint = font.render("P / ESC = Resume     Q = Quit", True, C_WHITE)
    surf.blit(hint, (W // 2 - hint.get_width() // 2, H // 2 + 20))


def draw_audio_settings(surf: pygame.Surface, fonts: dict,
                         sfx_volume: float, music_volume: float) -> None:
    """Draw audio volume bars in the pause menu."""
    sfont = fonts["small"]
    bar_w = 120
    bar_h = 10
    x = W // 2 - bar_w // 2
    base_y = H // 2 + 60

    for i, (label, vol) in enumerate([("SFX", sfx_volume), ("MUSIC", music_volume)]):
        y = base_y + i * 30
        lbl = sfont.render(label, True, C_WHITE)
        surf.blit(lbl, (x - lbl.get_width() - 10, y))

        # Background
        pygame.draw.rect(surf, (30, 30, 50), (x, y, bar_w, bar_h), border_radius=3)
        # Fill
        fill_color = C_GREEN if vol > 0.5 else (C_YELLOW if vol > 0.25 else C_RED)
        pygame.draw.rect(surf, fill_color, (x, y, int(bar_w * vol), bar_h), border_radius=3)
        # Border
        pygame.draw.rect(surf, C_GREY, (x, y, bar_w, bar_h), 1, border_radius=3)

    hint = sfont.render("[ ] Music   ; ' SFX", True, C_CYAN_D)
    surf.blit(hint, (W // 2 - hint.get_width() // 2, base_y + 65))


def draw_gameover(surf: pygame.Surface, score: int, high_score: int,
                  is_new_high: bool, tick: int,
                  bigfont, font, sfont, stats: dict = None,
                  best_stats: dict = None) -> None:
    """Game-over overlay with score and optional new-high-score banner."""
    ov = pygame.Surface((W, H), pygame.SRCALPHA)
    ov.fill((0, 0, 10, 190))
    surf.blit(ov, (0, 0))

    pulse = abs(math.sin(tick * 0.045))
    r = int(190 + 65 * pulse)
    go = bigfont.render("GAME  OVER", True, (r, 35, 35))
    surf.blit(go, (W // 2 - go.get_width() // 2, H // 2 - 130))

    sc = font.render(f"SCORE  {score:07d}", True, C_YELLOW)
    surf.blit(sc, (W // 2 - sc.get_width() // 2, H // 2 - 35))

    # High score display
    if is_new_high:
        if (tick // 20) % 2 == 0:
            nh = font.render("NEW  HIGH  SCORE!", True, C_CYAN)
            surf.blit(nh, (W // 2 - nh.get_width() // 2, H // 2 + 5))
    elif high_score > 0:
        hs = sfont.render(f"HIGH  SCORE  {high_score:07d}", True, C_YELLOW)
        surf.blit(hs, (W // 2 - hs.get_width() // 2, H // 2 + 5))

    # Statistics display
    if stats and best_stats:
        stats_y = H // 2 + 40
        
        # Helper to draw stat row
        def draw_stat(label: str, current: int, best: int, y: int) -> None:
            label_surf = sfont.render(label, True, C_CYAN_D)
            surf.blit(label_surf, (W // 2 - 150, y))
            
            curr_surf = sfont.render(str(current), True, C_WHITE)
            surf.blit(curr_surf, (W // 2 + 20, y))
            
            best_surf = sfont.render(f"BEST: {best}", True, C_YELLOW)
            surf.blit(best_surf, (W // 2 + 70, y))
        
        draw_stat("KILLS", stats["enemies_killed"], best_stats["enemies_killed"], stats_y)
        draw_stat("SHOTS", stats["shots_fired"], best_stats["shots_fired"], stats_y + 20)
        draw_stat("MAX COMBO", stats["max_combo"], best_stats["max_combo"], stats_y + 40)
        draw_stat("POWER-UPS", stats["powerups_collected"], best_stats["powerups_collected"], stats_y + 60)
        
        # Time survived (format as minutes:seconds)
        mins = stats["time_survived"] // 60
        secs = stats["time_survived"] % 60
        best_mins = best_stats["time_survived"] // 60
        best_secs = best_stats["time_survived"] % 60
        time_str = f"{mins:02d}:{secs:02d}"
        best_time_str = f"BEST: {best_mins:02d}:{best_secs:02d}"
        
        label_surf = sfont.render("TIME", True, C_CYAN_D)
        surf.blit(label_surf, (W // 2 - 150, stats_y + 80))
        
        curr_surf = sfont.render(time_str, True, C_WHITE)
        surf.blit(curr_surf, (W // 2 + 20, stats_y + 80))
        
        best_surf = sfont.render(best_time_str, True, C_YELLOW)
        surf.blit(best_surf, (W // 2 + 70, stats_y + 80))
        
        hint_y = stats_y + 120
    else:
        hint_y = H // 2 + 50

    hint = sfont.render("[ R ]  Restart     [ ESC / Q ]  Quit", True, C_WHITE)
    surf.blit(hint, (W // 2 - hint.get_width() // 2, hint_y))
