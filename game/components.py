"""Lightweight component composition layer for PYKILLER entities.

Rather than replacing the existing class hierarchy, this module adds a
*component bag* that each entity can carry.  Generic systems can iterate
over components without knowing the concrete entity type, while the
existing ``update`` / ``draw`` methods continue to work unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import pygame


# ── Component dataclasses ──────────────────────────────────────────────────────

@dataclass
class Position:
    """World-space position."""
    x: float = 0.0
    y: float = 0.0


@dataclass
class Velocity:
    """Linear velocity (pixels per frame)."""
    dx: float = 0.0
    dy: float = 0.0


@dataclass
class Health:
    """Current and maximum hit-points."""
    current: int = 1
    max: int = 1

    @property
    def alive(self) -> bool:
        return self.current > 0

    @property
    def ratio(self) -> float:
        return self.current / self.max if self.max else 0.0


@dataclass
class Renderable:
    """Rendering metadata for generic draw systems."""
    draw_fn: Callable[..., None] | None = None
    color: tuple[int, int, int] = (255, 255, 255)
    visible: bool = True


@dataclass
class Collidable:
    """Axis-aligned bounding box for collision checks."""
    width: int = 32
    height: int = 32
    group: str = "default"  # "player", "enemy", "bullet", "powerup", "boss"

    def rect(self, cx: float, cy: float) -> pygame.Rect:
        hw = self.width // 2
        hh = self.height // 2
        return pygame.Rect(cx - hw, cy - hh, self.width, self.height)


@dataclass
class AIComponent:
    """Behaviour hint for AI-driven entities."""
    behavior: str = "none"  # "homing", "zigzag", "stationary", "sweep"
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class PowerUpComponent:
    """Marks an entity as a collectible power-up."""
    powerup_type: str = ""
    duration_frames: int = 0


@dataclass
class ProjectileComponent:
    """Marks an entity as a projectile (bullet)."""
    owner: str = "player"  # "player" | "enemy" | "boss"
    damage: int = 1


# ── Component bag ──────────────────────────────────────────────────────────────

class ComponentBag:
    """Typed container of components attached to an entity.

    Provides type-safe access and iteration helpers.
    """

    def __init__(self) -> None:
        self._components: dict[type, Any] = {}

    def add(self, component: Any) -> None:
        """Attach a component (keyed by its class)."""
        self._components[type(component)] = component

    def remove(self, comp_type: type) -> None:
        self._components.pop(comp_type, None)

    def get(self, comp_type: type) -> Any | None:
        return self._components.get(comp_type)

    def has(self, comp_type: type) -> bool:
        return comp_type in self._components

    def has_all(self, *comp_types: type) -> bool:
        return all(ct in self._components for ct in comp_types)

    def __contains__(self, comp_type: type) -> bool:
        return comp_type in self._components

    def __iter__(self):
        return iter(self._components.values())

    def __len__(self) -> int:
        return len(self._components)

    def __repr__(self) -> str:
        names = [c.__name__ for c in self._components]
        return f"<ComponentBag {names}>"


# ── Entity registry ────────────────────────────────────────────────────────────

class EntityRegistry:
    """Tracks entities that carry a :class:`ComponentBag`.

    Provides queries by component type for generic systems.
    """

    def __init__(self) -> None:
        self._entities: list[Any] = []

    def register(self, entity: Any) -> None:
        """Add an entity that has a ``components`` attribute."""
        self._entities.append(entity)

    def unregister(self, entity: Any) -> None:
        try:
            self._entities.remove(entity)
        except ValueError:
            pass

    def clear(self) -> None:
        self._entities.clear()

    # ── queries ─────────────────────────────────────────────────────────

    def with_component(self, comp_type: type) -> list[Any]:
        """Return entities that have the given component type."""
        return [
            e for e in self._entities
            if hasattr(e, "components") and comp_type in e.components
        ]

    def with_all(self, *comp_types: type) -> list[Any]:
        """Return entities that have ALL of the given component types."""
        return [
            e for e in self._entities
            if hasattr(e, "components") and e.components.has_all(*comp_types)
        ]

    def __len__(self) -> int:
        return len(self._entities)

    def __iter__(self):
        return iter(self._entities)


# ── Helper: build standard component bags for existing entity types ────────────

def build_player_components(player: Any) -> ComponentBag:
    """Create a :class:`ComponentBag` for a :class:`~entities.Player`."""
    from .entities import Player  # late import to avoid circular
    bag = ComponentBag()
    bag.add(Position(player.x, player.y))
    bag.add(Health(player.hp, player.max_hp))
    bag.add(Collidable(width=36, height=44, group="player"))
    bag.add(Renderable(color=(0, 210, 255)))
    return bag


def build_enemy_components(enemy: Any) -> ComponentBag:
    """Create a :class:`ComponentBag` for any :class:`~entities.Enemy`."""
    bag = ComponentBag()
    bag.add(Position(enemy.x, enemy.y))
    bag.add(Velocity(dx=0.0, dy=enemy.speed))
    bag.add(Health(enemy.hp, enemy.hp))
    bag.add(Collidable(width=enemy._w, height=enemy._h, group="enemy"))
    bag.add(Renderable(color=enemy.color))
    behavior = "homing"
    if hasattr(enemy, "_zigzag_phase"):
        behavior = "zigzag"
    elif hasattr(enemy, "_stopped"):
        behavior = "stationary"
    bag.add(AIComponent(behavior=behavior))
    return bag


def build_boss_components(boss: Any) -> ComponentBag:
    """Create a :class:`ComponentBag` for a :class:`~waves.Boss`."""
    bag = ComponentBag()
    bag.add(Position(boss.x, boss.y))
    bag.add(Health(boss.hp, boss.max_hp))
    bag.add(Collidable(width=boss._w, height=boss._h, group="boss"))
    bag.add(Renderable(color=boss.color))
    bag.add(AIComponent(behavior="sweep"))
    return bag


def sync_components(entity: Any) -> None:
    """Sync component bag values back to the entity's own attributes.

    Call this after generic systems modify components so the entity's
    existing ``update`` / ``draw`` methods see the latest values.
    """
    bag: ComponentBag = getattr(entity, "components", None)
    if bag is None:
        return
    pos = bag.get(Position)
    if pos is not None:
        entity.x = pos.x
        entity.y = pos.y
    hp = bag.get(Health)
    if hp is not None and hasattr(entity, "hp"):
        entity.hp = hp.current
