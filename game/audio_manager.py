"""Audio manager with per-category volume controls."""

from __future__ import annotations

import logging
import pygame

from .audio import is_real_bgm_loaded, play, set_all_volumes, SoundPool
from .constants import BOSS_WAVE_INTERVAL, DRUMS_WAVE_THRESHOLD, ARP_WAVE_THRESHOLD
from .logger import get_logger
from .volume_utils import StereoVolumeController


class AudioManager:
    """Centralised audio management with separate SFX and Music volumes.
    
    Supports both real audio files and procedural audio generation.
    Real background music uses pygame.mixer.music for proper looping.
    """

    def __init__(self, sounds: dict, sfx_volume: float = 0.8,
                 music_volume: float = 0.8) -> None:
        self.sounds = sounds
        self.volume_controller = StereoVolumeController(sfx_volume, music_volume)
        self._logger = get_logger()

        # Check if real BGM is loaded
        self.using_real_bgm = is_real_bgm_loaded(sounds)

        # BGM layer references (for procedural fallback)
        self.bgm_base = sounds.get("bgm_base")
        self.bgm_drums = sounds.get("bgm_drums")
        self.bgm_arp = sounds.get("bgm_arp")
        self.bgm_boss = sounds.get("bgm_boss")

        # Layer state (for procedural fallback)
        self.drums_playing = False
        self.arp_playing = False
        self.boss_playing = False

        # Start background music
        if self.using_real_bgm:
            self._start_real_bgm()
        elif self.bgm_base:
            self._start_procedural_bgm()

    def _start_real_bgm(self) -> None:
        """Start real background music using pygame.mixer.Sound."""
        try:
            if self.bgm_base:
                vol = max(0.0, min(1.0, self.volume_controller.get_music_volume()))
                self.bgm_base.set_volume(vol)
                self.bgm_base.play(-1)  # Loop indefinitely
                self._logger.info(f"Started real background music with volume {vol}")
            else:
                self._logger.warning("No background music sound object available")
                self.using_real_bgm = False
        except pygame.error as e:
            self._logger.error(f"Failed to start real background music: {e}")
            self.using_real_bgm = False

    def _start_procedural_bgm(self) -> None:
        """Start procedural background music (fallback)."""
        if self.bgm_base:
            vol = max(0.0, min(1.0, self.volume_controller.get_music_volume()))
            self.bgm_base.set_volume(vol)
            self.bgm_base.play(-1)
            self._logger.debug("Started procedural background music")

    # ── SFX ───────────────────────────────────────────────────────────────

    def play_sfx(self, name: str) -> None:
        """Play a sound effect at the current SFX volume.
        
        Args:
            name: Name of the sound effect to play
        """
        play(self.sounds, name, self.volume_controller.get_sfx_volume())

    def set_sfx_volume(self, vol: float) -> None:
        """Set SFX volume.
        
        Args:
            vol: Volume level (0.0 to 1.0), clamped automatically
        """
        vol = max(0.0, min(1.0, float(vol)))
        self.volume_controller.sfx.volume = vol
        # Update all non-BGM sounds
        clamped_vol = self.volume_controller.get_sfx_volume()
        for key, s in self.sounds.items():
            if key.startswith("bgm_"):
                continue
            if s:
                s.set_volume(clamped_vol)

    # ── Music ─────────────────────────────────────────────────────────────

    def set_music_volume(self, vol: float) -> None:
        """Set music volume.
        
        Args:
            vol: Volume level (0.0 to 1.0), clamped automatically
        """
        vol = max(0.0, min(1.0, float(vol)))
        self.volume_controller.music.volume = vol
        
        clamped = self.volume_controller.get_music_volume()
        if self.using_real_bgm:
            pygame.mixer.music.set_volume(clamped)
        else:
            for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
                if s:
                    s.set_volume(clamped)

    def start_base_bgm(self) -> None:
        """Start/restart the base BGM loop."""
        if self.using_real_bgm:
            self._start_real_bgm()
        elif self.bgm_base:
            self._start_procedural_bgm()

    def update_bgm_layers(self, current_wave: int,
                          boss_alive: bool, boss_incoming: bool) -> None:
        """Manage layered BGM based on wave state.
        
        For real BGM, this is a no-op since the single track loops continuously.
        For procedural BGM, manages layers based on wave progression.
        
        Args:
            current_wave: Current wave number
            boss_alive: Whether boss is currently alive
            boss_incoming: Whether boss is incoming
        """
        if self.using_real_bgm:
            # Real BGM doesn't have layers - single track loops continuously
            return
        
        is_boss = (current_wave % BOSS_WAVE_INTERVAL == 0) and boss_incoming

        if is_boss and boss_alive:
            if not self.boss_playing and self.bgm_boss:
                self.bgm_boss.set_volume(self.volume_controller.get_music_volume())
                self.bgm_boss.play(-1)
                self.boss_playing = True
                if self.drums_playing and self.bgm_drums:
                    self.bgm_drums.stop()
                    self.drums_playing = False
                if self.arp_playing and self.bgm_arp:
                    self.bgm_arp.stop()
                    self.arp_playing = False
        else:
            if self.boss_playing and self.bgm_boss:
                self.bgm_boss.stop()
                self.boss_playing = False
            # Drums (wave threshold+)
            if current_wave >= DRUMS_WAVE_THRESHOLD:
                if not self.drums_playing and self.bgm_drums:
                    self.bgm_drums.set_volume(self.volume_controller.get_music_volume())
                    self.bgm_drums.play(-1)
                    self.drums_playing = True
            elif self.drums_playing and self.bgm_drums:
                self.bgm_drums.stop()
                self.drums_playing = False
            # Arp (wave threshold+)
            if current_wave >= ARP_WAVE_THRESHOLD:
                if not self.arp_playing and self.bgm_arp:
                    self.bgm_arp.set_volume(self.volume_controller.get_music_volume())
                    self.bgm_arp.play(-1)
                    self.arp_playing = True
            elif self.arp_playing and self.bgm_arp:
                self.bgm_arp.stop()
                self.arp_playing = False

    def pause_music(self) -> None:
        """Mute all BGM layers (for pause screen)."""
        if self.using_real_bgm:
            if self.bgm_base:
                self.bgm_base.set_volume(0)
        else:
            for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
                if s:
                    s.set_volume(0)

    def resume_music(self) -> None:
        """Restore BGM layer volumes after un-pause."""
        if self.using_real_bgm:
            if self.bgm_base:
                self.bgm_base.set_volume(self.volume_controller.get_music_volume())
        else:
            for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
                if s:
                    s.set_volume(self.volume_controller.get_music_volume())

    def stop_all(self) -> None:
        """Stop all BGM layers completely."""
        if self.using_real_bgm:
            if self.bgm_base:
                self.bgm_base.stop()
        else:
            for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
                if s:
                    s.stop()
            self.drums_playing = False
            self.arp_playing = False
            self.boss_playing = False

    def reset_layers(self) -> None:
        """Reset layer tracking (call when starting a new game)."""
        self.stop_all()
        self.drums_playing = False
        self.arp_playing = False
        self.boss_playing = False
        
        # Restart background music for new game
        if self.using_real_bgm:
            self._start_real_bgm()
        elif self.bgm_base:
            self._start_procedural_bgm()
