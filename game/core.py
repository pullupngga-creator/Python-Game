"""Core entry point – pygame initialisation and outer restart loop."""

from __future__ import annotations

import os
import sys

import pygame

from .audio import build_sounds
from .config import GameConfig
from .constants import FPS, SAMPLE_RATE, TITLE, W, H, BASE_W, BASE_H, SCALE_X, SCALE_Y
from .events import EventBus
from .services import ServiceContainer
from .plugins import PluginRegistry
from .save_state import SaveStateManager
from .replay import ReplayRecorder
from .asset_pipeline import AssetPipeline
from .upgrades import UpgradeManager
from .game import Game


def _create_display() -> pygame.Surface:
    """Create the game window at the configured resolution.

    When the active resolution differs from the base design resolution
    (BASE_W x BASE_H), the window is created at the design size and
    ``pygame.display.set_mode`` with SCALED is used so the GPU handles
    the stretch to the actual resolution.
    """
    if W == BASE_W and H == BASE_H:
        return pygame.display.set_mode((W, H))
    # Use SCALED flag for integer-scaling when resolution differs
    return pygame.display.set_mode(
        (BASE_W, BASE_H), pygame.SCALED | pygame.RESIZABLE,
        vsync=1,
    )


def _build_service_container(sounds: dict, fonts: dict) -> ServiceContainer:
    """Wire up all shared services into a :class:`ServiceContainer`."""
    sc = ServiceContainer()

    # Event bus
    sc.register("event_bus", EventBus())

    # Plugin registry (pre-register defaults)
    registry = PluginRegistry()
    registry.register_defaults()
    sc.register("plugin_registry", registry)

    # Asset pipeline
    pipeline = AssetPipeline()
    for name, snd in sounds.items():
        if snd is not None and name != "bgm_loaded":
            pipeline.register_audio(name, snd)
    for key, font in fonts.items():
        pipeline._fonts[key] = font
    sc.register("asset_pipeline", pipeline)

    # Save / replay
    sc.register("save_state", SaveStateManager())
    sc.register("replay_recorder", ReplayRecorder())

    # Upgrade system
    sc.register("upgrades", UpgradeManager())

    return sc


def run_game(screen: pygame.Surface, clock: pygame.time.Clock,
             sounds: dict, fonts: dict, services: ServiceContainer) -> None:
    """Run one full play session using the Game class."""
    game = Game(screen, clock, sounds, fonts, services)
    game.run()


def main() -> None:
    """Entry point – initialise pygame and loop run_game forever."""
    pygame.init()
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)

    screen = _create_display()
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    fonts = {
        "small": pygame.font.SysFont("monospace", 16, bold=True),
        "med": pygame.font.SysFont("monospace", 22, bold=True),
        "big": pygame.font.SysFont("monospace", 58, bold=True),
    }

    sounds = build_sounds()
    services = _build_service_container(sounds, fonts)

    while True:  # outer loop = restart support
        run_game(screen, clock, sounds, fonts, services)
