"""Local hot-seat co-op multiplayer for PYKILLER.

Two players share the keyboard:
  - Player 1: WASD + Space (existing bindings)
  - Player 2: Arrow keys + Right Shift / Return
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from .constants import P_START_Y, W, H


@dataclass(frozen=True)
class PlayerControls:
    """Key bindings for a single player."""
    left: int
    right: int
    up: int
    down: int
    shoot: int


# Default bindings
PLAYER1_CONTROLS = PlayerControls(
    left=pygame.K_a,
    right=pygame.K_d,
    up=pygame.K_w,
    down=pygame.K_s,
    shoot=pygame.K_SPACE,
)

PLAYER2_CONTROLS = PlayerControls(
    left=pygame.K_LEFT,
    right=pygame.K_RIGHT,
    up=pygame.K_UP,
    down=pygame.K_DOWN,
    shoot=pygame.K_RETURN,
)


class MultiplayerManager:
    """Manages local multi-player state.

    In single-player mode only player 0 exists.  In co-op, players 0 and 1
    each get their own controls and ship.
    """

    def __init__(self, num_players: int = 1) -> None:
        self._num_players = max(1, min(num_players, 2))
        self._controls: list[PlayerControls] = [PLAYER1_CONTROLS, PLAYER2_CONTROLS]

    @property
    def num_players(self) -> int:
        return self._num_players

    @num_players.setter
    def num_players(self, value: int) -> None:
        self._num_players = max(1, min(value, 2))

    def is_multiplayer(self) -> bool:
        return self._num_players > 1

    def toggle(self) -> None:
        """Toggle between 1P and 2P mode."""
        self._num_players = 2 if self._num_players == 1 else 1

    def get_controls(self, player_id: int = 0) -> PlayerControls:
        """Return the key bindings for *player_id*."""
        if player_id >= self._num_players:
            raise IndexError(f"Player {player_id} not active (num_players={self._num_players})")
        return self._controls[player_id]

    def get_player_start_x(self, player_id: int) -> float:
        """Return the starting X position for the given player."""
        if self._num_players == 1:
            return W / 2
        # Spread players horizontally
        margin = 120
        spacing = (W - 2 * margin) / max(1, self._num_players - 1)
        return margin + player_id * spacing

    def get_player_start_y(self, player_id: int) -> float:
        return P_START_Y

    def get_player_color(self, player_id: int) -> tuple[int, int, int]:
        """Distinct colour tint per player (for P2 ship drawing)."""
        if player_id == 0:
            return (0, 210, 255)  # cyan (default)
        return (0, 255, 130)  # green for P2

    def create_player(self, player_id: int, bullet_pool: "Any",
                      config: "Any" = None) -> "Any":
        """Create a :class:`~entities.Player` for *player_id*.

        The ship is placed at the co-op starting position.
        """
        from .entities import Player  # late import to avoid circular

        p = Player(bullet_pool, config)
        p.x = self.get_player_start_x(player_id)
        p.y = self.get_player_start_y(player_id)
        p._player_id = player_id  # tag for identification
        p._controls = self.get_controls(player_id)
        return p

    # ── input helpers ───────────────────────────────────────────────────

    @staticmethod
    def read_movement(keys: "Any", controls: PlayerControls) -> tuple[int, int]:
        """Return (dx, dy) from *keys* using *controls* bindings."""
        dx = dy = 0
        if keys[controls.left]:
            dx -= 1
        if keys[controls.right]:
            dx += 1
        if keys[controls.up]:
            dy -= 1
        if keys[controls.down]:
            dy += 1
        return dx, dy

    @staticmethod
    def is_shooting(keys: "Any", controls: PlayerControls) -> bool:
        return bool(keys[controls.shoot])
