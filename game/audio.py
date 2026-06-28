"""Audio system for PYKILLER using real sound files."""

from __future__ import annotations

import logging
import random
import threading

import numpy as np
import pygame

from .audio_loader import AudioLoader
from .constants import SAMPLE_RATE
from .logger import get_logger


# ── Sound Pool ───────────────────────────────────────────────────────────────
class SoundPool:
    """Pool of pre-allocated sound instances to avoid overlapping issues.

    Uses a threading lock for safe concurrent access and checks channel
    busy state before reusing a slot, preventing premature cutoff.
    """

    def __init__(self, sound: pygame.mixer.Sound, pool_size: int) -> None:
        self.sound = sound
        self.pool_size = pool_size
        self.instances: list[pygame.mixer.Sound] = [sound.copy() for _ in range(pool_size)]
        self.current: int = 0
        self._volume: float = 1.0
        self._lock = threading.Lock()

    def play(self) -> None:
        """Play the next available instance in the pool.

        Scans forward from the current slot looking for a free channel.
        If all channels are busy, the oldest slot (current) is reused.
        """
        with self._lock:
            # Try to find a non-busy channel starting from current
            tried = 0
            idx = self.current
            while tried < self.pool_size:
                ch = self.instances[idx].get_num_channels()
                # get_num_channels > 0 means the sound is currently playing
                if ch == 0:
                    break  # found a free slot
                idx = (idx + 1) % self.pool_size
                tried += 1
            # If all busy, idx wraps back to self.current (oldest)
            self.instances[idx].play()
            self.current = (idx + 1) % self.pool_size

    def set_volume(self, volume: float) -> None:
        """Set volume on all pooled instances, clamped to [0, 1]."""
        volume = max(0.0, min(1.0, float(volume)))
        with self._lock:
            self._volume = volume
            for inst in self.instances:
                inst.set_volume(volume)

    def stop(self) -> None:
        """Stop all playing instances in the pool."""
        with self._lock:
            for inst in self.instances:
                inst.stop()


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


class LazySound:
    """A sound wrapper that defers generation until first play.

    This avoids the cost of generating procedural BGM layers at startup;
    they are only generated when first needed.
    """

    def __init__(self, factory) -> None:
        self._factory = factory
        self._sound: pygame.mixer.Sound | None = None

    def _ensure_loaded(self) -> pygame.mixer.Sound:
        if self._sound is None:
            self._sound = self._factory()
        return self._sound

    def play(self, loops: int = 0, maxtime: int = 0, fade_ms: int = 0) -> None:
        self._ensure_loaded().play(loops, maxtime, fade_ms)

    def stop(self) -> None:
        if self._sound is not None:
            self._sound.stop()

    def set_volume(self, volume: float) -> None:
        if self._sound is not None:
            self._sound.set_volume(volume)

    def get_volume(self) -> float:
        if self._sound is not None:
            return self._sound.get_volume()
        return 1.0

    @property
    def is_loaded(self) -> bool:
        return self._sound is not None


def build_sounds() -> dict[str, pygame.mixer.Sound | SoundPool | None]:
    """Build and load all game sounds using real audio files.
    
    Returns:
        Dictionary of sound names to Sound objects or SoundPools
    """
    logger = get_logger()
    
    try:
        # Try to load real audio files first
        loader = AudioLoader()
        sounds = loader.load_all_sounds()
        
        if loader.is_bgm_loaded():
            logger.info("Successfully loaded real audio files")
        else:
            logger.warning("Background music failed to load, using procedural fallback")
            
        return sounds
        
    except Exception as e:
        logger.error(f"Failed to load real audio files, falling back to procedural: {e}")
        # Fallback to procedural generation if real files fail
        return _build_procedural_sounds()


