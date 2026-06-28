"""Debug overlay and tools for development and testing.

Provides a toggle-able debug overlay that displays real-time game information
including FPS, entity counts, game state, and various debug toggles for
development and testing purposes.
"""

from __future__ import annotations

import pygame

from .constants import (
    C_GREEN, C_RED, C_WHITE, C_YELLOW, C_CYAN, H, W,
    FPS_GOOD_THRESHOLD, FPS_WARNING_THRESHOLD, FPS_HISTORY_SIZE,
)


class DebugOverlay:
    """Toggle-able debug information overlay for development.
    
    Displays real-time performance metrics, entity counts, game state information,
    and provides visual debugging tools like collision rectangle visualization
    and god mode for testing purposes.
    
    Attributes:
        enabled: Whether debug overlay is currently visible
        god_mode: Whether god mode (invincibility) is active
        show_colliders: Whether to draw collision rectangles
        fps_history: List of recent FPS measurements
        max_history_size: Maximum number of FPS measurements to store
    """

    __slots__ = ("enabled", "god_mode", "show_colliders", "fps_history", "max_history_size")

    def __init__(self) -> None:
        """Initialize debug overlay with default settings."""
        self.enabled: bool = False
        self.god_mode: bool = False
        self.show_colliders: bool = False
        self.fps_history: list[float] = []
        self.max_history_size = FPS_HISTORY_SIZE

    def toggle(self) -> None:
        """Toggle debug overlay visibility.
        
        Switches the debug overlay between visible and hidden states.
        """
        self.enabled = not self.enabled

    def toggle_god_mode(self) -> None:
        """Toggle god mode (player invincibility).
        
        When enabled, the player cannot take damage from enemies or bullets.
        Useful for testing game mechanics and difficult sections.
        """
        self.god_mode = not self.god_mode

    def toggle_colliders(self) -> None:
        """Toggle collision rectangle visualization.
        
        When enabled, draws the collision rectangles for all entities,
        helping debug collision detection issues.
        """
        self.show_colliders = not self.show_colliders

    def record_fps(self, fps: float) -> None:
        """Record an FPS measurement for averaging.
        
        Maintains a rolling window of FPS measurements to provide
        stable average FPS readings rather than fluctuating single-frame values.
        
        Args:
            fps: Current FPS measurement from pygame.time.Clock.get_fps()
        """
        self.fps_history.append(fps)
        if len(self.fps_history) > self.max_history_size:
            self.fps_history.pop(0)

    def draw(self, surf: pygame.Surface, sfont, game) -> None:
        """Draw debug information in the top-left corner.
        
        Displays FPS (color-coded by performance), entity counts, game state,
        and active debug toggles. Only draws when debug overlay is enabled.
        
        Args:
            surf: Surface to draw debug information on
            sfont: Small font for debug text
            game: Game instance to extract debug information from
        """
        if not self.enabled:
            return

        lines: list[tuple[str, tuple]] = []

        # FPS
        avg_fps = sum(self.fps_history) / len(self.fps_history) if self.fps_history else 0
        fps_color = C_GREEN if avg_fps >= FPS_GOOD_THRESHOLD else (C_YELLOW if avg_fps >= FPS_WARNING_THRESHOLD else C_RED)
        lines.append((f"FPS: {avg_fps:.0f}", fps_color))

        # Entity counts
        n_enemies = len(game.enemies)
        n_bullets = sum(1 for e in game.enemies for b in e.bullets)
        n_bullets += sum(1 for b in game.player.bullets)
        if game.boss and game.boss.alive:
            n_bullets += len(game.boss.bullets)
        n_particles = len(game.particles)
        n_powerups = len(game.powerups)
        lines.append((f"Enemies: {n_enemies}", C_WHITE))
        lines.append((f"Bullets: {n_bullets}", C_WHITE))
        lines.append((f"Particles: {n_particles}", C_WHITE))
        lines.append((f"Powerups: {n_powerups}", C_WHITE))

        # Game state
        lines.append((f"Wave: {game.wave_manager.current_wave}", C_CYAN))
        lines.append((f"Score: {game.score}", C_YELLOW))
        lines.append((f"Combo: {game.combo_count}x", C_YELLOW))
        lines.append((f"Difficulty: {game.config.difficulty.display_name}", C_CYAN))

        # Toggles
        if self.god_mode:
            lines.append(("GOD MODE", C_RED))
        if self.show_colliders:
            lines.append(("COLLIDERS ON", C_YELLOW))

        # Draw background
        line_h = 16
        bg_h = len(lines) * line_h + 8
        bg = pygame.Surface((180, bg_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 160))
        surf.blit(bg, (4, 4))

        # Draw lines
        for i, (text, color) in enumerate(lines):
            s = sfont.render(text, True, color)
            surf.blit(s, (8, 8 + i * line_h))

        # Draw keybind hints at bottom
        hints = sfont.render("F3:debug F4:god F5:rects F6:skip", True, (80, 80, 100))
        surf.blit(hints, (4, H - 18))

    def draw_colliders(self, surf: pygame.Surface, game) -> None:
        """Draw collision rectangles for all entities.
        
        Visualizes the collision detection system by drawing the collision
        rectangles for all entities in different colors:
        - Green: Player
        - Red: Enemies and boss
        - Yellow: Bullets
        - Cyan: Player bullets
        
        Args:
            surf: Surface to draw collision rectangles on
            game: Game instance containing entities to visualize
        """
        if not self.enabled or not self.show_colliders:
            return

        # Player
        pygame.draw.rect(surf, C_GREEN, game.player.rect(), 1)

        # Enemies
        for en in game.enemies:
            if en.hp > 0:
                pygame.draw.rect(surf, C_RED, en.rect(), 1)
                for b in en.bullets:
                    if b.alive:
                        pygame.draw.rect(surf, C_YELLOW, b.rect(), 1)

        # Boss
        if game.boss and game.boss.alive:
            pygame.draw.rect(surf, C_RED, game.boss.rect(), 1)
            for b in game.boss.bullets:
                if b.alive:
                    pygame.draw.rect(surf, C_YELLOW, b.rect(), 1)

        # Player bullets
        for b in game.player.bullets:
            if b.alive:
                pygame.draw.rect(surf, C_CYAN, b.rect(), 1)
