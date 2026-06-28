"""Volume control utilities for PYKILLER."""

from __future__ import annotations

import logging
from typing import Callable

from .logger import get_logger
from .validation import validate_volume


class VolumeController:
    """Centralized volume control with validation and clamping.
    
    Provides a single volume control with validation, automatic clamping to
    the 0.0-1.0 range, and callback notification system for reacting to volume changes.
    
    Attributes:
        _volume: Current volume value (0.0 to 1.0)
        _callbacks: List of functions to call when volume changes
        _logger: Logger instance for debugging
    """
    
    def __init__(self, initial_volume: float = 0.8) -> None:
        """Initialize volume controller with a starting volume.
        
        Args:
            initial_volume: Starting volume value (0.0 to 1.0)
            
        Raises:
            ValidationError: If initial_volume is invalid
        """
        self._volume = validate_volume(initial_volume, "initial volume")
        self._callbacks: list[Callable[[float], None]] = []
        self._logger = get_logger()
    
    @property
    def volume(self) -> float:
        """Get current volume value.
        
        Returns:
            Current volume between 0.0 and 1.0
        """
        return self._volume
    
    @volume.setter
    def volume(self, value: float) -> None:
        """Set volume with validation and notify callbacks.
        
        The volume will be clamped to the 0.0-1.0 range. All registered callbacks
        will be notified if the volume actually changes.
        
        Args:
            value: New volume value (will be clamped to 0.0-1.0)
            
        Raises:
            ValidationError: If value is invalid
        """
        old_volume = self._volume
        self._volume = validate_volume(value, "volume")
        
        if old_volume != self._volume:
            self._logger.debug(f"Volume changed from {old_volume:.2f} to {self._volume:.2f}")
            self._notify_callbacks()
    
    def increase(self, step: float = 0.1) -> None:
        """Increase volume by step amount.
        
        Args:
            step: Amount to increase volume by (default: 0.1)
            
        Raises:
            ValidationError: If step is invalid
        """
        self.volume = self._volume + step
    
    def decrease(self, step: float = 0.1) -> None:
        """Decrease volume by step amount.
        
        Args:
            step: Amount to decrease volume by (default: 0.1)
            
        Raises:
            ValidationError: If step is invalid
        """
        self.volume = self._volume - step
    
    def register_callback(self, callback: Callable[[float], None]) -> None:
        """Register a callback to be called when volume changes.
        
        Callbacks receive the new volume as their only parameter. They will be
        called every time the volume actually changes (not when set to the same value).
        
        Args:
            callback: Function that takes the new volume as parameter
            
        Example:
            controller.register_callback(lambda vol: print(f"Volume: {vol}"))
        """
        if callback not in self._callbacks:
            self._callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable[[float], None]) -> None:
        """Unregister a volume change callback.
        
        Args:
            callback: Callback to remove (no effect if not registered)
        """
        if callback in self._callbacks:
            self._callbacks.remove(callback)
    
    def _notify_callbacks(self) -> None:
        """Notify all registered callbacks of volume change.
        
        Callbacks that raise exceptions will be caught and logged, but won't
        prevent other callbacks from being called.
        """
        for callback in self._callbacks:
            try:
                callback(self._volume)
            except Exception as e:
                self._logger.error(f"Volume callback failed: {e}")
    
    def clamp(self, value: float) -> float:
        """Clamp a value to valid volume range without changing current volume.
        
        Args:
            value: Value to clamp
            
        Returns:
            Clamped value between 0.0 and 1.0
            
        Raises:
            ValidationError: If value is invalid
        """
        return validate_volume(value, "volume")


class StereoVolumeController:
    """Controller for separate SFX and music volumes.
    
    Manages two independent volume controllers for sound effects and music,
    with convenience methods for controlling both simultaneously.
    
    Attributes:
        sfx: VolumeController for sound effects
        music: VolumeController for music
        _logger: Logger instance for debugging
    """
    
    def __init__(self, sfx_volume: float = 0.8, music_volume: float = 0.8) -> None:
        """Initialize stereo volume controller.
        
        Args:
            sfx_volume: Initial SFX volume (0.0 to 1.0)
            music_volume: Initial music volume (0.0 to 1.0)
            
        Raises:
            ValidationError: If either volume is invalid
        """
        self.sfx = VolumeController(sfx_volume)
        self.music = VolumeController(music_volume)
        self._logger = get_logger()
    
    def increase_both(self, step: float = 0.1) -> None:
        """Increase both SFX and music volumes.
        
        Args:
            step: Amount to increase by (default: 0.1)
            
        Raises:
            ValidationError: If step is invalid
        """
        self.sfx.increase(step)
        self.music.increase(step)
        self._logger.debug(f"Both volumes increased by {step}")
    
    def decrease_both(self, step: float = 0.1) -> None:
        """Decrease both SFX and music volumes.
        
        Args:
            step: Amount to decrease by (default: 0.1)
            
        Raises:
            ValidationError: If step is invalid
        """
        self.sfx.decrease(step)
        self.music.decrease(step)
        self._logger.debug(f"Both volumes decreased by {step}")
    
    def set_both(self, volume: float) -> None:
        """Set both SFX and music volumes to the same value.
        
        Args:
            volume: Volume value for both (0.0 to 1.0)
            
        Raises:
            ValidationError: If volume is invalid
        """
        self.sfx.volume = volume
        self.music.volume = volume
        self._logger.debug(f"Both volumes set to {volume:.2f}")
    
    def get_sfx_volume(self) -> float:
        """Get current SFX volume.
        
        Returns:
            Current SFX volume between 0.0 and 1.0
        """
        return self.sfx.volume
    
    def get_music_volume(self) -> float:
        """Get current music volume.
        
        Returns:
            Current music volume between 0.0 and 1.0
        """
        return self.music.volume