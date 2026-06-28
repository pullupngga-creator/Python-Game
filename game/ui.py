"""UI screens: title, pause overlay, game-over."""

from __future__ import annotations

import math

import pygame

from .constants import (
    BLINK_INTERVAL, C_BG, C_BLACK, C_CYAN, C_CYAN_D, C_GREEN, C_GREY,
    C_ORANGE, C_PURPLE, C_RED, C_WHITE, C_YELLOW, H, W, PULSE_SPEED,
)
from .config import ALL_PRESETS, DifficultyPreset
from .upgrades import UpgradeManager


def draw_title_screen(surf: pygame.Surface, fonts: dict, tick: int,
                      high_score: int, volume: float = 0.8) -> None:
    """Animated title screen with starfield background.

    The HIGH SCORE label is drawn here at a Y coordinate that sits
    above the difficulty selector strip (which starts at H//2 + 180),
    so the two layers never collide.
    """
    bigfont = fonts["big"]
    font = fonts["med"]
    sfont = fonts["small"]

    # Pulsing / color-cycling title
    pulse = 0.5 + 0.5 * math.sin(tick * PULSE_SPEED)
    r = int(0 + 255 * pulse)
    g = int(210 * (1 - pulse * 0.5))
    b = 255
    title_surf = bigfont.render("P Y K I L L E R", True, (r, g, b))
    # subtle vertical bob
    y_off = int(math.sin(tick * PULSE_SPEED * 0.75) * 6)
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
    if (tick // BLINK_INTERVAL) % 2 == 0:
        start = font.render("Press  SPACE  to  start", True, C_YELLOW)
        surf.blit(start, (W // 2 - start.get_width() // 2, H // 2 + 70))

    # High score — sits at H//2+100 so it clears the difficulty boxes
    # (which start at H//2+180).  Previously it was at H//2+130 which
    # collided directly with the NORMAL box.
    if high_score > 0:
        hs = font.render(f"HIGH  SCORE  {high_score:07d}", True, C_YELLOW)
        surf.blit(hs, (W // 2 - hs.get_width() // 2, H // 2 + 100))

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


def draw_difficulty_selector(
        surf: pygame.Surface,
        fonts: dict,
        selected_index: int,
        hovered_index: int = -1,
) -> list[pygame.Rect]:
    """Draw difficulty preset selector on the title screen.

    Parameters
    ----------
    surf:
        Target surface.
    fonts:
        Font dict with keys 'med' and 'small'.
    selected_index:
        Index of the currently selected preset.
    hovered_index:
        Index of the preset the mouse cursor is over (-1 = none).

    Returns
    -------
    list[pygame.Rect]
        The screen-space rects for each difficulty box, in ALL_PRESETS
        order.  The caller stores these for per-frame hit-testing.
    """
    sfont = fonts["small"]

    # ── Layout constants ───────────────────────────────────────────
    box_w = 120
    box_h = 50
    total_w = len(ALL_PRESETS) * box_w + (len(ALL_PRESETS) - 1) * 12
    start_x = (W - total_w) // 2
    # Boxes sit at H//2+180 — 50 px below the HIGH SCORE text at H//2+100
    y = H // 2 + 180

    # DIFFICULTY header drawn 20 px above the boxes
    header = sfont.render("DIFFICULTY", True, C_WHITE)
    surf.blit(header, (W // 2 - header.get_width() // 2, y - 22))

    preset_colors = [C_GREEN, C_CYAN, C_ORANGE, C_RED]
    rects: list[pygame.Rect] = []

    for i, preset in enumerate(ALL_PRESETS):
        bx = start_x + i * (box_w + 12)
        box_rect = pygame.Rect(bx, y, box_w, box_h)
        rects.append(box_rect)

        is_selected = (i == selected_index)
        is_hovered = (i == hovered_index) and not is_selected
        color = preset_colors[i]

        # ── Box background ─────────────────────────────────────────
        box_surf = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        if is_selected:
            box_surf.fill((*color[:3], 40))
        elif is_hovered:
            box_surf.fill((*color[:3], 20))
        else:
            box_surf.fill((20, 20, 35, 255))
        surf.blit(box_surf, (bx, y))

        # ── Outer hover glow (drawn before the solid border) ───────
        if is_hovered:
            glow_surf = pygame.Surface((box_w + 6, box_h + 6), pygame.SRCALPHA)
            glow_surf.fill((0, 0, 0, 0))
            pygame.draw.rect(
                glow_surf, (*color[:3], 60),
                (0, 0, box_w + 6, box_h + 6), border_radius=6,
            )
            surf.blit(glow_surf, (bx - 3, y - 3))

        # ── Border ─────────────────────────────────────────────────
        if is_selected:
            border_color = color
            border_width = 2
        elif is_hovered:
            border_color = color          # full accent color on hover
            border_width = 1
        else:
            border_color = C_CYAN_D
            border_width = 1
        pygame.draw.rect(surf, border_color, (bx, y, box_w, box_h),
                         border_width, border_radius=4)

        # ── Name label ─────────────────────────────────────────────
        if is_selected:
            name_color = color
        elif is_hovered:
            name_color = C_WHITE          # brighten on hover
        else:
            name_color = C_GREY
        name_surf = sfont.render(preset.display_name, True, name_color)
        surf.blit(name_surf, (bx + (box_w - name_surf.get_width()) // 2, y + 8))

        # ── Score multiplier ───────────────────────────────────────
        mult_text = f"x{preset.score_mult:.1f}"
        mult_color = C_YELLOW if is_selected else (C_CYAN if is_hovered else C_CYAN_D)
        mult_surf = sfont.render(mult_text, True, mult_color)
        surf.blit(mult_surf, (bx + (box_w - mult_surf.get_width()) // 2, y + 28))

    # ── Description + navigation hint ─────────────────────────────
    desc = ALL_PRESETS[selected_index].description
    desc_surf = sfont.render(desc, True, C_WHITE)
    surf.blit(desc_surf, (W // 2 - desc_surf.get_width() // 2, y + box_h + 10))

    nav = sfont.render("< >  to select   or  click", True, C_CYAN_D)
    surf.blit(nav, (W // 2 - nav.get_width() // 2, y + box_h + 30))

    return rects


# ── Title-screen bottom buttons (Mode / Upgrades) ─────────────────────────────

_BTN_PAD_X = 18   # horizontal text padding inside button frame
_BTN_PAD_Y = 7    # vertical text padding inside button frame


def draw_title_buttons(
        surf: pygame.Surface,
        fonts: dict,
        *,
        multiplayer_active: bool,
        credits: int | None,
        has_save: bool,
        hovered_mode: bool = False,
        hovered_upgrade: bool = False,
        hovered_continue: bool = False,
) -> dict[str, pygame.Rect | None]:
    """Draw the bottom navigation buttons (Continue / Mode / Upgrades).

    Each button is a framed text box that brightens when hovered.  The
    function returns a dict of ``pygame.Rect`` objects so the caller can
    store them for mouse hit-testing.

    Parameters
    ----------
    surf:
        Target surface.
    fonts:
        Font dict with key 'small'.
    multiplayer_active:
        Whether 2P co-op mode is currently selected.
    credits:
        Current upgrade credits, or ``None`` if upgrades are disabled.
    has_save:
        Whether a saved game exists (shows the Continue button).
    hovered_mode, hovered_upgrade, hovered_continue:
        Hover flags forwarded from the mouse-tracking state.

    Returns
    -------
    dict[str, pygame.Rect | None]
        Keys: ``'continue'``, ``'mode'``, ``'upgrade'``.
        Value is ``None`` when the button is not visible.
    """
    sfont = fonts["small"]
    rects: dict[str, pygame.Rect | None] = {
        "continue": None, "mode": None, "upgrade": None,
    }

    # Stack buttons from the bottom up with a fixed gap
    btn_gap = 26
    base_y = H - 90
    current_y = base_y

    def _draw_btn(
        label: str,
        text_color: tuple,
        hovered: bool,
        key: str,
    ) -> pygame.Rect:
        """Render one button and return its rect."""
        text_surf = sfont.render(label, True, text_color)
        tw, th = text_surf.get_size()
        bw = tw + _BTN_PAD_X * 2
        bh = th + _BTN_PAD_Y * 2
        bx = W // 2 - bw // 2
        by = current_y

        # Hover background / border
        if hovered:
            bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
            bg.fill((0, 200, 255, 18))
            surf.blit(bg, (bx, by))
            pygame.draw.rect(surf, C_CYAN_D, (bx, by, bw, bh), 1, border_radius=4)
        else:
            # Subtle outline even when not hovered, for discoverability
            pygame.draw.rect(
                surf, (40, 40, 70), (bx, by, bw, bh), 1, border_radius=4,
            )

        surf.blit(text_surf, (bx + _BTN_PAD_X, by + _BTN_PAD_Y))
        rect = pygame.Rect(bx, by, bw, bh)
        rects[key] = rect
        return rect

    # Build button list from bottom, then draw in reverse so Continue
    # ends up at the top of the stack.
    buttons = []

    if credits is not None:
        upg_label = f"[U]  Upgrades   (Credits: {credits})"
        buttons.append((upg_label, C_YELLOW, hovered_upgrade, "upgrade"))

    mp_label = f"[M]  Mode: {'2P Co-op' if multiplayer_active else '1P Solo'}"
    mp_color = C_CYAN if multiplayer_active else C_WHITE
    buttons.append((mp_label, mp_color, hovered_mode, "mode"))

    if has_save:
        buttons.append(("[C]  Continue Saved Game", C_YELLOW, hovered_continue, "continue"))

    # Draw top-to-bottom
    for label, color, hovered, key in buttons:
        _draw_btn(label, color, hovered, key)
        current_y += btn_gap  # type: ignore[assignment]

    return rects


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

    pulse = abs(math.sin(tick * PULSE_SPEED * 1.125))
    r = int(190 + 65 * pulse)
    go = bigfont.render("GAME  OVER", True, (r, 35, 35))
    surf.blit(go, (W // 2 - go.get_width() // 2, H // 2 - 130))

    sc = font.render(f"SCORE  {score:07d}", True, C_YELLOW)
    surf.blit(sc, (W // 2 - sc.get_width() // 2, H // 2 - 35))

    # High score display
    if is_new_high:
        if (tick // BLINK_INTERVAL) % 2 == 0:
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


# ── Upgrade Shop ───────────────────────────────────────────────────────────────

def draw_upgrade_shop(
        surf: pygame.Surface,
        fonts: dict,
        upgrade_mgr: "UpgradeManager",
        selected: int = 0,
        hovered_card: int = -1,
        hovered_back: bool = False,
) -> dict[str, object]:
    """Draw the upgrade shop screen with upgrade cards and a Back button.

    Parameters
    ----------
    surf:
        Target surface.
    fonts:
        Font dict with keys 'big', 'med', 'small'.
    upgrade_mgr:
        The active UpgradeManager instance.
    selected:
        Index of the currently selected upgrade card.
    hovered_card:
        Index of the card the mouse is over (-1 = none).
    hovered_back:
        True when the mouse is over the Back button.

    Returns
    -------
    dict with keys:

    * ``"cards"`` — ``list[pygame.Rect]`` for each upgrade card, in order.
    * ``"back"``  — ``pygame.Rect`` for the Back button.
    """
    font = fonts["med"]
    sfont = fonts["small"]
    bigfont = fonts["big"]

    # Background
    ov = pygame.Surface((W, H), pygame.SRCALPHA)
    ov.fill((5, 5, 20, 230))
    surf.blit(ov, (0, 0))

    # ── Back button (top-left) ──────────────────────────────────────────────
    back_label = sfont.render("← BACK", True, C_CYAN if hovered_back else C_GREY)
    bw = back_label.get_width() + 20
    bh = back_label.get_height() + 10
    back_rect = pygame.Rect(14, 14, bw, bh)
    if hovered_back:
        bg = pygame.Surface((bw, bh), pygame.SRCALPHA)
        bg.fill((0, 200, 255, 18))
        surf.blit(bg, (back_rect.x, back_rect.y))
        pygame.draw.rect(surf, C_CYAN_D, back_rect, 1, border_radius=4)
    else:
        pygame.draw.rect(surf, (40, 40, 70), back_rect, 1, border_radius=4)
    surf.blit(back_label, (back_rect.x + 10, back_rect.y + 5))

    # ── Title ───────────────────────────────────────────────────────────────
    title = bigfont.render("UPGRADE  SHOP", True, C_YELLOW)
    surf.blit(title, (W // 2 - title.get_width() // 2, 30))

    # Credits display
    credits_text = f"CREDITS: {upgrade_mgr.credits}"
    credits_surf = font.render(credits_text, True, C_YELLOW)
    surf.blit(credits_surf, (W // 2 - credits_surf.get_width() // 2, 90))

    # ── Upgrade cards ───────────────────────────────────────────────────────
    card_w = 150
    card_h = 160
    gap = 14
    upgrades = upgrade_mgr.all_upgrades()
    total_w = len(upgrades) * card_w + (len(upgrades) - 1) * gap
    start_x = (W - total_w) // 2
    card_y = 140

    upgrade_colors = [C_GREEN, C_CYAN, C_ORANGE, C_PURPLE, C_RED]
    card_rects: list[pygame.Rect] = []

    for i, up in enumerate(upgrades):
        cx = start_x + i * (card_w + gap)
        card_rect = pygame.Rect(cx, card_y, card_w, card_h)
        card_rects.append(card_rect)

        level = upgrade_mgr.get_level(up.id)
        cost = upgrade_mgr.get_cost(up.id)
        is_selected = (i == selected)
        is_hovered = (i == hovered_card) and not is_selected
        is_maxed = upgrade_mgr.is_maxed(up.id)
        color = upgrade_colors[i % len(upgrade_colors)]

        # ── Card background ─────────────────────────────────────────────
        card_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        if is_selected:
            card_surf.fill((*color[:3], 60))
        elif is_hovered:
            card_surf.fill((*color[:3], 25))
        else:
            card_surf.fill((*color[:3], 30))
        surf.blit(card_surf, (cx, card_y))

        # ── Outer hover glow (same style as difficulty boxes) ───────────
        if is_hovered:
            glow_surf = pygame.Surface((card_w + 6, card_h + 6), pygame.SRCALPHA)
            glow_surf.fill((0, 0, 0, 0))
            pygame.draw.rect(
                glow_surf, (*color[:3], 60),
                (0, 0, card_w + 6, card_h + 6), border_radius=6,
            )
            surf.blit(glow_surf, (cx - 3, card_y - 3))

        # ── Border ──────────────────────────────────────────────────────
        if is_selected:
            border_c = color
            border_w = 2
        elif is_hovered:
            border_c = color
            border_w = 1
        else:
            border_c = C_GREY
            border_w = 1
        pygame.draw.rect(surf, border_c, (cx, card_y, card_w, card_h),
                         border_w, border_radius=4)

        # ── Name ────────────────────────────────────────────────────────
        name_c = color if (is_selected or is_hovered) else C_WHITE
        name = sfont.render(up.name, True, name_c)
        surf.blit(name, (cx + (card_w - name.get_width()) // 2, card_y + 8))

        # ── Description (word wrap) ─────────────────────────────────────
        desc_lines = _wrap_text(up.description, sfont, card_w - 10)
        for di, line in enumerate(desc_lines[:2]):
            ds = sfont.render(line, True, C_GREY)
            surf.blit(ds, (cx + 5, card_y + 30 + di * 16))

        # ── Level pips ──────────────────────────────────────────────────
        pip_y = card_y + 68
        for lv in range(up.max_level):
            px = cx + 10 + lv * 24
            filled = lv < level
            pip_color = color if filled else (40, 40, 55)
            pygame.draw.rect(surf, pip_color, (px, pip_y, 18, 10), border_radius=2)
            pygame.draw.rect(surf, C_WHITE, (px, pip_y, 18, 10), 1, border_radius=2)

        # ── Level text ──────────────────────────────────────────────────
        lv_text = f"Lv {level}/{up.max_level}"
        lv_surf = sfont.render(lv_text, True, C_WHITE)
        surf.blit(lv_surf, (cx + (card_w - lv_surf.get_width()) // 2, pip_y + 16))

        # ── Cost / maxed ─────────────────────────────────────────────────
        if is_maxed:
            cost_surf = sfont.render("MAXED", True, C_YELLOW)
        elif cost is not None:
            affordable = upgrade_mgr.credits >= cost
            cost_surf = sfont.render(f"Cost: {cost}", True, C_GREEN if affordable else C_RED)
        else:
            cost_surf = sfont.render("---", True, C_GREY)
        surf.blit(cost_surf, (cx + (card_w - cost_surf.get_width()) // 2, card_y + card_h - 28))

    # ── Navigation hint (updated to mention click interactions) ─────────────
    nav = sfont.render(
        "Click to select  ·  Click again to buy  ·  [ ESC ] Back",
        True, C_WHITE,
    )
    surf.blit(nav, (W // 2 - nav.get_width() // 2, card_y + card_h + 30))

    return {"cards": card_rects, "back": back_rect}


def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """Simple word-wrap: split on spaces, combine until width exceeds."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for w in words:
        test = f"{current} {w}".strip()
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines
