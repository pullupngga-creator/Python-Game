"""Game class – encapsulates the full game session state and loop."""

from __future__ import annotations

import random
import sys

import numpy as np
import pygame

from .achievements import AchievementManager
from .audio import build_sounds, play, set_all_volumes
from .audio_manager import AudioManager
from .config import ALL_PRESETS, GameConfig
from .validation import validate_difficulty_index, validate_volume
from .volume_utils import StereoVolumeController
from .constants import (
    BLINK_INTERVAL, BOSS_WAVE_INTERVAL, C_BG, C_BLACK, C_CYAN,
    C_ORANGE, C_RED, C_WHITE, C_YELLOW,
    DEFAULT_DIFFICULTY_INDEX, DEFAULT_VOLUME, DRUMS_WAVE_THRESHOLD,
    ENEMY_KILL_SCORE_BASE, FPS, H, MAX_DIFFICULTY, N_STARS, P_HP_MAX,
    PARTICLE_FRICTION, PARTICLE_GRAVITY,
    PLAYER_COLLISION_DAMAGE, PLAYER_HIT_DAMAGE, PULSE_SPEED,
    SAMPLE_RATE, TITLE, VOLUME_STEP, W, POWERUP_HEALTH_RESTORE,
    LOD_FPS_HIGH, LOD_FPS_MEDIUM, LOD_FPS_LOW,
    LOD_PARTICLE_SCALE_HIGH, LOD_PARTICLE_SCALE_MEDIUM, LOD_PARTICLE_SCALE_LOW,
    LOD_MAX_PARTICLES_LOW, LOD_UPDATE_INTERVAL, MAX_PARTICLES,
)
from .debug import DebugOverlay
from .effects import ScreenEffects
from .entities import (
    BulletPool, DamageNumber, Enemy, Nebula, Particle, ParticlePool, Player,
    ScreenShake, Shockwave, Star, create_enemy, draw_damage_numbers,
    draw_star_layer, draw_particles_batch,
)
from .events import EventBus, ENEMY_KILLED, BOSS_DEFEATED, PLAYER_DAMAGED
from .events import WAVE_STARTED, WAVE_COMPLETED, POWERUP_COLLECTED
from .events import COMBO_CHANGED, SCORE_CHANGED, GAME_OVER, GAME_STARTED
from .highscore import load_high_score, save_high_score
from .multiplayer import MultiplayerManager
from .input import InputManager
from .stats import load_stats, save_stats
from .powerups import PowerUp, PowerUpType, random_powerup_type, WEAPON_POWERUP_DURATION
from .rendering import draw_boss_hp_bar, draw_hud
from .spatial import SpatialGrid
from .state import GameState
from .upgrades import UpgradeManager
from .ui import (
    draw_audio_settings, draw_difficulty_selector, draw_gameover,
    draw_pause_overlay, draw_title_screen, draw_title_buttons, draw_upgrade_shop,
)
from .waves import Boss, WaveManager


class PerformanceMonitor:
    """Tracks FPS and adjusts Level of Detail to maintain performance."""

    __slots__ = (
        "_fps_samples", "_sample_idx", "_update_counter",
        "lod_level", "particle_scale", "max_particles_cap",
        "draw_trails", "fps_avg",
    )

    def __init__(self) -> None:
        self._fps_samples = [60.0] * 10
        self._sample_idx = 0
        self._update_counter = 0
        self.lod_level = 0  # 0=high, 1=medium, 2=low
        self.particle_scale = LOD_PARTICLE_SCALE_HIGH
        self.max_particles_cap = MAX_PARTICLES
        self.draw_trails = True
        self.fps_avg = 60.0

    def update(self, current_fps: float) -> None:
        """Record FPS sample and re-evaluate LOD periodically."""
        self._fps_samples[self._sample_idx] = current_fps
        self._sample_idx = (self._sample_idx + 1) % len(self._fps_samples)
        self._update_counter += 1
        if self._update_counter >= LOD_UPDATE_INTERVAL:
            self._update_counter = 0
            self.fps_avg = sum(self._fps_samples) / len(self._fps_samples)
            if self.fps_avg >= LOD_FPS_HIGH:
                self.lod_level = 0
                self.particle_scale = LOD_PARTICLE_SCALE_HIGH
                self.max_particles_cap = MAX_PARTICLES
                self.draw_trails = True
            elif self.fps_avg >= LOD_FPS_MEDIUM:
                self.lod_level = 1
                self.particle_scale = LOD_PARTICLE_SCALE_MEDIUM
                self.max_particles_cap = MAX_PARTICLES
                self.draw_trails = True
            else:
                self.lod_level = 2
                self.particle_scale = LOD_PARTICLE_SCALE_LOW
                self.max_particles_cap = LOD_MAX_PARTICLES_LOW
                self.draw_trails = False

    def scaled_particle_count(self, base_count: int) -> int:
        """Return the particle count adjusted by current LOD level."""
        return max(1, int(base_count * self.particle_scale))


