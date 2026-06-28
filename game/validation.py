"""Input validation utilities for PYKILLER.

This module provides validation functions for common game inputs like
volumes, scores, and configuration values. All validation functions
raise ValidationError for invalid inputs and return validated/clamped
values for valid inputs.
"""

from __future__ import annotations

import logging
from typing import Any

from .logger import get_logger


class ValidationError(Exception):
    """Raised when input validation fails.
    
    This exception is raised when validation functions receive invalid
    input that cannot be automatically corrected (e.g., wrong types,
    out-of-range values that exceed reasonable bounds).
    """
    pass


def validate_volume(volume: float, name: str = "volume") -> float:
    """Validate and clamp volume values to valid range.
    
    Ensures the volume is a valid number and clamps it to the 0.0-1.0 range.
    Values outside this range are automatically clamped rather than raising errors.
    
    Args:
        volume: Volume value to validate (will be clamped to 0.0-1.0)
        name: Name of the volume parameter for error messages (default: "volume")
        
    Returns:
        Clamped volume value between 0.0 and 1.0
        
    Raises:
        ValidationError: If volume is not a number or is NaN
        
    Examples:
        >>> validate_volume(0.5)
        0.5
        >>> validate_volume(1.5)  # Automatically clamped
        1.0
        >>> validate_volume(-0.2)  # Automatically clamped
        0.0
    """
    logger = get_logger()
    
    # Check if volume is a number
    if not isinstance(volume, (int, float)):
        logger.warning(f"{name} must be a number, got {type(volume).__name__}")
        raise ValidationError(f"{name} must be a number")
    
    # Check for NaN
    if isinstance(volume, float) and volume != volume:  # NaN check
        logger.warning(f"{name} cannot be NaN")
        raise ValidationError(f"{name} cannot be NaN")
    
    # Clamp to valid range
    clamped = max(0.0, min(1.0, float(volume)))
    if clamped != volume:
        logger.debug(f"{name} clamped from {volume} to {clamped}")
    
    return clamped


def validate_score(score: Any, name: str = "score") -> int:
    """Validate score values.
    
    Ensures scores are non-negative integers within reasonable bounds.
    Unlike volume validation, scores that exceed reasonable bounds will
    raise errors rather than being clamped, as this may indicate data corruption.
    
    Args:
        score: Score value to validate
        name: Name of the score parameter for error messages (default: "score")
        
    Returns:
        Validated score as non-negative integer
        
    Raises:
        ValidationError: If score is invalid (not a number, negative, or exceeds bounds)
        
    Examples:
        >>> validate_score(100)
        100
        >>> validate_score(100.7)  # Converted to int
        100
        >>> validate_score(-10)  # Raises ValidationError
    """
    logger = get_logger()
    
    # Check if score is a number
    if not isinstance(score, (int, float)):
        logger.warning(f"{name} must be a number, got {type(score).__name__}")
        raise ValidationError(f"{name} must be a number")
    
    # Convert to int and check range
    int_score = int(score)
    if int_score < 0:
        logger.warning(f"{name} cannot be negative: {int_score}")
        raise ValidationError(f"{name} cannot be negative")
    
    if int_score > 1_000_000_000:  # Reasonable upper bound
        logger.warning(f"{name} exceeds reasonable bounds: {int_score}")
        raise ValidationError(f"{name} exceeds reasonable bounds")
    
    return int_score


def validate_difficulty_index(index: int, max_index: int, name: str = "difficulty index") -> int:
    """Validate difficulty selection index.
    
    Ensures the difficulty index is a valid integer and clamps it to the
    valid range for the available difficulty presets.
    
    Args:
        index: Difficulty index to validate
        max_index: Maximum valid index (typically len(presets) - 1)
        name: Name of the parameter for error messages (default: "difficulty index")
        
    Returns:
        Validated index clamped to valid range [0, max_index]
        
    Raises:
        ValidationError: If index is not an integer
        
    Examples:
        >>> validate_difficulty_index(1, 3)
        1
        >>> validate_difficulty_index(-1, 3)  # Clamped to minimum
        0
        >>> validate_difficulty_index(5, 3)  # Clamped to maximum
        3
    """
    logger = get_logger()
    
    if not isinstance(index, int):
        logger.warning(f"{name} must be an integer, got {type(index).__name__}")
        raise ValidationError(f"{name} must be an integer")
    
    if index < 0:
        clamped = 0
        logger.debug(f"{name} clamped from {index} to {clamped}")
        return clamped
    
    if index > max_index:
        clamped = max_index
        logger.debug(f"{name} clamped from {index} to {clamped}")
        return clamped
    
    return index


def validate_positive_int(value: Any, name: str = "value", max_value: int | None = None) -> int:
    """Validate positive integer values.
    
    Ensures values are non-negative integers, optionally checking against
    a maximum value. Useful for counts, timers, and similar game parameters.
    
    Args:
        value: Value to validate
        name: Name of the parameter for error messages (default: "value")
        max_value: Optional maximum value to enforce
        
    Returns:
        Validated positive integer
        
    Raises:
        ValidationError: If value is invalid (not a number, negative, or exceeds max)
        
    Examples:
        >>> validate_positive_int(5)
        5
        >>> validate_positive_int(5, max_value=10)
        5
        >>> validate_positive_int(15, max_value=10)  # Raises ValidationError
    """
    logger = get_logger()
    
    if not isinstance(value, (int, float)):
        logger.warning(f"{name} must be a number, got {type(value).__name__}")
        raise ValidationError(f"{name} must be a number")
    
    int_value = int(value)
    if int_value < 0:
        logger.warning(f"{name} cannot be negative: {int_value}")
        raise ValidationError(f"{name} cannot be negative")
    
    if max_value is not None and int_value > max_value:
        logger.warning(f"{name} exceeds maximum {max_value}: {int_value}")
        raise ValidationError(f"{name} exceeds maximum {max_value}")
    
    return int_value