"""Unified input abstraction for keyboard and gamepad controllers."""

from __future__ import annotations

from typing import Any

import pygame


# Analog stick deadzone – values below this are treated as 0
_DEADZONE = 0.15

# Named action → keyboard key mapping
_ACTION_KEYS: dict[str, list[int]] = {
    "pause":    [pygame.K_p, pygame.K_ESCAPE],
    "confirm":  [pygame.K_SPACE, pygame.K_RETURN],
    "cancel":   [pygame.K_ESCAPE, pygame.K_q],
    "quit":     [pygame.K_q, pygame.K_ESCAPE],
    "restart":  [pygame.K_r],
    "left":     [pygame.K_LEFT, pygame.K_a],
    "right":    [pygame.K_RIGHT, pygame.K_d],
    "up":       [pygame.K_UP, pygame.K_w],
    "down":     [pygame.K_DOWN, pygame.K_s],
    "shoot":    [pygame.K_SPACE],
    "continue": [pygame.K_c],
    "multiplayer": [pygame.K_m],
    "upgrades": [pygame.K_u],
}

# Gamepad button indices (standard Xbox / generic mapping)
_GP_A = 0       # confirm / shoot
_GP_B = 1       # cancel / back
_GP_X = 2       # (unused)
_GP_Y = 3       # (unused)
_GP_START = 7   # pause
_GP_BACK = 6    # back / cancel

# Gamepad D-pad hat index
_GP_HAT = 0


def _apply_deadzone(value: float) -> float:
    """Zero out analog values within the deadzone."""
    return 0.0 if abs(value) < _DEADZONE else value


class InputManager:
    """Unified keyboard + gamepad input layer.

    Movement is returned as floats in [-1, 1] for analog support.
    One-shot actions use ``is_pressed`` which reads the keyboard state
    (gamepad buttons can also be checked via ``is_action``).
    """

    def __init__(self) -> None:
        self._gamepad: pygame.joystick.Joystick | None = None
        self._detect_gamepad()

    # ── gamepad detection ──────────────────────────────────────────────────────

    def _detect_gamepad(self) -> None:
        """Initialise the first available gamepad (if any)."""
        try:
            pygame.joystick.init()
        except Exception:
            return
        if pygame.joystick.get_count() > 0:
            try:
                self._gamepad = pygame.joystick.Joystick(0)
                self._gamepad.init()
            except Exception:
                self._gamepad = None

    def handle_event(self, ev: pygame.event.Event) -> None:
        """Call from the event loop to support hot-plug."""
        if ev.type == pygame.JOYDEVICEADDED:
            if self._gamepad is None:
                try:
                    self._gamepad = pygame.joystick.Joystick(ev.device_index)
                    self._gamepad.init()
                except Exception:
                    self._gamepad = None
        elif ev.type == pygame.JOYDEVICEREMOVED:
            self._gamepad = None
            # Re-detect remaining gamepads
            self._detect_gamepad()

    @property
    def has_gamepad(self) -> bool:
        return self._gamepad is not None

    # ── movement ───────────────────────────────────────────────────────────────

    def get_movement(self) -> tuple[float, float]:
        """Return ``(dx, dy)`` in the range [-1, 1].

        Keyboard returns digital (-1, 0, or 1) values.
        Gamepad returns analog values with deadzone applied.
        Both are combined (OR'd) so either device works.
        """
        keys = pygame.key.get_pressed()

        # Keyboard (digital)
        kx = 0.0
        ky = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            kx -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            kx += 1.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            ky -= 1.0
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            ky += 1.0

        if self._gamepad is None:
            return kx, ky

        # Gamepad analog stick
        try:
            gx = _apply_deadzone(self._gamepad.get_axis(0))
            gy = _apply_deadzone(self._gamepad.get_axis(1))
        except Exception:
            gx = gy = 0.0

        # Gamepad D-pad (hat)
        try:
            hat = self._gamepad.get_hat(_GP_HAT)
            if hat[0] < 0:
                gx = -1.0
            elif hat[0] > 0:
                gx = 1.0
            if hat[1] > 0:
                gy = -1.0  # hat y is inverted (up = +1 on hat, but we want up = -1)
            elif hat[1] < 0:
                gy = 1.0
        except Exception:
            pass

        # Combine: prefer the larger magnitude (analog vs digital)
        dx = gx if abs(gx) > abs(kx) else kx
        dy = gy if abs(gy) > abs(ky) else ky
        return dx, dy

    # ── shooting ───────────────────────────────────────────────────────────────

    def is_shooting(self) -> bool:
        """Return True while the fire button is held."""
        keys = pygame.key.get_pressed()
        if keys[pygame.K_SPACE]:
            return True
        if self._gamepad is not None:
            try:
                if self._gamepad.get_button(_GP_A):
                    return True
                if self._gamepad.get_button(_GP_X):
                    return True
            except Exception:
                pass
        return False

    # ── one-shot actions ────────────────────────────────────────────────────────

    def is_pressed(self, action: str) -> bool:
        """Return True if a named action is active (keyboard OR gamepad).

        For use with ``KEYDOWN`` event handling – call ``is_action_pressed``
        from the event handler for proper edge detection.
        """
        keys = pygame.key.get_pressed()
        for k in _ACTION_KEYS.get(action, []):
            if keys[k]:
                return True

        if self._gamepad is not None:
            try:
                if action in ("confirm", "shoot"):
                    return self._gamepad.get_button(_GP_A)
                if action in ("cancel", "quit"):
                    return self._gamepad.get_button(_GP_B)
                if action == "pause":
                    return self._gamepad.get_button(_GP_START)
            except Exception:
                pass
        return False

    def action_from_event(self, ev: pygame.event.Event) -> str | None:
        """Return the action name for a KEYDOWN or gamepad BUTTONDOWN event.

        Useful for dispatching one-shot actions in the event loop.
        """
        if ev.type == pygame.KEYDOWN:
            for action, key_list in _ACTION_KEYS.items():
                if ev.key in key_list:
                    return action
        elif ev.type == pygame.JOYBUTTONDOWN:
            btn = ev.button
            if btn == _GP_A:
                return "confirm"
            if btn == _GP_B:
                return "cancel"
            if btn == _GP_START:
                return "pause"
        return None
