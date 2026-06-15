"""Audio manager with per-category volume controls."""

from __future__ import annotations

import pygame

from .audio import play, set_all_volumes, SoundPool


class AudioManager:
    """Centralised audio management with separate SFX and Music volumes."""

    def __init__(self, sounds: dict, sfx_volume: float = 0.8,
                 music_volume: float = 0.8) -> None:
        self.sounds = sounds
        self.sfx_volume = sfx_volume
        self.music_volume = music_volume

        # BGM layer references
        self.bgm_base = sounds.get("bgm_base")
        self.bgm_drums = sounds.get("bgm_drums")
        self.bgm_arp = sounds.get("bgm_arp")
        self.bgm_boss = sounds.get("bgm_boss")

        # Layer state
        self.drums_playing = False
        self.arp_playing = False
        self.boss_playing = False

        # Start base BGM
        if self.bgm_base:
            self.bgm_base.set_volume(self.music_volume)
            self.bgm_base.play(-1)

    # ── SFX ───────────────────────────────────────────────────────────────

    def play_sfx(self, name: str) -> None:
        """Play a sound effect at the current SFX volume."""
        play(self.sounds, name, self.sfx_volume)

    def set_sfx_volume(self, vol: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, vol))
        # Update all non-BGM sounds
        for key, s in self.sounds.items():
            if key.startswith("bgm_"):
                continue
            if s:
                s.set_volume(self.sfx_volume)

    # ── Music ─────────────────────────────────────────────────────────────

    def set_music_volume(self, vol: float) -> None:
        self.music_volume = max(0.0, min(1.0, vol))
        for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
            if s:
                s.set_volume(self.music_volume)

    def start_base_bgm(self) -> None:
        """Start/restart the base BGM loop."""
        if self.bgm_base:
            self.bgm_base.set_volume(self.music_volume)
            self.bgm_base.play(-1)

    def update_bgm_layers(self, current_wave: int,
                          boss_alive: bool, boss_incoming: bool) -> None:
        """Manage layered BGM based on wave state."""
        is_boss = (current_wave % 5 == 0) and boss_incoming

        if is_boss and boss_alive:
            if not self.boss_playing and self.bgm_boss:
                self.bgm_boss.set_volume(self.music_volume)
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
            # Drums (wave 3+)
            if current_wave >= 3:
                if not self.drums_playing and self.bgm_drums:
                    self.bgm_drums.set_volume(self.music_volume)
                    self.bgm_drums.play(-1)
                    self.drums_playing = True
            elif self.drums_playing and self.bgm_drums:
                self.bgm_drums.stop()
                self.drums_playing = False
            # Arp (wave 6+)
            if current_wave >= 6:
                if not self.arp_playing and self.bgm_arp:
                    self.bgm_arp.set_volume(self.music_volume)
                    self.bgm_arp.play(-1)
                    self.arp_playing = True
            elif self.arp_playing and self.bgm_arp:
                self.bgm_arp.stop()
                self.arp_playing = False

    def pause_music(self) -> None:
        """Mute all BGM layers (for pause screen)."""
        for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
            if s:
                s.set_volume(0)

    def resume_music(self) -> None:
        """Restore BGM layer volumes after un-pause."""
        for s in (self.bgm_base, self.bgm_drums, self.bgm_arp, self.bgm_boss):
            if s:
                s.set_volume(self.music_volume)

    def stop_all(self) -> None:
        """Stop all BGM layers completely."""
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
