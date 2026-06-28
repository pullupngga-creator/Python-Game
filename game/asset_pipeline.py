"""Separated asset management pipeline for PYKILLER.

Centralises loading of audio files, surfaces, and fonts with
lazy/procedural fallback strategies so that game logic is decoupled
from the details of *how* each asset is obtained.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

import pygame

from .logger import get_logger


class AssetStats:
    """Lightweight loading statistics."""
    __slots__ = ("total", "loaded", "failed", "fallback", "elapsed_ms")

    def __init__(self) -> None:
        self.total = 0
        self.loaded = 0
        self.failed = 0
        self.fallback = 0
        self.elapsed_ms = 0.0


class AssetPipeline:
    """Manages loading, caching, and procedural generation of game assets.

    Assets are organised into three categories: ``audio``, ``surface``,
    and ``font``.  Each category is a plain dict keyed by asset name.
    """

    def __init__(self, base_path: Path | None = None) -> None:
        self._base_path = base_path or Path(__file__).resolve().parent.parent
        self._audio: dict[str, Any] = {}
        self._surfaces: dict[str, pygame.Surface] = {}
        self._fonts: dict[str, pygame.font.Font] = {}
        self._stats = AssetStats()
        self._logger = get_logger()

    # ── audio ───────────────────────────────────────────────────────────

    def load_audio(self, name: str, path: Path | None = None,
                   fallback_factory: Callable[[], Any] | None = None) -> Any | None:
        """Load an audio asset.

        If *path* exists the file is loaded; otherwise *fallback_factory*
        is called to generate a procedural sound.  Returns ``None`` if
        neither strategy succeeds.
        """
        self._stats.total += 1
        t0 = time.perf_counter()
        try:
            if path and path.exists():
                sound = pygame.mixer.Sound(str(path))
                self._audio[name] = sound
                self._stats.loaded += 1
                self._logger.debug(f"Audio '{name}' loaded from {path}")
                return sound
        except Exception as exc:
            self._logger.warning(f"Failed to load audio '{name}' from {path}: {exc}")
            self._stats.failed += 1

        if fallback_factory is not None:
            try:
                sound = fallback_factory()
                self._audio[name] = sound
                self._stats.fallback += 1
                self._logger.debug(f"Audio '{name}' generated procedurally")
                return sound
            except Exception as exc:
                self._logger.warning(f"Procedural fallback for '{name}' failed: {exc}")
                self._stats.failed += 1
                return None

        self._stats.failed += 1
        self._logger.debug(f"Audio '{name}' not available (no file, no fallback)")
        return None

    def register_audio(self, name: str, sound: Any) -> None:
        """Directly register a pre-built sound object."""
        self._audio[name] = sound

    def get_audio(self, name: str) -> Any | None:
        return self._audio.get(name)

    # ── surfaces ────────────────────────────────────────────────────────

    def load_surface(self, name: str, path: Path) -> pygame.Surface | None:
        """Load an image surface from disk."""
        self._stats.total += 1
        try:
            surf = pygame.image.load(str(path)).convert_alpha()
            self._surfaces[name] = surf
            self._stats.loaded += 1
            return surf
        except Exception as exc:
            self._logger.warning(f"Failed to load surface '{name}': {exc}")
            self._stats.failed += 1
            return None

    def register_surface(self, name: str, surface: pygame.Surface) -> None:
        self._surfaces[name] = surface

    def get_surface(self, name: str) -> pygame.Surface | None:
        return self._surfaces.get(name)

    # ── fonts ───────────────────────────────────────────────────────────

    def build_fonts(self, sizes: dict[str, int] | None = None) -> dict[str, pygame.font.Font]:
        """Build system fonts at the given sizes.

        *sizes* maps a short name to a pixel size, e.g.
        ``{"small": 16, "med": 22, "big": 58}``.
        """
        sizes = sizes or {"small": 16, "med": 22, "big": 58}
        for key, size in sizes.items():
            self._fonts[key] = pygame.font.SysFont("monospace", size, bold=True)
        return dict(self._fonts)

    def get_font(self, name: str) -> pygame.font.Font | None:
        return self._fonts.get(name)

    # ── bulk operations ─────────────────────────────────────────────────

    def preload_all(self) -> None:
        """Pre-load all known assets (called once at startup).

        Currently delegates to the existing :func:`audio.build_sounds`
        so behaviour is unchanged; in the future individual asset
        manifests can be loaded here.
        """
        t0 = time.perf_counter()
        from .audio import build_sounds
        sounds = build_sounds()
        for name, snd in sounds.items():
            if snd is not None and name != "bgm_loaded":
                self.register_audio(name, snd)
        self._stats.elapsed_ms = (time.perf_counter() - t0) * 1000
        self._logger.debug(f"Asset pipeline preload complete in {self._stats.elapsed_ms:.1f} ms")

    def get_stats(self) -> dict[str, Any]:
        return {
            "total": self._stats.total,
            "loaded": self._stats.loaded,
            "failed": self._stats.failed,
            "fallback": self._stats.fallback,
            "elapsed_ms": round(self._stats.elapsed_ms, 1),
        }

    def __repr__(self) -> str:
        return (f"<AssetPipeline audio={len(self._audio)} "
                f"surfaces={len(self._surfaces)} fonts={len(self._fonts)}>")
