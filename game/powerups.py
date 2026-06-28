"""Power-up system for PYKILLER."""

from __future__ import annotations

import math
import random

import pygame

from .constants import C_CYAN, C_GREEN, C_ORANGE, C_PURPLE, C_WHITE, ENTITY_BOUNDARY_MARGIN, H, W


class PowerUpType:
    """Power-up type identifiers."""
    SPREAD_SHOT = "spread_shot"
    SHIELD = "shield"
    HEALTH = "health"
    SPEED_BOOST = "speed_boost"
    # Weapon power-ups (swap weapon for a duration)
    WEAPON_SPREAD = "weapon_spread"
    WEAPON_PIERCING = "weapon_piercing"
    WEAPON_RAPID = "weapon_rapid"
    WEAPON_HOMING = "weapon_homing"


# Duration for weapon power-ups (30 seconds at 60 FPS)
WEAPON_POWERUP_DURATION = 30 * 60

# Power-up configurations
_POWERUP_CONFIG = {
    PowerUpType.SPREAD_SHOT: {
        "color": C_CYAN,
        "duration": 8 * 60,  # 8 seconds at 60 FPS
        "shape": "triangle",
    },
    PowerUpType.SHIELD: {
        "color": C_PURPLE,
        "duration": 0,  # Shield is one-time use, not timed
        "shape": "circle",
    },
    PowerUpType.HEALTH: {
        "color": C_GREEN,
        "duration": 0,  # Instant effect
        "shape": "square",
    },
    PowerUpType.SPEED_BOOST: {
        "color": C_ORANGE,
        "duration": 6 * 60,  # 6 seconds at 60 FPS
        "shape": "diamond",
    },
    PowerUpType.WEAPON_SPREAD: {
        "color": C_GREEN,
        "duration": WEAPON_POWERUP_DURATION,
        "shape": "star",
    },
    PowerUpType.WEAPON_PIERCING: {
        "color": C_PURPLE,
        "duration": WEAPON_POWERUP_DURATION,
        "shape": "star",
    },
    PowerUpType.WEAPON_RAPID: {
        "color": C_CYAN,
        "duration": WEAPON_POWERUP_DURATION,
        "shape": "star",
    },
    PowerUpType.WEAPON_HOMING: {
        "color": C_ORANGE,
        "duration": WEAPON_POWERUP_DURATION,
        "shape": "star",
    },
}


class PowerUp:
    """A collectible power-up that drifts downward."""

    __slots__ = ("x", "y", "type", "rotation", "active")

    def __init__(self, x: float, y: float, ptype: str) -> None:
        self.x = x
        self.y = y
        self.type = ptype
        self.rotation = random.uniform(0, 2 * math.pi)
        self.active = True

    @property
    def alive(self) -> bool:
        m = ENTITY_BOUNDARY_MARGIN
        return self.active and -m < self.x < W + m and -m < self.y < H + m

    def update(self) -> None:
        self.y += 1.5  # drift downward
        self.rotation += 0.05  # rotate

    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.x - 12, self.y - 12, 24, 24)

    def draw(self, surf: pygame.Surface) -> None:
        config = _POWERUP_CONFIG[self.type]
        color = config["color"]
        shape = config["shape"]

        # Draw rotating shape
        cx, cy = int(self.x), int(self.y)
        size = 10

        if shape == "triangle":
            # Rotating triangle
            points = []
            for i in range(3):
                angle = self.rotation + i * (2 * math.pi / 3)
                px = cx + math.cos(angle) * size
                py = cy + math.sin(angle) * size
                points.append((px, py))
            pygame.draw.polygon(surf, color, points)
            pygame.draw.polygon(surf, C_WHITE, points, 2)

        elif shape == "circle":
            # Pulsing circle
            pulse = 1 + 0.2 * math.sin(self.rotation * 2)
            radius = int(size * pulse)
            pygame.draw.circle(surf, color, (cx, cy), radius)
            pygame.draw.circle(surf, C_WHITE, (cx, cy), radius, 2)

        elif shape == "square":
            # Rotating square
            half = size
            corners = [
                (cx - half, cy - half),
                (cx + half, cy - half),
                (cx + half, cy + half),
                (cx - half, cy + half),
            ]
            rotated = []
            for px, py in corners:
                rx = cx + (px - cx) * math.cos(self.rotation) - (py - cy) * math.sin(self.rotation)
                ry = cy + (px - cx) * math.sin(self.rotation) + (py - cy) * math.cos(self.rotation)
                rotated.append((rx, ry))
            pygame.draw.polygon(surf, color, rotated)
            pygame.draw.polygon(surf, C_WHITE, rotated, 2)

        elif shape == "diamond":
            # Rotating diamond
            points = []
            for i in range(4):
                angle = self.rotation + i * (math.pi / 2)
                px = cx + math.cos(angle) * size
                py = cy + math.sin(angle) * size
                points.append((px, py))
            pygame.draw.polygon(surf, color, points)
            pygame.draw.polygon(surf, C_WHITE, points, 2)

        elif shape == "star":
            # 5-pointed rotating star (weapon power-ups)
            points = []
            for i in range(10):
                angle = self.rotation + i * (math.pi / 5)
                r = size if i % 2 == 0 else size * 0.45
                px = cx + math.cos(angle) * r
                py = cy + math.sin(angle) * r
                points.append((px, py))
            pygame.draw.polygon(surf, color, points)
            pygame.draw.polygon(surf, C_WHITE, points, 2)


def random_powerup_type() -> str:
    """Return a random power-up type with weighted probabilities."""
    weights = {
        PowerUpType.SPREAD_SHOT: 0.2,
        PowerUpType.SHIELD: 0.15,
        PowerUpType.HEALTH: 0.25,
        PowerUpType.SPEED_BOOST: 0.15,
        PowerUpType.WEAPON_SPREAD: 0.07,
        PowerUpType.WEAPON_PIERCING: 0.07,
        PowerUpType.WEAPON_RAPID: 0.06,
        PowerUpType.WEAPON_HOMING: 0.05,
    }
    types = list(weights.keys())
    probs = list(weights.values())
    return random.choices(types, weights=probs)[0]