class Game:
    """One full play session (title -> game-over -> restart/quit)."""

    def __init__(self, screen: pygame.Surface, clock: pygame.time.Clock,
                 sounds: dict, fonts: dict,
                 services: "ServiceContainer | None" = None) -> None:
        self.screen = screen
        self.clock = clock
        self.sounds = sounds
        self.fonts = fonts
        self.sfont = fonts["small"]
        self.font = fonts["med"]
        self.bigfont = fonts["big"]

        # ── Architectural services ──────────────────────────────────────
        from .services import ServiceContainer
        self.services = services or ServiceContainer()
        self.event_bus: EventBus = self.services.get_or_none("event_bus") or EventBus()
        self.plugin_registry = self.services.get_or_none("plugin_registry")
        self.save_state_mgr = self.services.get_or_none("save_state")
        self.replay_recorder = self.services.get_or_none("replay_recorder")
        self.upgrade_mgr: UpgradeManager | None = self.services.get_or_none("upgrades")
        self.multiplayer = MultiplayerManager(num_players=1)
        self.input = InputManager()

        # Surface drawn onto (with shake offset) then blitted to screen
        self.gsurf = pygame.Surface((W, H))

        # Pre-allocated overlay surfaces (reused each frame to avoid allocation)
        self._flash_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self._transition_surf = pygame.Surface((W, H), pygame.SRCALPHA)

        # ── persistent state ──────────────────────────────────────────────
        self.high_score = load_high_score()
        self.best_stats = load_stats()
        self.show_tutorial = all(v == 0 for v in self.best_stats.values())
        self.debug = DebugOverlay()
        self.achievements = AchievementManager()
        self.effects = ScreenEffects()
        self.damage_taken_this_wave = 0  # for no_damage achievement
        self.perf = PerformanceMonitor()  # LOD performance monitor

        # ── session state (reset each run) ────────────────────────────────
        self._reset_session()

    # ── helpers ───────────────────────────────────────────────────────────

    def _reset_session(self) -> None:
        """Reset all per-run state back to defaults."""
        self.config = GameConfig()
        self.bullet_pool = BulletPool()
        self.particle_pool = ParticlePool()
        self.grid = SpatialGrid()
        self.player = Player(self.bullet_pool)
        self.enemies: list[Enemy] = []
        self.boss: Boss | None = None
        self.particles: list[Particle] = []
        self.shockwaves: list[Shockwave] = []
        self.powerups: list[PowerUp] = []
        self.stars = [Star(rand_y=True, layer=(i % 3) + 1) for i in range(N_STARS)]
        self.nebulae = [Nebula() for _ in range(4)]
        self.shake = ScreenShake()
        self.wave_manager = WaveManager()
        self.score = 0
        self.frame = 0
        self.difficulty = 0.0
        self.state = GameState.TITLE
        self.is_new_high = False

        # Combo
        self.combo_count = 0
        self.combo_timer = 0

        # Visual effects
        self.flash_alpha = 0
        self.transition_alpha = 0
        self.transition_state: str | None = None
        self.transition_target_state: GameState | None = None

        # Weapon power-up timer (frames until weapon reverts to basic)
        self._weapon_timer: int = 0

        # Volume controller
        self.volume_controller = StereoVolumeController(DEFAULT_VOLUME, DEFAULT_VOLUME)

        # Stats tracking
        self.stats_enemies_killed = 0
        self.stats_shots_fired = 0
        self.stats_max_combo = 0
        self.stats_powerups_collected = 0
        self.stats_time_survived = 0

        # Tutorial
        self.tutorial_timer = self.config.tutorial_duration

        # Upgrade shop navigation
        self._upgrade_selected: int = 0

        # Title tick
        self.title_tick = 0

        # Difficulty selection
        self.selected_difficulty = DEFAULT_DIFFICULTY_INDEX

        # ── Mouse interaction state (title screen) ────────────────────────
        self._diff_rects: list[pygame.Rect] = []
        self._mode_rect: pygame.Rect | None = None
        self._upgrade_rect: pygame.Rect | None = None
        self._continue_rect: pygame.Rect | None = None
        self._hovered_diff: int = -1
        self._hovered_mode: bool = False
        self._hovered_upgrade: bool = False
        self._hovered_continue: bool = False

        # ── Mouse interaction state (upgrade shop) ──────────────────────
        self._shop_card_rects: list[pygame.Rect] = []
        self._shop_back_rect: pygame.Rect | None = None
        self._hovered_shop_card: int = -1
        self._hovered_shop_back: bool = False

        # ── Damage numbers ───────────────────────────────────────────
        self.damage_numbers: list[DamageNumber] = []

        # Audio manager
        self.audio = AudioManager(self.sounds, self.config.sfx_volume, self.config.music_volume)

    def _init_bgm(self) -> None:
        """Stub – AudioManager handles BGM now."""
        pass

    def _stop_all_bgm(self) -> None:
        self.audio.stop_all()

    def _set_bgm_volumes(self, vol: float) -> None:
        if vol == 0:
            self.audio.pause_music()
        else:
            self.audio.resume_music()

    def _start_new_game(self) -> None:
        """Set up a fresh game run from the selected difficulty."""
        self.config = GameConfig.for_difficulty(ALL_PRESETS[self.selected_difficulty])
        self.config.save()
        self.bullet_pool = BulletPool()
        self.particle_pool = ParticlePool()
        self.grid = SpatialGrid()
        self.player = Player(self.bullet_pool, self.config)
        self.enemies = []
        self.boss = None
        self.particles = []
        self.shockwaves = []
        self.powerups = []
        self.stars = [Star(rand_y=True, layer=(i % 3) + 1) for i in range(N_STARS)]
        self.nebulae = [Nebula() for _ in range(4)]
        self.wave_manager = WaveManager(self.config)
        self.wave_manager.start_wave(1)
        self.score = 0
        self.frame = 0
        self.difficulty = 0.0
        self.is_new_high = False
        self.combo_count = 0
        self.combo_timer = 0
        self.flash_alpha = 0
        self.audio.reset_layers()
        self.audio.start_base_bgm()
        self.achievements.reset_run_state()
        self.effects = ScreenEffects()
        self.damage_taken_this_wave = 0

        # Apply upgrade bonuses
        if self.upgrade_mgr:
            hp_bonus = int(self.upgrade_mgr.get_bonus("hp_max"))
            if hp_bonus > 0:
                self.player.max_hp += hp_bonus
                self.player.hp = self.player.max_hp
            cd_reduction = int(self.upgrade_mgr.get_bonus("fire_rate"))
            if cd_reduction > 0:
                self.player.weapon.cooldown = max(2, self.player.weapon.cooldown - cd_reduction)
            import random as _rand
            shield_chance = self.upgrade_mgr.get_bonus("start_shield")
            if shield_chance > 0 and _rand.random() < shield_chance:
                self.player.has_shield = True

        self.stats_enemies_killed = 0
        self.stats_shots_fired = 0
        self.stats_max_combo = 0
        self.stats_powerups_collected = 0
        self.stats_time_survived = 0

        # ── Architectural hooks ─────────────────────────────────────────
        self.event_bus.emit(GAME_STARTED, {"difficulty": self.config.difficulty.name})
        # Start replay recording if available
        if self.replay_recorder:
            import time as _time
            self.replay_recorder.start_recording({
                "timestamp": str(int(_time.time())),
                "difficulty": self.config.difficulty.name,
                "multiplayer": self.multiplayer.is_multiplayer(),
            })

    # ── main loop ─────────────────────────────────────────────────────────

    def run(self) -> None:
        """Main game loop with fixed-timestep physics."""
        fixed_dt = 1.0 / FPS  # fixed physics timestep in seconds
        accumulator = 0.0
        prev_time = pygame.time.get_ticks() / 1000.0

        while True:
            current_time = pygame.time.get_ticks() / 1000.0
            frame_time = current_time - prev_time
            prev_time = current_time

            # Cap frame time to avoid spiral of death on stalls
            if frame_time > 0.25:
                frame_time = 0.25

            self.clock.tick(FPS)
            self.debug.record_fps(self.clock.get_fps())
            self.perf.update(self.clock.get_fps())
            self._handle_events()

            # Fixed-timestep physics updates
            accumulator += frame_time
            while accumulator >= fixed_dt:
                self._update()
                accumulator -= fixed_dt

            self._draw()

    # ── events ────────────────────────────────────────────────────────────

    def _handle_events(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            # Gamepad hot-plug support
            if ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self.input.handle_event(ev)
            if ev.type == pygame.KEYDOWN:
                # Debug keys (always active)
                if ev.key == pygame.K_F3:
                    self.debug.toggle()
                elif ev.key == pygame.K_F4:
                    self.debug.toggle_god_mode()
                    self.player.god_mode = self.debug.god_mode
                elif ev.key == pygame.K_F5:
                    self.debug.toggle_colliders()
                elif ev.key == pygame.K_F6:
                    # Skip current wave
                    if self.state == GameState.PLAYING:
                        self.wave_manager.start_wave(self.wave_manager.current_wave + 1)

                # Global volume keys
                if ev.key in (pygame.K_EQUALS, pygame.K_PLUS):
                    self.volume_controller.increase_both(VOLUME_STEP)
                    self.audio.set_sfx_volume(self.volume_controller.get_sfx_volume())
                    self.audio.set_music_volume(self.volume_controller.get_music_volume())
                elif ev.key == pygame.K_MINUS:
                    self.volume_controller.decrease_both(VOLUME_STEP)
                    self.audio.set_sfx_volume(self.volume_controller.get_sfx_volume())
                    self.audio.set_music_volume(self.volume_controller.get_music_volume())
                # Per-category volume keys (paused only)
                elif self.state == GameState.PAUSED:
                    if ev.key == pygame.K_LEFTBRACKET:
                        self.audio.set_music_volume(self.audio.music_volume - 0.1)
                    elif ev.key == pygame.K_RIGHTBRACKET:
                        self.audio.set_music_volume(self.audio.music_volume + 0.1)
                    elif ev.key == pygame.K_SEMICOLON:
                        self.audio.set_sfx_volume(self.audio.volume_controller.get_sfx_volume() - 0.1)
                    elif ev.key == pygame.K_QUOTE:
                        self.audio.set_sfx_volume(self.audio.volume_controller.get_sfx_volume() + 0.1)

                # State-specific KEYDOWN handlers
                handler = {
                    GameState.TITLE: self._handle_title_input,
                    GameState.PLAYING: self._handle_playing_input,
                    GameState.PAUSED: self._handle_paused_input,
                    GameState.GAME_OVER: self._handle_gameover_input,
                    GameState.UPGRADE_SHOP: self._handle_upgrade_shop_input,
                }.get(self.state)
                if handler:
                    result = handler(ev)
                    if result == "quit":
                        return
            # Mouse motion — update hover flags per screen state
            elif ev.type == pygame.MOUSEMOTION:
                if self.state == GameState.TITLE:
                    self._update_title_hover(ev.pos)
                elif self.state == GameState.UPGRADE_SHOP:
                    self._update_shop_hover(ev.pos)
            # Mouse click — left-click triggers interactive elements
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if self.state == GameState.TITLE:
                    self._handle_title_click(ev.pos)
                elif self.state == GameState.UPGRADE_SHOP:
                    self._handle_shop_click(ev.pos)
            # Gamepad button events
            elif ev.type == pygame.JOYBUTTONDOWN:
                action = self.input.action_from_event(ev)
                self._dispatch_gamepad_action(action, ev)

    def _dispatch_gamepad_action(self, action: str | None, ev: pygame.event.Event) -> None:
        """Handle a gamepad button press mapped to game actions."""
        if action is None:
            return
        if self.state == GameState.TITLE:
            if action == "confirm":
                self.transition_state = "out"
                self.transition_target_state = GameState.PLAYING
                self._start_new_game()
        elif self.state == GameState.PLAYING:
            if action == "pause":
                self.state = GameState.PAUSED
                self._set_bgm_volumes(0)
        elif self.state == GameState.PAUSED:
            if action == "pause" or action == "cancel":
                self.state = GameState.PLAYING
                self._set_bgm_volumes(self.volume_controller.get_sfx_volume())
            elif action == "quit":
                self._stop_all_bgm()
        elif self.state == GameState.GAME_OVER:
            if action == "confirm":
                self._stop_all_bgm()

    def _handle_title_input(self, ev: pygame.event.Event) -> None:
        if ev.key == pygame.K_LEFT:
            self.selected_difficulty = validate_difficulty_index(
                self.selected_difficulty - 1, len(ALL_PRESETS) - 1, "difficulty"
            )
        elif ev.key == pygame.K_RIGHT:
            self.selected_difficulty = validate_difficulty_index(
                self.selected_difficulty + 1, len(ALL_PRESETS) - 1, "difficulty"
            )
        elif ev.key == pygame.K_SPACE:
            self.transition_state = "out"
            self.transition_target_state = GameState.PLAYING
            self._start_new_game()
        elif ev.key == pygame.K_c and self.save_state_mgr and self.save_state_mgr.has_save():
            # Continue from saved game
            snap = self.save_state_mgr.load_from_disk()
            if snap:
                self._start_new_game()  # set up baseline
                self.save_state_mgr.restore(self, snap)
                self.save_state_mgr.delete_save()
                self.transition_state = "out"
                self.transition_target_state = GameState.PLAYING
        elif ev.key == pygame.K_m:
            # Toggle multiplayer mode
            self.multiplayer.toggle()
        elif ev.key == pygame.K_u and self.upgrade_mgr:
            # Open upgrade shop
            self.state = GameState.UPGRADE_SHOP

    # ── Mouse helpers (title screen) ─────────────────────────────────────────

    def _update_title_hover(self, mouse_pos: tuple[int, int]) -> None:
        """Recompute all hover flags from the current mouse position.

        Called every ``MOUSEMOTION`` event while state == TITLE.
        The cached rect lists are populated by ``_draw_title`` on the
        previous frame, so there is a one-frame lag which is imperceptible.
        """
        # Difficulty boxes
        self._hovered_diff = -1
        for i, r in enumerate(self._diff_rects):
            if r.collidepoint(mouse_pos):
                self._hovered_diff = i
                break

        # Bottom navigation buttons
        self._hovered_mode = (
            self._mode_rect is not None
            and self._mode_rect.collidepoint(mouse_pos)
        )
        self._hovered_upgrade = (
            self._upgrade_rect is not None
            and self._upgrade_rect.collidepoint(mouse_pos)
        )
        self._hovered_continue = (
            self._continue_rect is not None
            and self._continue_rect.collidepoint(mouse_pos)
        )

    def _handle_title_click(self, mouse_pos: tuple[int, int]) -> None:
        """Handle a left-click on the title screen.

        Checks cached rects (populated last draw frame) and triggers
        the same actions as the equivalent keyboard shortcuts.
        """
        # Difficulty boxes
        for i, r in enumerate(self._diff_rects):
            if r.collidepoint(mouse_pos):
                self.selected_difficulty = validate_difficulty_index(
                    i, len(ALL_PRESETS) - 1, "difficulty"
                )
                return

        # Mode button
        if self._mode_rect and self._mode_rect.collidepoint(mouse_pos):
            self.multiplayer.toggle()
            return

        # Upgrades button
        if self._upgrade_rect and self._upgrade_rect.collidepoint(mouse_pos):
            if self.upgrade_mgr:
                self.state = GameState.UPGRADE_SHOP
            return

        # Continue button
        if self._continue_rect and self._continue_rect.collidepoint(mouse_pos):
            if self.save_state_mgr and self.save_state_mgr.has_save():
                snap = self.save_state_mgr.load_from_disk()
                if snap:
                    self._start_new_game()
                    self.save_state_mgr.restore(self, snap)
                    self.save_state_mgr.delete_save()
                    self.transition_state = "out"
                    self.transition_target_state = GameState.PLAYING

    # ── Mouse helpers (upgrade shop) ─────────────────────────────────────────

    def _update_shop_hover(self, mouse_pos: tuple[int, int]) -> None:
        """Recompute upgrade-shop hover flags from the current mouse position."""
        self._hovered_shop_card = -1
        for i, r in enumerate(self._shop_card_rects):
            if r.collidepoint(mouse_pos):
                self._hovered_shop_card = i
                break
        self._hovered_shop_back = (
            self._shop_back_rect is not None
            and self._shop_back_rect.collidepoint(mouse_pos)
        )

    def _handle_shop_click(self, mouse_pos: tuple[int, int]) -> None:
        """Handle a left-click inside the upgrade shop.

        * Click an unselected card → select it.
        * Click the already-selected card → attempt purchase.
        * Click the Back button → return to title.
        """
        if not self.upgrade_mgr:
            return

        # Back button
        if self._shop_back_rect and self._shop_back_rect.collidepoint(mouse_pos):
            self.state = GameState.TITLE
            return

        # Card click
        for i, r in enumerate(self._shop_card_rects):
            if r.collidepoint(mouse_pos):
                if i == self._upgrade_selected:
                    # Second click on same card → buy
                    upgrades = self.upgrade_mgr.all_upgrades()
                    uid = upgrades[self._upgrade_selected].id
                    self.upgrade_mgr.purchase(uid)
                else:
                    # First click on different card → select
                    self._upgrade_selected = i
                return

    def _handle_playing_input(self, ev: pygame.event.Event) -> None:
        if ev.key in (pygame.K_p, pygame.K_ESCAPE):
            self.state = GameState.PAUSED
            self._set_bgm_volumes(0)

    def _handle_paused_input(self, ev: pygame.event.Event) -> None:
        if ev.key in (pygame.K_p, pygame.K_ESCAPE):
            self.state = GameState.PLAYING
            self._set_bgm_volumes(self.volume_controller.get_sfx_volume())
        elif ev.key == pygame.K_q:
            self._stop_all_bgm()
            return "quit"

    def _handle_gameover_input(self, ev: pygame.event.Event) -> str | None:
        if ev.key == pygame.K_r:
            self._stop_all_bgm()
            return "quit"  # outer loop re-enters
        if ev.key in (pygame.K_ESCAPE, pygame.K_q):
            self._stop_all_bgm()
            pygame.quit(); sys.exit()

    # ── update ────────────────────────────────────────────────────────────

    def _update(self) -> None:
        self._update_transitions()

        if self.state == GameState.TITLE:
            self._update_title()
        elif self.state == GameState.PLAYING:
            self._update_playing()
        elif self.state == GameState.GAME_OVER:
            self._update_gameover()

        # Screen effects decay
        self.effects.update()

        # Flash decay (all states)
        if self.flash_alpha > 0:
            self.flash_alpha = max(0, self.flash_alpha - 22)

    def _update_transitions(self) -> None:
        spd = self.config.transition_speed
        if self.transition_state == "out":
            self.transition_alpha = min(255, self.transition_alpha + spd)
            if self.transition_alpha >= 255:
                self.transition_alpha = 255
                old_state = self.state
                self.state = self.transition_target_state
                self.transition_state = "in"
                if old_state == GameState.PLAYING and self.state == GameState.GAME_OVER:
                    self._on_game_over()
        elif self.transition_state == "in":
            self.transition_alpha = max(0, self.transition_alpha - spd)
            if self.transition_alpha <= 0:
                self.transition_alpha = 0
                self.transition_state = None
                self.transition_target_state = None

    def _on_game_over(self) -> None:
        """Called when transition to GAME_OVER completes."""
        self._stop_all_bgm()
        play(self.sounds, "gameover", self.volume_controller.get_sfx_volume())
        self.particle_pool.explode(
            self.particles, self.player.x, self.player.y, C_CYAN,
            self.perf.scaled_particle_count(55),
        )
        self.shake.trigger(22, 35)
        self.flash_alpha = 180
        self.is_new_high = save_high_score(self.score)
        if not self.is_new_high:
            self.high_score = load_high_score()
        current_stats = self._build_stats_dict()
        self.best_stats = save_stats(current_stats)
        # Event bus
        self.event_bus.emit(GAME_OVER, {"score": self.score, "wave": self.wave_manager.current_wave})
        # Award credits from score
        if self.upgrade_mgr:
            self.upgrade_mgr.award_credits(self.score)
        # Stop and save replay
        if self.replay_recorder and self.replay_recorder.is_recording:
            self.replay_recorder.stop_recording()
            self.replay_recorder.save_replay()

    def _build_stats_dict(self) -> dict:
        return {
            "enemies_killed": self.stats_enemies_killed,
            "shots_fired": self.stats_shots_fired,
            "max_combo": self.stats_max_combo,
            "powerups_collected": self.stats_powerups_collected,
            "time_survived": self.stats_time_survived,
        }

    def _update_title(self) -> None:
        self.title_tick += 1
        for s in self.stars:
            s.update()
        for n in self.nebulae:
            n.update()

    def _update_playing(self) -> None:
        self.frame += 1
        self.difficulty = min(MAX_DIFFICULTY, self.wave_manager.current_wave)

        # Time survived
        if self.frame % 60 == 0:
            self.stats_time_survived += 1
            self.achievements.check("time_survived", {"seconds": self.stats_time_survived})

        # Tutorial timer
        if self.show_tutorial and self.tutorial_timer > 0:
            self.tutorial_timer -= 1

        # BGM layers
        self._update_bgm_layers()

        # Combo
        if self.combo_timer > 0:
            self.combo_timer -= 1
            if self.combo_timer == 0:
                self.combo_count = 0

        self._update_damage_numbers()

        # Stars + nebulae
        for s in self.stars:
            s.update()
        for n in self.nebulae:
            n.update()

        # Player
        keys = pygame.key.get_pressed()
        self.player.update(keys, self.sounds, enemies=self.enemies, input_mgr=self.input)
        self.stats_shots_fired += self.player.shots_fired
        self.player.shots_fired = 0

        # Weapon timer countdown
        if self._weapon_timer > 0:
            self._weapon_timer -= 1
            if self._weapon_timer == 0:
                from .weapons import BasicWeapon
                self.player.set_weapon(BasicWeapon())

        # Replay recording
        if self.replay_recorder and self.replay_recorder.is_recording:
            pressed = tuple(k for k in range(512) if keys[k])
            self.replay_recorder.record_frame(self.frame, pressed)

        # Wave spawning (use plugin registry when available)
        should_spawn, spawn_type = self.wave_manager.update()
        if should_spawn:
            if spawn_type == "boss":
                self.boss = Boss(self.difficulty, self.bullet_pool, self.config)
            else:
                if self.plugin_registry:
                    self.enemies.append(self.plugin_registry.create_enemy(
                        spawn_type, self.difficulty, self.bullet_pool, self.config))
                else:
                    self.enemies.append(create_enemy(spawn_type, self.difficulty,
                                                     self.bullet_pool, self.config))

        # Wave completion check
        remaining = len(self.enemies) + (1 if self.boss and self.boss.alive else 0)
        if self.wave_manager.is_wave_complete(remaining):
            self.achievements.check("wave_complete", {
                "wave": self.wave_manager.current_wave,
                "damage_taken_this_wave": self.damage_taken_this_wave,
            })
            self.damage_taken_this_wave = 0
            # Event bus + auto-save
            self.event_bus.emit(WAVE_COMPLETED, {"wave": self.wave_manager.current_wave})
            if self.save_state_mgr:
                self.save_state_mgr.auto_save(self)
            self.wave_manager.start_wave(self.wave_manager.current_wave + 1)
            self.event_bus.emit(WAVE_STARTED, {"wave": self.wave_manager.current_wave})

        # Enemy updates
        for en in self.enemies:
            en.update(self.player.x, self.player.y, self.difficulty, self.sounds)
        if self.boss and self.boss.alive:
            self.boss.update(self.player.x, self.player.y, self.difficulty, self.sounds)

        # Collisions
        self._handle_collisions()

        # Dead enemy cleanup
        alive: list[Enemy] = []
        for e in self.enemies:
            if e.alive:
                alive.append(e)
            else:
                e.cleanup()
        self.enemies = alive

        # Boss cleanup
        if self.boss and not self.boss.alive:
            self.boss.cleanup()
            self.boss = None

        # Power-ups
        self._update_powerups()

        # Particles
        self._update_particles()

        # Shockwaves
        self._update_shockwaves()

        # Death check
        if not self.player.alive:
            self.transition_state = "out"
            self.transition_target_state = GameState.GAME_OVER

    def _update_bgm_layers(self) -> None:
        """Delegate to AudioManager."""
        boss_alive = self.boss is not None and self.boss.alive
        self.audio.update_bgm_layers(
            self.wave_manager.current_wave, boss_alive, self.wave_manager.boss_incoming
        )

    def _handle_collisions(self) -> None:
        """Spatial grid broad-phase + narrow-phase collision checks."""
        grid = self.grid
        grid.clear()
        for en in self.enemies:
            if en.hp > 0:
                grid.insert(en, en.rect())
                for b in en.bullets:
                    if b.alive:
                        grid.insert(b, b.rect())
        if self.boss and self.boss.alive:
            grid.insert(self.boss, self.boss.rect())
            for b in self.boss.bullets:
                if b.alive:
                    grid.insert(b, b.rect())

        # Player bullets vs enemies/boss
        self._check_player_bullet_collisions(grid)

        # Enemy bullets/ships vs player
        self._check_player_damage(grid)

    def _check_player_bullet_collisions(self, grid: SpatialGrid) -> None:
        for b in self.player.bullets:
            if not b.alive:
                continue
            b_rect = b.rect()
            nearby = grid.query_circle(b.x, b.y, 50)
            for obj in nearby:
                if isinstance(obj, Enemy) and obj.hp > 0 and b_rect.colliderect(obj.rect()):
                    # ShieldBearer: front shield blocks incoming bullets
                    if hasattr(obj, "shield_blocks") and obj.shield_blocks(b):
                        self.bullet_pool.release(b)
                        break
                    # StealthEnemy: invisible enemies cannot be damaged
                    if hasattr(obj, "is_visible") and not obj.is_visible:
                        continue
                    obj.hp -= 1
                    # Piercing: keep bullet alive, decrement counter
                    if getattr(b, "piercing", False):
                        b.pierce_remaining -= 1
                        if b.pierce_remaining <= 0:
                            self.bullet_pool.release(b)
                    else:
                        self.bullet_pool.release(b)
                    if obj.hp <= 0:
                        self._on_enemy_killed(obj, b.dx, b.dy)
                    break
                elif isinstance(obj, Boss) and obj.hp > 0 and b_rect.colliderect(obj.rect()):
                    obj.hp -= 1
                    if getattr(b, "piercing", False):
                        b.pierce_remaining -= 1
                        if b.pierce_remaining <= 0:
                            self.bullet_pool.release(b)
                    else:
                        self.bullet_pool.release(b)
                    if obj.hp <= 0:
                        self._on_boss_killed(obj)
                    break

    def _on_enemy_killed(
        self,
        en: Enemy,
        bullet_dx: float = 0.0,
        bullet_dy: float = -1.0,
    ) -> None:
        """Handle enemy death: effects, combo, score, damage number, powerup, stats.

        Parameters
        ----------
        en:
            The enemy that was killed.
        bullet_dx, bullet_dy:
            The velocity vector of the bullet that landed the kill shot.
            Used to direct the floating damage number outward from impact.
            Defaults to straight-up (0, -1) when not available.
        """
        self.shockwaves.append(Shockwave(en.x, en.y, en.color))
        self.particle_pool.explode(
            self.particles, en.x, en.y, en.color,
            self.perf.scaled_particle_count(30),
        )
        self.combo_count += 1
        self.combo_timer = self.config.effective_combo_timeout
        self.achievements.check("combo", {"count": self.combo_count})
        combo_mult = min(self.combo_count, 8)
        points = int(
            ENEMY_KILL_SCORE_BASE * (int(self.difficulty) + 1)
            * combo_mult * self.config.effective_score_mult
        )
        self.score += points
        self.audio.play_sfx("explode")
        if self.combo_count > 1:
            self.audio.play_sfx("combo")
        self.stats_enemies_killed += 1
        self.achievements.check("enemy_killed", {"total": self.stats_enemies_killed})
        if self.combo_count > self.stats_max_combo:
            self.stats_max_combo = self.combo_count

        # ── Floating damage number ──────────────────────────────────────────
        dmg_text = (
            f"+{points} ×{combo_mult}"
            if self.combo_count > 1
            else f"+{points}"
        )
        self.damage_numbers.append(
            DamageNumber(
                text=dmg_text,
                x=en.x,
                y=en.y,
                bullet_dx=bullet_dx,
                bullet_dy=bullet_dy,
                color=en.color,
            )
        )
        if random.random() < self.config.effective_powerup_drop:
            # Use plugin registry for power-up creation when available
            if self.plugin_registry:
                ptype = self.plugin_registry.get_random_powerup_type()
                self.powerups.append(self.plugin_registry.create_powerup(ptype, en.x, en.y))
            else:
                ptype = random_powerup_type()
                self.powerups.append(PowerUp(en.x, en.y, ptype))
        # Event bus
        self.event_bus.emit(ENEMY_KILLED, {
            "type": getattr(en, "enemy_type", "standard"),
            "score": self.score, "combo": self.combo_count,
        })
        self.event_bus.emit(SCORE_CHANGED, {"score": self.score})
        if self.combo_count > 1:
            self.event_bus.emit(COMBO_CHANGED, {"count": self.combo_count})

    def _on_boss_killed(self, boss_obj: Boss) -> None:
        self.particle_pool.explode(
            self.particles, boss_obj.x, boss_obj.y, C_RED,
            self.perf.scaled_particle_count(80),
        )
        self.shake.trigger(25, 40)
        self.audio.play_sfx("explode")
        self.score += int(500 * (int(self.difficulty) + 1) * self.config.effective_score_mult)
        self.flash_alpha = 180
        self.achievements.check("boss_defeated")
        # Release boss bullets and discard immediately so remaining count drops
        # to 0, triggering the wave-completion check on the same frame.
        boss_obj.cleanup()
        self.boss = None
        # Event bus
        self.event_bus.emit(BOSS_DEFEATED, {"wave": self.wave_manager.current_wave, "score": self.score})
        self.event_bus.emit(SCORE_CHANGED, {"score": self.score})

    def _check_player_damage(self, grid: SpatialGrid) -> None:
        prect = self.player.rect()
        # Use circle broad-phase around player position
        nearby = grid.query_circle(self.player.x, self.player.y, 60)
        for obj in nearby:
            if isinstance(obj, Enemy) and obj.hp > 0:
                if obj.rect().colliderect(prect):
                    prev_hp = self.player.hp
                    self.player.hit(PLAYER_COLLISION_DAMAGE, self.sounds)
                    if self.player.hp < prev_hp:
                        self.damage_taken_this_wave += prev_hp - self.player.hp
                        self.effects.trigger_damage()
                    self.particle_pool.explode(
                        self.particles, obj.x, obj.y, obj.color,
                        self.perf.scaled_particle_count(20),
                    )
                    obj.hp = 0
                    self.shake.trigger(12, 18)
            elif isinstance(obj, Boss) and obj.hp > 0:
                if obj.rect().colliderect(prect):
                    prev_hp = self.player.hp
                    self.player.hit(PLAYER_COLLISION_DAMAGE, self.sounds)
                    if self.player.hp < prev_hp:
                        self.damage_taken_this_wave += prev_hp - self.player.hp
                        self.effects.trigger_damage()
                    self.particle_pool.explode(
                        self.particles, obj.x, obj.y, C_RED,
                        self.perf.scaled_particle_count(20),
                    )
                    self.shake.trigger(15, 20)
            elif isinstance(obj, Particle):
                continue
            elif hasattr(obj, "alive") and obj.alive:
                if obj.rect().colliderect(prect):
                    bx, by = obj.x, obj.y
                    prev_hp = self.player.hp
                    self.player.hit(PLAYER_HIT_DAMAGE, self.sounds)
                    if self.player.hp < prev_hp:
                        self.damage_taken_this_wave += prev_hp - self.player.hp
                        self.effects.trigger_damage()
                    obj.active = False
                    self.particle_pool.explode(
                        self.particles, bx, by, C_ORANGE,
                        self.perf.scaled_particle_count(10),
                    )
                    self.shake.trigger(6, 10)

    def _update_powerups(self) -> None:
        for p in self.powerups:
            p.update()
            if p.rect().colliderect(self.player.rect()):
                p.active = False
                self.audio.play_sfx("collect")
                self.stats_powerups_collected += 1
                self.achievements.check("powerup", {"total": self.stats_powerups_collected})
                self.event_bus.emit(POWERUP_COLLECTED, {"type": p.type, "total": self.stats_powerups_collected})
                if p.type == PowerUpType.SPREAD_SHOT:
                    self.player.active_powerups[PowerUpType.SPREAD_SHOT] = 8 * 60
                elif p.type == PowerUpType.SHIELD:
                    self.player.has_shield = True
                elif p.type == PowerUpType.HEALTH:
                    self.player.hp = min(self.player.max_hp,
                                         self.player.hp + POWERUP_HEALTH_RESTORE)
                elif p.type == PowerUpType.SPEED_BOOST:
                    self.player.active_powerups[PowerUpType.SPEED_BOOST] = 6 * 60
                else:
                    # Weapon power-ups: swap the player's weapon
                    from .weapons import (
                        SpreadWeapon, PiercingWeapon, RapidFireWeapon, HomingWeapon,
                    )
                    _weapon_map = {
                        PowerUpType.WEAPON_SPREAD:   SpreadWeapon,
                        PowerUpType.WEAPON_PIERCING: PiercingWeapon,
                        PowerUpType.WEAPON_RAPID:    RapidFireWeapon,
                        PowerUpType.WEAPON_HOMING:   HomingWeapon,
                    }
                    cls = _weapon_map.get(p.type)
                    if cls:
                        self.player.set_weapon(cls())
                        self._weapon_timer = WEAPON_POWERUP_DURATION
        self.powerups = [p for p in self.powerups if p.alive]

    def _update_particles(self) -> None:
        """Update all particles using numpy vectorised operations."""
        parts = self.particles
        n = len(parts)
        if n == 0:
            return

        # Pack particle state into numpy arrays for batch update
        xs = np.empty(n, dtype=np.float32)
        ys = np.empty(n, dtype=np.float32)
        vxs = np.empty(n, dtype=np.float32)
        vys = np.empty(n, dtype=np.float32)
        lifes = np.empty(n, dtype=np.int32)
        for i, p in enumerate(parts):
            xs[i] = p.x
            ys[i] = p.y
            vxs[i] = p.vx
            vys[i] = p.vy
            lifes[i] = p.life

        # Vectorised physics step
        xs += vxs
        ys += vys
        vys += PARTICLE_GRAVITY
        vxs *= PARTICLE_FRICTION
        lifes -= 1

        # Write results back
        alive_parts: list[Particle] = []
        for i, p in enumerate(parts):
            p.x = float(xs[i])
            p.y = float(ys[i])
            p.vx = float(vxs[i])
            p.vy = float(vys[i])
            p.life = int(lifes[i])
            if p.alive:
                alive_parts.append(p)
            else:
                self.particle_pool.release(p)
        self.particles = alive_parts

    def _update_shockwaves(self) -> None:
        for sw in self.shockwaves:
            sw.update()
        self.shockwaves = [sw for sw in self.shockwaves if sw.alive]

    def _update_damage_numbers(self) -> None:
        """Advance all damage numbers and cull dead ones."""
        alive: list[DamageNumber] = []
        for dn in self.damage_numbers:
            dn.update()
            if dn.alive:
                alive.append(dn)
        self.damage_numbers = alive

    def _update_gameover(self) -> None:
        """Update particles on game-over screen using numpy vectorised ops."""
        parts = self.particles
        n = len(parts)
        if n == 0:
            self.frame += 1
            return

        xs = np.empty(n, dtype=np.float32)
        ys = np.empty(n, dtype=np.float32)
        vxs = np.empty(n, dtype=np.float32)
        vys = np.empty(n, dtype=np.float32)
        lifes = np.empty(n, dtype=np.int32)
        for i, p in enumerate(parts):
            xs[i] = p.x; ys[i] = p.y
            vxs[i] = p.vx; vys[i] = p.vy
            lifes[i] = p.life

        xs += vxs; ys += vys
        vys += PARTICLE_GRAVITY
        vxs *= PARTICLE_FRICTION
        lifes -= 1

        alive_parts: list[Particle] = []
        for i, p in enumerate(parts):
            p.x = float(xs[i]); p.y = float(ys[i])
            p.vx = float(vxs[i]); p.vy = float(vys[i])
            p.life = int(lifes[i])
            if p.alive:
                alive_parts.append(p)
            else:
                self.particle_pool.release(p)
        self.particles = alive_parts
        self.frame += 1

    # ── draw ──────────────────────────────────────────────────────────────

    def _draw(self) -> None:
        g = self.gsurf
        g.fill(C_BG)

        # Parallax star layers (batch-rendered per layer)
        draw_star_layer(g, self.stars, 1)
        for n in self.nebulae:
            n.draw(g)
        draw_star_layer(g, self.stars, 2)
        draw_star_layer(g, self.stars, 3)

        # State-specific drawing
        if self.state == GameState.TITLE:
            self._draw_title(g)
        elif self.state == GameState.PLAYING:
            self._draw_playing(g)
        elif self.state == GameState.PAUSED:
            self._draw_paused(g)
        elif self.state == GameState.GAME_OVER:
            self._draw_gameover(g)
        elif self.state == GameState.UPGRADE_SHOP:
            self._draw_upgrade_shop_state(g)

        # Shockwaves + particles (all states, batch-rendered)
        for sw in self.shockwaves:
            sw.draw(g)
        draw_particles_batch(g, self.particles)

        # Screen effects (vignette + chromatic aberration)
        hp_ratio = self.player.hp / self.player.max_hp if self.player.max_hp else 1.0
        self.effects.draw(g, hp_ratio)

        # Screen flash
        if self.flash_alpha > 0:
            self._flash_surf.fill((255, 255, 255, self.flash_alpha))
            g.blit(self._flash_surf, (0, 0))

        # Transition overlay
        if self.transition_alpha > 0:
            self._transition_surf.fill((0, 0, 0, self.transition_alpha))
            g.blit(self._transition_surf, (0, 0))

        # Debug overlay + colliders (drawn on gsurf before final blit)
        self.debug.draw_colliders(g, self)
        self.debug.draw(g, self.sfont, self)

        # Achievement toast
        self.achievements.update_toasts()
        toast = self.achievements.get_current_toast()
        if toast:
            self._draw_achievement_toast(g, toast)

        # Blit to screen with shake
        ox, oy = self.shake.offset()
        self.screen.fill(C_BLACK)
        self.screen.blit(g, (ox, oy))
        pygame.display.flip()

    def _draw_title(self, g: pygame.Surface) -> None:
        draw_title_screen(
            g, self.fonts, self.title_tick, self.high_score,
            self.volume_controller.get_sfx_volume(),
        )

        # Draw difficulty selector and store rects for mouse hit-testing.
        self._diff_rects = draw_difficulty_selector(
            g, self.fonts, self.selected_difficulty,
            hovered_index=self._hovered_diff,
        )

        # Draw bottom navigation buttons and store rects.
        has_save = bool(self.save_state_mgr and self.save_state_mgr.has_save())
        btn_rects = draw_title_buttons(
            g, self.fonts,
            multiplayer_active=self.multiplayer.is_multiplayer(),
            credits=self.upgrade_mgr.credits if self.upgrade_mgr else None,
            has_save=has_save,
            hovered_mode=self._hovered_mode,
            hovered_upgrade=self._hovered_upgrade,
            hovered_continue=self._hovered_continue,
        )
        self._mode_rect = btn_rects["mode"]
        self._upgrade_rect = btn_rects["upgrade"]
        self._continue_rect = btn_rects["continue"]

    def _draw_playing(self, g: pygame.Surface) -> None:
        self._draw_entities(g)
        self.player.draw(g)
        self._draw_hud_and_overlays(g)
        # Damage numbers drawn above HUD, below tutorial
        draw_damage_numbers(g, self.damage_numbers, self.sfont)
        # Tutorial hints
        if self.show_tutorial and self.tutorial_timer > 0:
            self._draw_tutorial(g)

    def _draw_paused(self, g: pygame.Surface) -> None:
        self._draw_entities(g)
        self.player.draw(g)
        self._draw_hud_and_overlays(g)
        draw_pause_overlay(g, self.fonts)
        draw_audio_settings(g, self.fonts, self.audio.volume_controller.get_sfx_volume(), self.audio.volume_controller.get_music_volume())

    def _draw_gameover(self, g: pygame.Surface) -> None:
        for en in self.enemies:
            en.draw(g)
        current_high = load_high_score()
        current_stats = self._build_stats_dict()
        draw_gameover(g, self.score, current_high, self.is_new_high,
                      self.frame, self.bigfont, self.font, self.sfont,
                      current_stats, self.best_stats)

    def _draw_entities(self, g: pygame.Surface) -> None:
        for en in self.enemies:
            en.draw(g)
        if self.boss and self.boss.alive:
            self.boss.draw(g)
        for p in self.powerups:
            p.draw(g)

    def _draw_hud_and_overlays(self, g: pygame.Surface) -> None:
        draw_hud(g, self.player.hp, self.score, self.difficulty,
                 self.font, self.sfont, self.combo_count, self.combo_timer,
                 self.wave_manager.current_wave, self.player.max_hp)
        # Wave banner
        if self.wave_manager.showing_banner:
            text = self.wave_manager.get_banner_text()
            surf = self.bigfont.render(text, True, C_YELLOW)
            g.blit(surf, (W // 2 - surf.get_width() // 2, H // 2 - 50))
        # Boss HP bar
        if self.boss and self.boss.alive:
            draw_boss_hp_bar(g, self.boss)

    def _draw_tutorial(self, g: pygame.Surface) -> None:
        alpha = int(255 * (self.tutorial_timer / self.config.tutorial_duration))
        hint_surf = pygame.Surface((W, 100), pygame.SRCALPHA)
        hint_surf.fill((0, 0, 0, int(alpha * 0.7)))
        hints = [
            ("WASD / Arrows = Move", C_WHITE),
            ("SPACE = Shoot", C_WHITE),
            ("P = Pause", C_WHITE),
            ("Collect power-ups for bonuses!", C_CYAN),
        ]
        for i, (text, color) in enumerate(hints):
            s = self.sfont.render(text, True, color)
            hint_surf.blit(s, (W // 2 - s.get_width() // 2, 15 + i * 20))
        hint_surf.set_alpha(alpha)
        g.blit(hint_surf, (0, H - 120))

    def _draw_achievement_toast(self, g: pygame.Surface, ach) -> None:
        """Draw a sliding achievement notification in the top-right."""
        timer = self.achievements.get_toast_timer()
        # Slide in/out animation
        if timer > 150:
            # Sliding in (first 30 frames)
            progress = (180 - timer) / 30
        elif timer < 30:
            # Sliding out (last 30 frames)
            progress = timer / 30
        else:
            progress = 1.0

        toast_w = 250
        toast_h = 45
        offset_x = int(toast_w * (1 - progress))
        x = W - toast_w - 15 + offset_x
        y = 15

        # Background
        bg = pygame.Surface((toast_w, toast_h), pygame.SRCALPHA)
        bg.fill((10, 10, 30, 200))
        g.blit(bg, (x, y))
        pygame.draw.rect(g, ach.color, (x, y, toast_w, toast_h), 2, border_radius=4)

        # Icon (colored square)
        pygame.draw.rect(g, ach.color, (x + 8, y + 8, 28, 28), border_radius=3)

        # Text
        name = self.sfont.render(ach.name, True, C_WHITE)
        desc = self.sfont.render(ach.description, True, (150, 150, 170))
        g.blit(name, (x + 44, y + 6))
        g.blit(desc, (x + 44, y + 24))

    # ── Upgrade Shop ─────────────────────────────────────────────────────────────

    def _handle_upgrade_shop_input(self, ev: pygame.event.Event) -> None:
        """Navigate and purchase upgrades."""
        if not self.upgrade_mgr:
            self.state = GameState.TITLE
            return
        upgrades = self.upgrade_mgr.all_upgrades()
        n = len(upgrades)
        if ev.key == pygame.K_LEFT:
            self._upgrade_selected = (self._upgrade_selected - 1) % n
        elif ev.key == pygame.K_RIGHT:
            self._upgrade_selected = (self._upgrade_selected + 1) % n
        elif ev.key == pygame.K_SPACE:
            uid = upgrades[self._upgrade_selected].id
            self.upgrade_mgr.purchase(uid)
        elif ev.key in (pygame.K_ESCAPE, pygame.K_q, pygame.K_u):
            self.state = GameState.TITLE

    def _draw_upgrade_shop_state(self, g: pygame.Surface) -> None:
        if self.upgrade_mgr:
            shop_rects = draw_upgrade_shop(
                g, self.fonts, self.upgrade_mgr,
                selected=self._upgrade_selected,
                hovered_card=self._hovered_shop_card,
                hovered_back=self._hovered_shop_back,
            )
            self._shop_card_rects = shop_rects["cards"]
            self._shop_back_rect = shop_rects["back"]
