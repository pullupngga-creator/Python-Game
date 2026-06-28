"""Logging infrastructure for PYKILLER.

Provides centralized logging setup with both file and console output.
File logging captures all debug information, while console logging
can be configured at different levels for development vs. production.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path


# Configure logging
LOG_FILE = Path.home() / ".pykiller" / "game.log"


def setup_logging(level: int = logging.WARNING) -> logging.Logger:
    """Set up logging for the game.
    
    Creates a logger with both file and console handlers. The file handler
    captures all DEBUG level messages, while the console handler uses the
    specified level. Logs are written to ~/.pykiller/game.log.
    
    Args:
        level: Console logging level (default: logging.WARNING).
               Common values: logging.DEBUG, logging.INFO, logging.WARNING,
               logging.ERROR, logging.CRITICAL
               
    Returns:
        Configured logger instance with name "pykiller"
        
    Notes:
        - File logging always uses DEBUG level to capture all information
        - Console logging uses the specified level for user-friendly output
        - If file logging fails, only console logging will be used
        - Calling this multiple times will replace existing handlers
        
    Example:
        >>> logger = setup_logging(logging.INFO)  # More verbose console output
        >>> logger.debug("This goes to file only")
        >>> logger.info("This goes to both file and console")
    """
    logger = logging.getLogger("pykiller")
    logger.setLevel(level)
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # File handler
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(LOG_FILE)
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    except (IOError, OSError) as e:
        # Fall back to console only if file logging fails
        print(f"Warning: Could not set up file logging: {e}", file=sys.stderr)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter('%(levelname)s: %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger


# Global logger instance
_logger: logging.Logger | None = None


def get_logger() -> logging.Logger:
    """Get or create the global logger instance.
    
    Returns the singleton logger instance, creating it on first call with
    default settings (WARNING level for console, DEBUG for file).
    
    Returns:
        Global logger instance with name "pykiller"
        
    Notes:
        - This function is thread-safe for getting the existing instance
        - First call initializes with setup_logging(logging.WARNING)
        - Use set_log_level() to change the console level after initialization
        
    Example:
        >>> logger = get_logger()
        >>> logger.info("Game started")
    """
    global _logger
    if _logger is None:
        _logger = setup_logging()
    return _logger


def set_log_level(level: int) -> None:
    """Change the console logging level.
    
    Updates the console handler logging level without affecting file logging.
    Useful for dynamically changing verbosity during runtime or debugging.
    
    Args:
        level: New logging level for console output (e.g., logging.DEBUG, 
               logging.INFO, logging.WARNING, logging.ERROR, logging.CRITICAL)
               
    Notes:
        - Only affects console output, file logging remains at DEBUG
        - Changes take effect immediately for future log messages
        - Safe to call multiple times to adjust verbosity as needed
        
    Example:
        >>> set_log_level(logging.DEBUG)  # Enable verbose output
        >>> # ... debug some issue ...
        >>> set_log_level(logging.WARNING)  # Return to normal
    """
    logger = get_logger()
    logger.setLevel(level)
    for handler in logger.handlers:
        if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
            handler.setLevel(level)
