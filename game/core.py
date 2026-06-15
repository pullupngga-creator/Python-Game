"""Core entry point – pygame initialisation and outer restart loop."""

from __future__ import annotations

import sys

import pygame

from .audio import build_sounds
from .config import GameConfig
from .constants import FPS, SAMPLE_RATE, TITLE, W, H
from .game import Game


def run_game(screen: pygame.Surface, clock: pygame.time.Clock,
             sounds: dict, fonts: dict) -> None:
    """Run one full play session using the Game class."""
    game = Game(screen, clock, sounds, fonts)
    game.run()


def main() -> None:
    """Entry point – initialise pygame and loop run_game forever."""
    pygame.init()
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)

    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    fonts = {
        "small": pygame.font.SysFont("monospace", 16, bold=True),
        "med": pygame.font.SysFont("monospace", 22, bold=True),
        "big": pygame.font.SysFont("monospace", 58, bold=True),
    }

    sounds = build_sounds()

    while True:  # outer loop = restart support
        run_game(screen, clock, sounds, fonts)
