"""PYKILLER – Space Shooter game package."""

# Architectural modules (lazy imports to avoid circular dependencies)
from .events import EventBus
from .services import ServiceContainer
from .components import (
    ComponentBag, EntityRegistry, Position, Velocity, Health,
    Renderable, Collidable, AIComponent, PowerUpComponent, ProjectileComponent,
)
from .plugins import PluginRegistry
from .asset_pipeline import AssetPipeline
from .save_state import SaveStateManager, GameSnapshot
from .replay import ReplayRecorder, ReplayPlayer
from .multiplayer import MultiplayerManager, PlayerControls
from .wave_editor import WaveEditor, WaveDefinition, CustomWaveManager
from .weapons import (
    Weapon, WeaponType, BasicWeapon, SpreadWeapon, PiercingWeapon,
    RapidFireWeapon, HomingWeapon, create_weapon,
)
from .input import InputManager
from .enemy_types import SwarmEnemy, StealthEnemy, ShieldBearer
from .upgrades import UpgradeManager, Upgrade
