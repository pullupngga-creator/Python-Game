"""Persistent upgrade system – meta-progression between runs."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


# Default save path
_DEFAULT_DIR = Path.home() / ".pykiller"
_DEFAULT_PATH = _DEFAULT_DIR / "upgrades.json"


@dataclass
class Upgrade:
    """Definition of a single upgrade track."""

    id: str
    name: str
    description: str
    max_level: int
    cost_per_level: list[int]       # credits required for each level
    effect_per_level: float         # magnitude added per level
    bonus_unit: str = ""            # display unit (e.g. "HP", "%", "frames")

    def cost_for_next(self, current_level: int) -> int | None:
        """Return the cost to reach ``current_level + 1``, or None if maxed."""
        if current_level >= self.max_level:
            return None
        if current_level < len(self.cost_per_level):
            return self.cost_per_level[current_level]
        return None


class UpgradeManager:
    """Manages persistent upgrade state and credit balance.

    Credits are earned as ``score // 10`` at the end of each run and
    can be spent in the upgrade shop accessible from the title screen.
    """

    # ── upgrade definitions ────────────────────────────────────────────────────

    _UPGRADE_DEFS: list[dict[str, Any]] = [
        {
            "id": "hp_max",
            "name": "Hull Plating",
            "description": "+10 max HP per level",
            "max_level": 5,
            "cost_per_level": [50, 120, 250, 500, 1000],
            "effect_per_level": 10.0,
            "bonus_unit": "HP",
        },
        {
            "id": "fire_rate",
            "name": "Rapid Modules",
            "description": "-2 shoot cooldown frames per level",
            "max_level": 4,
            "cost_per_level": [80, 200, 400, 800],
            "effect_per_level": 2.0,
            "bonus_unit": "frames",
        },
        {
            "id": "damage_mult",
            "name": "Weapon Amplifier",
            "description": "+10% damage per level",
            "max_level": 5,
            "cost_per_level": [100, 250, 500, 1000, 2000],
            "effect_per_level": 0.1,
            "bonus_unit": "x",
        },
        {
            "id": "powerup_duration",
            "name": "Capacitor Banks",
            "description": "+20% power-up duration per level",
            "max_level": 3,
            "cost_per_level": [150, 400, 900],
            "effect_per_level": 0.2,
            "bonus_unit": "%",
        },
        {
            "id": "start_shield",
            "name": "Emergency Shield",
            "description": "15% chance per level to start with shield",
            "max_level": 3,
            "cost_per_level": [200, 600, 1500],
            "effect_per_level": 0.15,
            "bonus_unit": "%",
        },
    ]

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _DEFAULT_PATH
        self.upgrades: dict[str, Upgrade] = {}
        self.levels: dict[str, int] = {}
        self.credits: int = 0
        self._define_upgrades()
        self._load()

    # ── setup ──────────────────────────────────────────────────────────────────

    def _define_upgrades(self) -> None:
        for defn in self._UPGRADE_DEFS:
            up = Upgrade(**defn)
            self.upgrades[up.id] = up
            self.levels[up.id] = 0  # default; overridden by _load()

    # ── persistence ────────────────────────────────────────────────────────────

    def _load(self) -> None:
        try:
            if not self.path.exists():
                return
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.credits = int(data.get("credits", 0))
            for uid, lvl in data.get("levels", {}).items():
                if uid in self.levels:
                    self.levels[uid] = min(int(lvl), self.upgrades[uid].max_level)
        except Exception:
            # Corrupt / missing file – start fresh
            self.credits = 0

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {"credits": self.credits, "levels": self.levels}
            self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass  # silently ignore write errors

    # ── public API ─────────────────────────────────────────────────────────────

    def purchase(self, upgrade_id: str) -> bool:
        """Attempt to purchase the next level of an upgrade.

        Returns True on success, False if maxed or insufficient credits.
        """
        up = self.upgrades.get(upgrade_id)
        if up is None:
            return False
        cost = up.cost_for_next(self.levels[upgrade_id])
        if cost is None or self.credits < cost:
            return False
        self.credits -= cost
        self.levels[upgrade_id] += 1
        self._save()
        return True

    def get_bonus(self, upgrade_id: str) -> float:
        """Return the total accumulated bonus for an upgrade track."""
        up = self.upgrades.get(upgrade_id)
        if up is None:
            return 0.0
        return up.effect_per_level * self.levels.get(upgrade_id, 0)

    def get_level(self, upgrade_id: str) -> int:
        return self.levels.get(upgrade_id, 0)

    def get_cost(self, upgrade_id: str) -> int | None:
        """Return cost of the next level, or None if maxed."""
        up = self.upgrades.get(upgrade_id)
        if up is None:
            return None
        return up.cost_for_next(self.levels.get(upgrade_id, 0))

    def award_credits(self, score: int) -> int:
        """Add ``score // 10`` credits and persist.  Returns amount added."""
        earned = score // 10
        self.credits += earned
        self._save()
        return earned

    def all_upgrades(self) -> list[Upgrade]:
        """Return upgrades in display order."""
        return [self.upgrades[defn["id"]] for defn in self._UPGRADE_DEFS]

    def is_maxed(self, upgrade_id: str) -> bool:
        up = self.upgrades.get(upgrade_id)
        if up is None:
            return True
        return self.levels.get(upgrade_id, 0) >= up.max_level
