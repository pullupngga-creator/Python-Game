"""Screen post-processing effects: vignette, chromatic aberration, damage flash."""

from __future__ import annotations

import pygame

from .constants import H, W


class ScreenEffects:
    """Post-processing visual effects applied after the main scene is drawn."""

    __slots__ = (
        "chromatic_offset", "_chromatic_decay",
        "_vignette_surf", "_vignette_intense_surf",
        "_r_surf", "_b_surf",
    )

    def __init__(self) -> None:
        self.chromatic_offset: float = 0.0
        self._chromatic_decay: float = 0.6  # pixels per frame

        # Pre-render vignette surfaces (dark edges)
        self._vignette_surf = self._build_vignette(alpha=50)
        self._vignette_intense_surf = self._build_vignette(alpha=120)

        # Pre-allocate chromatic aberration surfaces (reused every frame)
        self._r_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self._r_surf.fill((255, 0, 0, 30))
        self._b_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self._b_surf.fill((0, 0, 255, 30))

    # ── Triggers ──────────────────────────────────────────────────────────

    def trigger_damage(self) -> None:
        """Called when the player takes damage."""
        self.chromatic_offset = 6.0

    # ── Update (call once per frame) ─────────────────────────────────────

    def update(self) -> None:
        if self.chromatic_offset > 0:
            self.chromatic_offset = max(0.0, self.chromatic_offset - self._chromatic_decay)

    # ── Drawing ───────────────────────────────────────────────────────────

    def draw(self, surf: pygame.Surface, hp_ratio: float = 1.0) -> None:
        """Apply all active effects to the given surface."""
        # Vignette (always on, intensifies at low HP)
        surf.blit(self._vignette_surf, (0, 0))
        if hp_ratio < 0.35:
            # Intense vignette blended in when HP is low
            blend = max(0, int(255 * (1 - hp_ratio / 0.35)))
            intense = self._vignette_intense_surf.copy()
            intense.set_alpha(blend)
            surf.blit(intense, (0, 0))

        # Chromatic aberration (on damage)
        if self.chromatic_offset > 0.5:
            self._draw_chromatic_aberration(surf)

    def _draw_chromatic_aberration(self, surf: pygame.Surface) -> None:
        """Simulate chromatic aberration by offsetting R/B channel surfaces."""
        offset = int(self.chromatic_offset)
        if offset < 1:
            return
        # Reuse pre-allocated surfaces instead of creating new ones each frame
        surf.blit(self._r_surf, (-offset, 0), special_flags=pygame.BLEND_ADD)
        surf.blit(self._b_surf, (offset, 0), special_flags=pygame.BLEND_ADD)

    # ── Vignette builder ─────────────────────────────────────────────────

    @staticmethod
    def _build_vignette(alpha: int = 50) -> pygame.Surface:
        """Create a radial vignette (dark edges) surface."""
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        # Draw concentric rectangles with increasing darkness toward edges
        steps = 8
        for i in range(steps):
            t = i / steps
            a = int(alpha * t * t)  # quadratic falloff
            margin = int((1 - t) * min(W, H) * 0.35)
            rect = pygame.Rect(margin, margin, W - 2 * margin, H - 2 * margin)
            # Draw the frame (border only)
            border_w = max(1, int(min(W, H) * 0.35 / steps))
            pygame.draw.rect(surf, (0, 0, 0, a), rect, border_w)
        return surf
