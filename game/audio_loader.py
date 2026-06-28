"""Audio file loader for PYKILLER using real sound files."""

from __future__ import annotations

import logging
from pathlib import Path

import pygame

from .logger import get_logger


# Sound file paths
SOUNDS_DIR = Path(__file__).parent.parent / "assets" / "sounds"


class AudioLoader:
    """Loads and manages real audio files for the game."""
    
    def __init__(self) -> None:
        """Initialize the audio loader."""
        self._logger = get_logger()
        self._sounds: dict[str, pygame.mixer.Sound | None] = {}
        self._sound_pools: dict[str, object] = {}
    
    def load_all_sounds(self) -> dict[str, object]:
        """Load all game sound files.
        
        Returns:
            Dictionary of sound names to Sound objects or SoundPools
        """
        self._logger.info("Loading audio files...")
        
        # Load sound effects from WAV files (pygame.mixer.Sound supports WAV)
        self._load_sound("shoot", "laser_sound1.wav", pool_size=8)
        self._load_sound("explode", "explosion_sound.wav", pool_size=6)
        
        # Load background music - try pygame.mixer.Sound first for better WAV support
        self._load_bgm_as_sound("bg_sound.wav")
        
        # Keep procedural sounds for effects not yet replaced
        self._add_procedural_sounds()
        
        return self._get_sounds_dict()
    
    def _load_sound(self, name: str, filename: str, pool_size: int = 4) -> None:
        """Load a sound effect and create a sound pool for it.
        
        Args:
            name: Internal name for the sound
            filename: Name of the sound file
            pool_size: Number of instances in the sound pool
        """
        from .audio import SoundPool as _SoundPool  # late import avoids circular dependency
        sound_path = SOUNDS_DIR / filename
        try:
            sound = pygame.mixer.Sound(sound_path)
            self._sound_pools[name] = _SoundPool(sound, pool_size)
            self._logger.debug(f"Loaded sound: {name} from {filename}")
        except (pygame.error, FileNotFoundError, IOError) as e:
            self._logger.error(f"Failed to load sound {name} from {filename}: {e}")
            self._sound_pools[name] = None
    
    def _load_bgm_as_sound(self, filename: str) -> None:
        """Load background music as a regular Sound object.
        
        This is more reliable than pygame.mixer.music for WAV files,
        especially for large files.
        
        Args:
            filename: Name of the background music file
        """
        bgm_path = SOUNDS_DIR / filename
        try:
            sound = pygame.mixer.Sound(bgm_path)
            self._sounds["bgm_base"] = sound
            self._sounds["bgm_loaded"] = True
            self._logger.info(f"Loaded background music as Sound from {filename}")
        except (pygame.error, FileNotFoundError, IOError) as e:
            self._logger.error(f"Failed to load background music from {filename}: {e}")
            self._sounds["bgm_loaded"] = False

    def _load_bgm(self, filename: str) -> None:
        """Load background music file using pygame.mixer.music (legacy method).
        
        Args:
            filename: Name of the background music file
        """
        bgm_path = SOUNDS_DIR / filename
        try:
            pygame.mixer.music.load(bgm_path)
            self._sounds["bgm_loaded"] = True
            self._logger.info(f"Loaded background music from {filename}")
        except (pygame.error, FileNotFoundError, IOError) as e:
            self._logger.error(f"Failed to load background music from {filename}: {e}")
            self._sounds["bgm_loaded"] = False
    
    def _add_procedural_sounds(self) -> None:
        """Add procedural sound generation for sounds not yet replaced with files.
        
        This maintains compatibility with existing procedural audio for effects
        that don't have real files yet.
        """
        from .audio import _build_procedural_sounds as build_procedural_sounds
        
        try:
            procedural_sounds = build_procedural_sounds()
            # Add procedural sounds that aren't already loaded from files
            for key, sound in procedural_sounds.items():
                if key not in self._sound_pools and key not in self._sounds:
                    if key.startswith("bgm_"):
                        self._sounds[key] = sound
                    else:
                        self._sound_pools[key] = sound
                    self._logger.debug(f"Added procedural sound: {key}")
        except Exception as e:
            self._logger.error(f"Failed to generate procedural sounds: {e}")
    
    def _get_sounds_dict(self) -> dict[str, pygame.mixer.Sound | None]:
        """Build the final sounds dictionary.
        
        Returns:
            Dictionary combining loaded sounds and sound pools
        """
        sounds_dict: dict[str, pygame.mixer.Sound | None] = {}
        
        # Add sound pools
        for name, pool in self._sound_pools.items():
            sounds_dict[name] = pool
        
        # Add other sounds
        for name, sound in self._sounds.items():
            if name != "bgm_loaded":  # Skip the flag
                sounds_dict[name] = sound
        
        return sounds_dict
    
    def is_bgm_loaded(self) -> bool:
        """Check if background music was successfully loaded.
        
        Returns:
            True if background music file is loaded, False otherwise
        """
        return self._sounds.get("bgm_loaded", False)


