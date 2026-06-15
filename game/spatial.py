"""Spatial grid for efficient broad-phase collision detection."""

from __future__ import annotations

from .constants import W, H

CELL_SIZE = 50
COLS = W // CELL_SIZE + 1
ROWS = H // CELL_SIZE + 1


class SpatialGrid:
    """Grid-based spatial hash for O(n) collision queries."""

    def __init__(self) -> None:
        self._cells: dict[tuple[int, int], list] = {}

    def clear(self) -> None:
        """Remove all entities from the grid."""
        self._cells.clear()

    def insert(self, entity: object, rect: object) -> None:
        """Insert an entity into all cells its rect overlaps."""
        x0 = max(0, rect.left // CELL_SIZE)
        x1 = min(COLS - 1, rect.right // CELL_SIZE)
        y0 = max(0, rect.top // CELL_SIZE)
        y1 = min(ROWS - 1, rect.bottom // CELL_SIZE)
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                key = (cx, cy)
                if key not in self._cells:
                    self._cells[key] = []
                self._cells[key].append(entity)

    def query(self, rect: object) -> list:
        """Return entities in the same cell and adjacent cells as rect."""
        x0 = max(0, (rect.left // CELL_SIZE) - 1)
        x1 = min(COLS - 1, (rect.right // CELL_SIZE) + 1)
        y0 = max(0, (rect.top // CELL_SIZE) - 1)
        y1 = min(ROWS - 1, (rect.bottom // CELL_SIZE) + 1)
        result: list = []
        seen: set[int] = set()
        for cy in range(y0, y1 + 1):
            for cx in range(x0, x1 + 1):
                for entity in self._cells.get((cx, cy), []):
                    eid = id(entity)
                    if eid not in seen:
                        seen.add(eid)
                        result.append(entity)
        return result
