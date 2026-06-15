"""Procedural audio generation for PYKILLER."""

from __future__ import annotations

import numpy as np
import pygame

from .constants import SAMPLE_RATE


def _make_sound(samples: np.ndarray, volume: float = 0.5) -> pygame.mixer.Sound:
    """Convert a float32 mono array [-1,1] into a pygame Sound."""
    s16 = (np.clip(samples, -1, 1) * volume * 32767).astype(np.int16)
    stereo = np.column_stack((s16, s16))
    return pygame.sndarray.make_sound(stereo)


def _envelope(t: np.ndarray, attack: float = 0.005, decay: float = 1.0) -> np.ndarray:
    env = np.exp(-t * decay)
    # quick attack ramp
    ramp = np.minimum(t / attack, 1.0)
    return env * ramp


def build_sounds() -> dict[str, pygame.mixer.Sound | None]:
    sounds: dict[str, pygame.mixer.Sound | None] = {}

    # shoot – short punchy blip
    dur = 0.07
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.sign(np.sin(2 * np.pi * 880 * t))  # square wave
    sounds["shoot"] = _make_sound(sig * _envelope(t, decay=30), 0.22)

    # enemy shoot – lower square
    dur = 0.09
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.sign(np.sin(2 * np.pi * 440 * t))
    sounds["eshoot"] = _make_sound(sig * _envelope(t, decay=20), 0.15)

    # explosion – pitched noise burst
    dur = 0.28
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1, 1, len(t))
    # add pitched component
    noise += 0.6 * np.sin(2 * np.pi * 90 * t)
    sounds["explode"] = _make_sound(noise * _envelope(t, decay=12), 0.5)

    # hurt – descending tone
    dur = 0.20
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 300 * np.exp(-t * 8)
    sig = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE)
    sounds["hurt"] = _make_sound(sig * _envelope(t, decay=8), 0.40)

    # game-over – descending chords
    dur = 0.8
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    notes = [220.0, 174.6, 146.8, 130.8]
    step = len(t) // len(notes)
    sig = np.zeros(len(t))
    for i, freq in enumerate(notes):
        sl = slice(i * step, (i + 1) * step)
        tt = t[sl] - t[sl][0]
        sig[sl] = np.sign(np.sin(2 * np.pi * freq * tt)) * np.exp(-tt * 5)
    sounds["gameover"] = _make_sound(sig, 0.50)

    # background drone – low ambient pad
    dur = 2.0
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = 0.50 * np.sin(2 * np.pi * 55 * t)
    sig += 0.30 * np.sin(2 * np.pi * 82.4 * t)
    sig += 0.20 * np.sin(2 * np.pi * 110 * t)
    # slow tremolo
    sig *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.4 * t)
    sounds["bgm"] = _make_sound(sig, 0.18)

    return sounds


def play(sounds: dict, name: str) -> None:
    s = sounds.get(name)
    if s:
        s.play()