def _build_procedural_sounds() -> dict[str, pygame.mixer.Sound | SoundPool | None]:
    """Fallback procedural audio generation (original implementation).
    
    Returns:
        Dictionary of procedurally generated sounds
    """
    logger = get_logger()
    logger.debug("Using procedural audio generation as fallback")
    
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

    # ── Procedural BGM System (fallback only) ────────────────────────────────────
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
    
    # Layer 2: Rhythmic pulse/kick (wave 3+) -- LAZY
    def _make_bgm_drums() -> pygame.mixer.Sound:
        dur = 12.0
        t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
        sig = np.zeros(len(t))
        for i in range(16):
            beat_start = int(i * (dur * SAMPLE_RATE / 16))
            beat_dur = int(0.15 * SAMPLE_RATE)
            if beat_start + beat_dur < len(t):
                kt = t[beat_start:beat_start + beat_dur] - t[beat_start]
                freq = 150 * np.exp(-kt * 20)
                sig[beat_start:beat_start + beat_dur] += 0.4 * np.sin(2 * np.pi * freq * kt)
        return _make_sound(sig, 0.20)

    sounds["bgm_drums"] = LazySound(_make_bgm_drums)
    
    # Layer 3: High arpeggio pattern (wave 6+) -- LAZY
    def _make_bgm_arp() -> pygame.mixer.Sound:
        dur = 12.0
        t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
        sig = np.zeros(len(t))
        arp_freqs = [
            [440.0, 523.25, 659.25, 880.0],
            [349.23, 440.0, 523.25, 698.46],
            [523.25, 659.25, 783.99, 1046.50],
            [392.00, 493.88, 587.33, 783.99],
        ]
        for i, freqs in enumerate(arp_freqs):
            start = int(i * chord_dur * SAMPLE_RATE)
            end = int((i + 1) * chord_dur * SAMPLE_RATE)
            for j in range(16):
                note_start = start + int(j * (chord_dur * SAMPLE_RATE / 16))
                note_dur = int(0.8 * (chord_dur * SAMPLE_RATE / 16))
                if note_start + note_dur <= end:
                    nt = t[note_start:note_start + note_dur] - t[note_start]
                    freq = freqs[j % 4]
                    sig[note_start:note_start + note_dur] += 0.08 * np.sin(2 * np.pi * freq * nt)
        return _make_sound(sig, 0.12)

    sounds["bgm_arp"] = LazySound(_make_bgm_arp)
    
    # Layer 4: Boss theme -- LAZY
    def _make_bgm_boss() -> pygame.mixer.Sound:
        dur = 8.0
        t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
        boss_chords = [
            [110.0, 130.81, 164.81],
            [73.42, 87.31, 110.0],
            [82.41, 98.00, 123.47],
            [110.0, 130.81, 164.81],
        ]
        sig = np.zeros(len(t))
        boss_chord_dur = dur / 4
        for i, freqs in enumerate(boss_chords):
            start = int(i * boss_chord_dur * SAMPLE_RATE)
            end = int((i + 1) * boss_chord_dur * SAMPLE_RATE)
            ct = t[start:end] - t[start]
            for freq in freqs:
                detune = random.uniform(0.95, 1.05)
                sig[start:end] += 0.12 * np.sin(2 * np.pi * freq * detune * ct)
                sig[start:end] += 0.06 * np.sin(2 * np.pi * freq * 1.5 * detune * ct)
            root = freqs[0]
            for j in range(12):
                note_start = start + int(j * (boss_chord_dur * SAMPLE_RATE / 12))
                note_dur = int(0.6 * (boss_chord_dur * SAMPLE_RATE / 12))
                if note_start + note_dur <= end:
                    nt = t[note_start:note_start + note_dur] - t[note_start]
                    sig[note_start:note_start + note_dur] += 0.20 * np.sign(np.sin(2 * np.pi * root * nt))
        sig *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * t)
        return _make_sound(sig, 0.18)

    sounds["bgm_boss"] = LazySound(_make_bgm_boss)

    return sounds


def play(sounds: dict, name: str, volume: float = 1.0) -> None:
    """Play a sound by name with volume control.
    
    Args:
        sounds: Dictionary of sounds and sound pools
        name: Name of the sound to play
        volume: Volume level (0.0 to 1.0), clamped automatically
    """
    s = sounds.get(name)
    if s:
        volume = max(0.0, min(1.0, float(volume)))
        if isinstance(s, SoundPool):
            s.set_volume(volume)
            s.play()
        else:
            s.set_volume(volume)
            s.play()


def set_all_volumes(sounds: dict, volume: float) -> None:
    """Set volume for all sounds in the dictionary, including SoundPools.
    
    Args:
        sounds: Dictionary of sounds and sound pools
        volume: Volume level (0.0 to 1.0), clamped automatically
    """
    volume = max(0.0, min(1.0, float(volume)))
    for s in sounds.values():
        if s:
            if isinstance(s, SoundPool):
                s.set_volume(volume)
            else:
                s.set_volume(volume)


def is_real_bgm_loaded(sounds: dict) -> bool:
    """Check if real background music was loaded (not procedural).
    
    Args:
        sounds: Dictionary of sounds
        
    Returns:
        True if real background music is loaded, False otherwise
    """
    return sounds.get("bgm_loaded", False)
