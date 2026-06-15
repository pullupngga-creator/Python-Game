"""Procedural audio generation for PYKILLER."""

from __future__ import annotations

import random

import numpy as np
import pygame

from .constants import SAMPLE_RATE


# ── Sound Pool ───────────────────────────────────────────────────────────────
class SoundPool:
    """Pool of pre-allocated sound instances to avoid overlapping issues."""
    
    def __init__(self, sound: pygame.mixer.Sound, pool_size: int) -> None:
        self.sound = sound
        self.pool_size = pool_size
        self.instances = [sound.copy() for _ in range(pool_size)]
        self.current = 0
        self._volume = 1.0
    
    def play(self) -> None:
        """Play the next available instance in the pool."""
        self.instances[self.current].play()
        self.current = (self.current + 1) % self.pool_size

    def set_volume(self, volume: float) -> None:
        """Set volume on all pooled instances."""
        self._volume = volume
        for inst in self.instances:
            inst.set_volume(volume)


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


def build_sounds() -> dict[str, pygame.mixer.Sound | SoundPool | None]:
    sounds: dict[str, pygame.mixer.Sound | SoundPool | None] = {}

    # shoot – short punchy blip
    dur = 0.07
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.sign(np.sin(2 * np.pi * 880 * t))  # square wave
    shoot_sound = _make_sound(sig * _envelope(t, decay=30), 0.22)
    sounds["shoot"] = SoundPool(shoot_sound, 8)

    # enemy shoot – lower square
    dur = 0.09
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.sign(np.sin(2 * np.pi * 440 * t))
    eshoot_sound = _make_sound(sig * _envelope(t, decay=20), 0.15)
    sounds["eshoot"] = SoundPool(eshoot_sound, 4)

    # explosion – pitched noise burst
    dur = 0.28
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1, 1, len(t))
    # add pitched component
    noise += 0.6 * np.sin(2 * np.pi * 90 * t)
    explode_sound = _make_sound(noise * _envelope(t, decay=12), 0.5)
    sounds["explode"] = SoundPool(explode_sound, 6)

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

    # collect – rising pitch sweep
    dur = 0.15
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 440 * np.exp(t * 8)  # rising from 440Hz
    sig = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE)
    sounds["collect"] = _make_sound(sig * _envelope(t, decay=25), 0.35)

    # combo – rising pitch per kill
    dur = 0.08
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 550 * np.exp(t * 6)  # rising from 550Hz
    sig = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE)
    sounds["combo"] = _make_sound(sig * _envelope(t, decay=30), 0.30)

    # ── Layered BGM System ─────────────────────────────────────────────────────
    # Base BGM (12 seconds, looped) - Am - F - C - G progression
    dur = 12.0
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    
    # Chord progression: Am (A2, C3, E3), F (F2, A2, C3), C (C3, E3, G3), G (G2, B2, D3)
    # Each chord lasts 3 seconds (4 bars)
    chord_freqs = [
        [110.0, 130.81, 164.81],  # Am
        [87.31, 110.0, 130.81],  # F
        [130.81, 164.81, 196.00],  # C
        [98.00, 123.47, 146.83],  # G
    ]
    
    sig = np.zeros(len(t))
    chord_dur = dur / 4
    
    for i, freqs in enumerate(chord_freqs):
        start = int(i * chord_dur * SAMPLE_RATE)
        end = int((i + 1) * chord_dur * SAMPLE_RATE)
        ct = t[start:end] - t[start]
        
        # Pad layer (detuned oscillators)
        for freq in freqs:
            detune = random.uniform(0.98, 1.02)
            sig[start:end] += 0.15 * np.sin(2 * np.pi * freq * detune * ct)
        
        # Bass line (arpeggiated root notes)
        root = freqs[0]
        for j in range(8):  # 8 notes per chord
            note_start = start + int(j * (chord_dur * SAMPLE_RATE / 8))
            note_end = start + int((j + 0.8) * (chord_dur * SAMPLE_RATE / 8))
            if note_end <= end:
                nt = t[note_start:note_end] - t[note_start]
                sig[note_start:note_end] += 0.25 * np.sin(2 * np.pi * root * nt)
                # Add harmonic
                sig[note_start:note_end] += 0.10 * np.sin(2 * np.pi * root * 2 * nt)
    
    # Soft overall envelope
    sig *= 0.5 + 0.3 * np.sin(2 * np.pi * 0.1 * t)
    sounds["bgm_base"] = _make_sound(sig, 0.15)
    
    # Layer 2: Rhythmic pulse/kick (wave 3+)
    dur = 12.0
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.zeros(len(t))
    
    # Kick pattern - simple 4/4 beat
    for i in range(16):  # 16 beats
        beat_start = int(i * (dur * SAMPLE_RATE / 16))
        beat_dur = int(0.15 * SAMPLE_RATE)  # Short kick
        if beat_start + beat_dur < len(t):
            kt = t[beat_start:beat_start + beat_dur] - t[beat_start]
            # Pitch sweep kick
            freq = 150 * np.exp(-kt * 20)
            sig[beat_start:beat_start + beat_dur] += 0.4 * np.sin(2 * np.pi * freq * kt)
    
    sounds["bgm_drums"] = _make_sound(sig, 0.20)
    
    # Layer 3: High arpeggio pattern (wave 6+)
    dur = 12.0
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    sig = np.zeros(len(t))
    
    # Fast arpeggios following chord progression
    arp_freqs = [
        [440.0, 523.25, 659.25, 880.0],  # Am arpeggio
        [349.23, 440.0, 523.25, 698.46],  # F arpeggio
        [523.25, 659.25, 783.99, 1046.50],  # C arpeggio
        [392.00, 493.88, 587.33, 783.99],  # G arpeggio
    ]
    
    for i, freqs in enumerate(arp_freqs):
        start = int(i * chord_dur * SAMPLE_RATE)
        end = int((i + 1) * chord_dur * SAMPLE_RATE)
        
        # 16th note arpeggios
        for j in range(16):
            note_start = start + int(j * (chord_dur * SAMPLE_RATE / 16))
            note_dur = int(0.8 * (chord_dur * SAMPLE_RATE / 16))
            if note_start + note_dur <= end:
                nt = t[note_start:note_start + note_dur] - t[note_start]
                freq = freqs[j % 4]
                sig[note_start:note_start + note_dur] += 0.08 * np.sin(2 * np.pi * freq * nt)
    
    sounds["bgm_arp"] = _make_sound(sig, 0.12)
    
    # Layer 4: Boss theme (minor key, faster, tense)
    dur = 8.0  # Shorter, faster loop
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    
    # Darker progression: Am - Dm - Em - Am
    boss_chords = [
        [110.0, 130.81, 164.81],  # Am
        [73.42, 87.31, 110.0],  # Dm
        [82.41, 98.00, 123.47],  # Em
        [110.0, 130.81, 164.81],  # Am
    ]
    
    sig = np.zeros(len(t))
    boss_chord_dur = dur / 4
    
    for i, freqs in enumerate(boss_chords):
        start = int(i * boss_chord_dur * SAMPLE_RATE)
        end = int((i + 1) * boss_chord_dur * SAMPLE_RATE)
        ct = t[start:end] - t[start]
        
        # Darker, detuned pad
        for freq in freqs:
            detune = random.uniform(0.95, 1.05)
            sig[start:end] += 0.12 * np.sin(2 * np.pi * freq * detune * ct)
            # Add dissonant harmonic
            sig[start:end] += 0.06 * np.sin(2 * np.pi * freq * 1.5 * detune * ct)
        
        # Faster, more aggressive bass
        root = freqs[0]
        for j in range(12):  # 12 notes per chord (triplets)
            note_start = start + int(j * (boss_chord_dur * SAMPLE_RATE / 12))
            note_dur = int(0.6 * (boss_chord_dur * SAMPLE_RATE / 12))
            if note_start + note_dur <= end:
                nt = t[note_start:note_start + note_dur] - t[note_start]
                sig[note_start:note_start + note_dur] += 0.20 * np.sign(np.sin(2 * np.pi * root * nt))  # Square wave bass
    
    # Tense tremolo
    sig *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * t)
    sounds["bgm_boss"] = _make_sound(sig, 0.18)

    return sounds


def play(sounds: dict, name: str, volume: float = 1.0) -> None:
    s = sounds.get(name)
    if s:
        if isinstance(s, SoundPool):
            s.play()
        else:
            s.set_volume(volume)
            s.play()


def set_all_volumes(sounds: dict, volume: float) -> None:
    """Set volume for all sounds in the dictionary, including SoundPools."""
    for s in sounds.values():
        if s:
            s.set_volume(volume)
