"""Spatial grid for efficient broad-phase collision detection.

Optimised with frame-id tracking (no full dict clear per frame) and
pre-allocated cell lists to minimise per-frame allocation overhead.
"""

from __future__ import annotations

import pygame

from .constants import W, H

# Spatial partitioning constants
CELL_SIZE = 50
CELL_MARGIN = 1  # Extra cells to check around query area


class SpatialGrid:
    """Grid-based spatial hash for O(n) collision queries.

    Divides the game world into a grid of cells for efficient collision detection.
    Entities are inserted into all cells they overlap, and queries return entities
    in nearby cells, reducing the number of collision checks needed.

    Uses a frame-id counter so that clear() does not destroy the cell dict;
    stale entries from a previous frame are simply ignored on query.

    Attributes:
        _cells: Dictionary mapping (col, row) tuples to (frame_id, entity_list) pairs
        _cols: Number of grid columns
        _rows: Number of grid rows
        _frame_id: Monotonically increasing frame counter
    """

    def __init__(self) -> None:
        """Initialize a new spatial grid with pre-allocated cells."""
        # Calculate grid dimensions
        self._cols = W // CELL_SIZE + 1
        self._rows = H // CELL_SIZE + 1
        self._frame_id: int = 0

        # Pre-allocate all cells to avoid dict resizing during gameplay
        self._cells: dict[tuple[int, int], list[object]] = {}
        self._cell_frames: dict[tuple[int, int], int] = {}
        for row in range(self._rows):
            for col in range(self._cols):
                key = (col, row)
                self._cells[key] = []
                self._cell_frames[key] = 0

    def clear(self) -> None:
        """Mark all cells as stale for the new frame.

        Bumps the frame_id and clears any cell lists whose frame_id does
        not match the current one, preventing stale entity references from
        accumulating in cells that are never re-touched.
        """
        self._frame_id += 1
        fid = self._frame_id
        for key, frame in self._cell_frames.items():
            if frame != fid and self._cells[key]:
                self._cells[key].clear()

    def insert(self, entity: object, rect: pygame.Rect) -> None:
        """Insert an entity into all cells its rect overlaps.

        Args:
            entity: The game entity to insert
            rect: The collision rectangle of the entity
        """
        fid = self._frame_id
        x0 = max(0, rect.left // CELL_SIZE)
        x1 = min(self._cols - 1, rect.right // CELL_SIZE)
        y0 = max(0, rect.top // CELL_SIZE)
        y1 = min(self._rows - 1, rect.bottom // CELL_SIZE)
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                key = (cx, cy)
                if self._cell_frames[key] != fid:
                    # Stale cell – reset list for this frame
                    self._cells[key].clear()
                    self._cell_frames[key] = fid
                self._cells[key].append(entity)

    def query(self, rect: pygame.Rect) -> list[object]:
        """Return entities in the same cell and adjacent cells as rect.

        This provides a broad-phase collision check, returning potentially
        colliding entities that should then be checked with narrow-phase collision.

        Args:
            rect: Query rectangle to find nearby entities

        Returns:
            List of entities in nearby cells, without duplicates
        """
        fid = self._frame_id
        x0 = max(0, (rect.left // CELL_SIZE) - CELL_MARGIN)
        x1 = min(self._cols - 1, (rect.right // CELL_SIZE) + CELL_MARGIN)
        y0 = max(0, (rect.top // CELL_SIZE) - CELL_MARGIN)
        y1 = min(self._rows - 1, (rect.bottom // CELL_SIZE) + CELL_MARGIN)
        result: list[object] = []
        seen: set[int] = set()
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                key = (cx, cy)
                if self._cell_frames.get(key, 0) != fid:
                    continue  # stale cell – skip
                for entity in self._cells[key]:
                    eid = id(entity)
                    if eid not in seen:
                        seen.add(eid)
                        result.append(entity)
        return result

    def query_circle(self, cx: float, cy: float, radius: float) -> list[object]:
        """Return entities within a circle (fast broad-phase before narrow-phase).

        Uses an axis-aligned bounding box for cell lookup, then filters
        by squared distance to avoid sqrt.

        Args:
            cx: Circle centre x
            cy: Circle centre y
            radius: Circle radius

        Returns:
            List of entities within the bounding circle, without duplicates
        """
        fid = self._frame_id
        r2 = radius * radius

        # Bounding box in grid coordinates
        left = max(0, int((cx - radius) // CELL_SIZE) - CELL_MARGIN)
        right = min(self._cols - 1, int((cx + radius) // CELL_SIZE) + CELL_MARGIN)
        top = max(0, int((cy - radius) // CELL_SIZE) - CELL_MARGIN)
        bottom = min(self._rows - 1, int((cy + radius) // CELL_SIZE) + CELL_MARGIN)

        result: list[object] = []
        seen: set[int] = set()
        for row in range(top, bottom + 1):
            for col in range(left, right + 1):
                key = (col, row)
                if self._cell_frames.get(key, 0) != fid:
                    continue
                for entity in self._cells[key]:
                    eid = id(entity)
                    if eid not in seen:
                        seen.add(eid)
                        # Quick distance check using entity position
                        if hasattr(entity, 'x') and hasattr(entity, 'y'):
                            dx = entity.x - cx  # type: ignore[attr-defined]
                            dy = entity.y - cy  # type: ignore[attr-defined]
                            if dx * dx + dy * dy <= r2:
                                result.append(entity)
                        else:
                            result.append(entity)
        return result
