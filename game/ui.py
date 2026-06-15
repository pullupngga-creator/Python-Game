"""UI screens: title, pause overlay, game-over."""

from __future__ import annotations

import math

import pygame

from .constants import (
    C_BG, C_BLACK, C_CYAN, C_CYAN_D, C_RED, C_WHITE, C_YELLOW, H, W,
)


def draw_title_screen(surf: pygame.Surface, fonts: dict, tick: int,
                      high_score: int) -> None:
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


def draw_pause_overlay(surf: pygame.Surface, fonts: dict) -> None:
    """Semi-transparent overlay shown when the game is paused."""
    ov = pygame.Surface((W, H), pygame.SRCALPHA)
    ov.fill((0, 0, 10, 160))
    surf.blit(ov, (0, 0))

    bigfont = fonts["big"]
    font = fonts["med"]

    txt = bigfont.render("PAUSED", True, C_WHITE)
    surf.blit(txt, (W // 2 - txt.get_width() // 2, H // 2 - 60))

    hint = font.render("P / ESC = Resume     Q = Quit", True, C_WHITE)
    surf.blit(hint, (W // 2 - hint.get_width() // 2, H // 2 + 20))


def draw_gameover(surf: pygame.Surface, score: int, high_score: int,
                  is_new_high: bool, tick: int,
                  bigfont, font, sfont) -> None:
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

    hint = sfont.render("[ R ]  Restart     [ ESC / Q ]  Quit", True, C_WHITE)
    surf.blit(hint, (W // 2 - hint.get_width() // 2, H // 2 + 50))
