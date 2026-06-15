"""Game class – encapsulates the full game session state and loop."""

from __future__ import annotations

import random
import sys

import pygame

from .achievements import AchievementManager
from .audio import build_sounds, play, set_all_volumes
from .audio_manager import AudioManager
from .config import ALL_PRESETS, GameConfig
from .constants import (
    C_BG, C_BLACK, C_CYAN, C_ORANGE, C_RED, C_WHITE, C_YELLOW,
    ENEMY_KILL_SCORE_BASE, FPS, H, MAX_DIFFICULTY, N_STARS,
    P_HP_MAX, PLAYER_COLLISION_DAMAGE, PLAYER_HIT_DAMAGE,
    SAMPLE_RATE, TITLE, W, POWERUP_HEALTH_RESTORE,
)
from .debug import DebugOverlay
from .effects import ScreenEffects
from .entities import (
    BulletPool, Enemy, Nebula, Particle, ParticlePool, Player, ScreenShake,
    Shockwave, Star, create_enemy,
)
from .highscore import load_high_score, save_high_score
from .stats import load_stats, save_stats
from .powerups import PowerUp, PowerUpType, random_powerup_type
from .rendering import draw_boss_hp_bar, draw_hud
from .spatial import SpatialGrid
from .state import GameState
from .ui import draw_audio_settings, draw_difficulty_selector, draw_gameover, draw_pause_overlay, draw_title_screen
from .waves import Boss, WaveManager


class Game:
    """One full play session (title -> game-over -> restart/quit)."""

    def __init__(self, screen: pygame.Surface, clock: pygame.time.Clock,
                 sounds: dict, fonts: dict) -> None:
        self.screen = screen
        self.clock = clock
        self.sounds = sounds
        self.fonts = fonts
        self.sfont = fonts["small"]
        self.font = fonts["med"]
        self.bigfont = fonts["big"]

        # Surface drawn onto (with shake offset) then blitted to screen
        self.gsurf = pygame.Surface((W, H))

        # ── persistent state ──────────────────────────────────────────────
        self.high_score = load_high_score()
        self.best_stats = load_stats()
        self.show_tutorial = all(v == 0 for v in self.best_stats.values())
        self.debug = DebugOverlay()
        self.achievements = AchievementManager()
        self.effects = ScreenEffects()
        self.damage_taken_this_wave = 0  # for no_damage achievement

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

        # Volume
        self.master_volume = 0.8

        # Stats tracking
        self.stats_enemies_killed = 0
        self.stats_shots_fired = 0
        self.stats_max_combo = 0
        self.stats_powerups_collected = 0
        self.stats_time_survived = 0

        # Tutorial
        self.tutorial_timer = self.config.tutorial_duration

        # Title tick
        self.title_tick = 0

        # Difficulty selection
        self.selected_difficulty = 1  # NORMAL index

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
        self.stats_enemies_killed = 0
        self.stats_shots_fired = 0
        self.stats_max_combo = 0
        self.stats_powerups_collected = 0
        self.stats_time_survived = 0

    # ── main loop ─────────────────────────────────────────────────────────

    def run(self) -> None:
        """Main game loop. Returns when the player quits."""
        while True:
            self.clock.tick(FPS)
            self.debug.record_fps(self.clock.get_fps())
            self._handle_events()
            self._update()
            self._draw()

    # ── events ────────────────────────────────────────────────────────────

    def _handle_events(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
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
                    self.master_volume = min(1.0, self.master_volume + 0.1)
                    self.audio.set_sfx_volume(self.master_volume)
                    self.audio.set_music_volume(self.master_volume)
                elif ev.key == pygame.K_MINUS:
                    self.master_volume = max(0.0, self.master_volume - 0.1)
                    self.audio.set_sfx_volume(self.master_volume)
                    self.audio.set_music_volume(self.master_volume)
                # Per-category volume keys (paused only)
                elif self.state == GameState.PAUSED:
                    if ev.key == pygame.K_LEFTBRACKET:
                        self.audio.set_music_volume(self.audio.music_volume - 0.1)
                    elif ev.key == pygame.K_RIGHTBRACKET:
                        self.audio.set_music_volume(self.audio.music_volume + 0.1)
                    elif ev.key == pygame.K_SEMICOLON:
                        self.audio.set_sfx_volume(self.audio.sfx_volume - 0.1)
                    elif ev.key == pygame.K_QUOTE:
                        self.audio.set_sfx_volume(self.audio.sfx_volume + 0.1)

                # State-specific handlers
                handler = {
                    GameState.TITLE: self._handle_title_input,
                    GameState.PLAYING: self._handle_playing_input,
                    GameState.PAUSED: self._handle_paused_input,
                    GameState.GAME_OVER: self._handle_gameover_input,
                }.get(self.state)
                if handler:
                    result = handler(ev)
                    if result == "quit":
                        return

    def _handle_title_input(self, ev: pygame.event.Event) -> None:
        if ev.key == pygame.K_LEFT:
            self.selected_difficulty = max(0, self.selected_difficulty - 1)
        elif ev.key == pygame.K_RIGHT:
            self.selected_difficulty = min(len(ALL_PRESETS) - 1, self.selected_difficulty + 1)
        elif ev.key == pygame.K_SPACE:
            self.transition_state = "out"
            self.transition_target_state = GameState.PLAYING
            self._start_new_game()

    def _handle_playing_input(self, ev: pygame.event.Event) -> None:
        if ev.key in (pygame.K_p, pygame.K_ESCAPE):
            self.state = GameState.PAUSED
            self._set_bgm_volumes(0)

    def _handle_paused_input(self, ev: pygame.event.Event) -> None:
        if ev.key in (pygame.K_p, pygame.K_ESCAPE):
            self.state = GameState.PLAYING
            self._set_bgm_volumes(self.master_volume)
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
        play(self.sounds, "gameover", self.master_volume)
        self.particle_pool.explode(self.particles, self.player.x, self.player.y, C_CYAN, 55)
        self.shake.trigger(22, 35)
        self.flash_alpha = 180
        self.is_new_high = save_high_score(self.score)
        if not self.is_new_high:
            self.high_score = load_high_score()
        current_stats = self._build_stats_dict()
        self.best_stats = save_stats(current_stats)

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

        # Stars + nebulae
        for s in self.stars:
            s.update()
        for n in self.nebulae:
            n.update()

        # Player
        keys = pygame.key.get_pressed()
        self.player.update(keys, self.sounds)
        self.stats_shots_fired += self.player.shots_fired
        self.player.shots_fired = 0

        # Wave spawning
        should_spawn, spawn_type = self.wave_manager.update()
        if should_spawn:
            if spawn_type == "boss":
                self.boss = Boss(self.difficulty, self.bullet_pool, self.config)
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
            self.wave_manager.start_wave(self.wave_manager.current_wave + 1)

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
            nearby = grid.query(b.rect())
            for obj in nearby:
                if isinstance(obj, Enemy) and obj.hp > 0 and b.rect().colliderect(obj.rect()):
                    obj.hp -= 1
                    self.bullet_pool.release(b)
                    if obj.hp <= 0:
                        self._on_enemy_killed(obj)
                    break
                elif isinstance(obj, Boss) and obj.hp > 0 and b.rect().colliderect(obj.rect()):
                    obj.hp -= 1
                    self.bullet_pool.release(b)
                    if obj.hp <= 0:
                        self._on_boss_killed(obj)
                    break

    def _on_enemy_killed(self, en: Enemy) -> None:
        """Handle enemy death: effects, combo, score, powerup, stats."""
        self.shockwaves.append(Shockwave(en.x, en.y, en.color))
        self.particle_pool.explode(self.particles, en.x, en.y, en.color, 30)
        self.combo_count += 1
        self.combo_timer = self.config.effective_combo_timeout
        self.achievements.check("combo", {"count": self.combo_count})
        combo_mult = min(self.combo_count, 8)
        self.score += int(ENEMY_KILL_SCORE_BASE * (int(self.difficulty) + 1)
                          * combo_mult * self.config.effective_score_mult)
        self.audio.play_sfx("explode")
        if self.combo_count > 1:
            self.audio.play_sfx("combo")
        self.stats_enemies_killed += 1
        self.achievements.check("enemy_killed", {"total": self.stats_enemies_killed})
        if self.combo_count > self.stats_max_combo:
            self.stats_max_combo = self.combo_count
        if random.random() < self.config.effective_powerup_drop:
            ptype = random_powerup_type()
            self.powerups.append(PowerUp(en.x, en.y, ptype))

    def _on_boss_killed(self, boss_obj: Boss) -> None:
        self.particle_pool.explode(self.particles, boss_obj.x, boss_obj.y, C_RED, 80)
        self.shake.trigger(25, 40)
        self.audio.play_sfx("explode")
        self.score += int(500 * (int(self.difficulty) + 1) * self.config.effective_score_mult)
        self.flash_alpha = 180
        self.achievements.check("boss_defeated")

    def _check_player_damage(self, grid: SpatialGrid) -> None:
        prect = self.player.rect()
        nearby = grid.query(prect)
        for obj in nearby:
            if isinstance(obj, Enemy) and obj.hp > 0:
                if obj.rect().colliderect(prect):
                    prev_hp = self.player.hp
                    self.player.hit(PLAYER_COLLISION_DAMAGE, self.sounds)
                    if self.player.hp < prev_hp:
                        self.damage_taken_this_wave += prev_hp - self.player.hp
                        self.effects.trigger_damage()
                    self.particle_pool.explode(self.particles, obj.x, obj.y, obj.color, 20)
                    obj.hp = 0
                    self.shake.trigger(12, 18)
            elif isinstance(obj, Boss) and obj.hp > 0:
                if obj.rect().colliderect(prect):
                    prev_hp = self.player.hp
                    self.player.hit(PLAYER_COLLISION_DAMAGE, self.sounds)
                    if self.player.hp < prev_hp:
                        self.damage_taken_this_wave += prev_hp - self.player.hp
                        self.effects.trigger_damage()
                    self.particle_pool.explode(self.particles, obj.x, obj.y, C_RED, 20)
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
                    self.particle_pool.explode(self.particles, bx, by, C_ORANGE, 10)
                    self.shake.trigger(6, 10)

    def _update_powerups(self) -> None:
        for p in self.powerups:
            p.update()
            if p.rect().colliderect(self.player.rect()):
                p.active = False
                self.audio.play_sfx("collect")
                self.stats_powerups_collected += 1
                self.achievements.check("powerup", {"total": self.stats_powerups_collected})
                if p.type == PowerUpType.SPREAD_SHOT:
                    self.player.active_powerups[PowerUpType.SPREAD_SHOT] = 8 * 60
                elif p.type == PowerUpType.SHIELD:
                    self.player.has_shield = True
                elif p.type == PowerUpType.HEALTH:
                    self.player.hp = min(self.player.max_hp,
                                         self.player.hp + POWERUP_HEALTH_RESTORE)
                elif p.type == PowerUpType.SPEED_BOOST:
                    self.player.active_powerups[PowerUpType.SPEED_BOOST] = 6 * 60
        self.powerups = [p for p in self.powerups if p.alive]

    def _update_particles(self) -> None:
        for p in self.particles:
            p.update()
        alive: list[Particle] = []
        for p in self.particles:
            if p.alive:
                alive.append(p)
            else:
                self.particle_pool.release(p)
        self.particles = alive

    def _update_shockwaves(self) -> None:
        for sw in self.shockwaves:
            sw.update()
        self.shockwaves = [sw for sw in self.shockwaves if sw.alive]

    def _update_gameover(self) -> None:
        for p in self.particles:
            p.update()
        alive: list[Particle] = []
        for p in self.particles:
            if p.alive:
                alive.append(p)
            else:
                self.particle_pool.release(p)
        self.particles = alive
        self.frame += 1

    # ── draw ──────────────────────────────────────────────────────────────

    def _draw(self) -> None:
        g = self.gsurf
        g.fill(C_BG)

        # Parallax star layers
        for s in self.stars:
            if s.layer == 1:
                s.draw(g)
        for n in self.nebulae:
            n.draw(g)
        for s in self.stars:
            if s.layer == 2:
                s.draw(g)
        for s in self.stars:
            if s.layer == 3:
                s.draw(g)

        # State-specific drawing
        if self.state == GameState.TITLE:
            self._draw_title(g)
        elif self.state == GameState.PLAYING:
            self._draw_playing(g)
        elif self.state == GameState.PAUSED:
            self._draw_paused(g)
        elif self.state == GameState.GAME_OVER:
            self._draw_gameover(g)

        # Shockwaves + particles (all states)
        for sw in self.shockwaves:
            sw.draw(g)
        for p in self.particles:
            p.draw(g)

        # Screen effects (vignette + chromatic aberration)
        hp_ratio = self.player.hp / self.player.max_hp if self.player.max_hp else 1.0
        self.effects.draw(g, hp_ratio)

        # Screen flash
        if self.flash_alpha > 0:
            fs = pygame.Surface((W, H), pygame.SRCALPHA)
            fs.fill((255, 255, 255, self.flash_alpha))
            g.blit(fs, (0, 0))

        # Transition overlay
        if self.transition_alpha > 0:
            ts = pygame.Surface((W, H), pygame.SRCALPHA)
            ts.fill((0, 0, 0, self.transition_alpha))
            g.blit(ts, (0, 0))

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
        draw_title_screen(g, self.fonts, self.title_tick, self.high_score, self.master_volume)
        draw_difficulty_selector(g, self.fonts, self.selected_difficulty)

    def _draw_playing(self, g: pygame.Surface) -> None:
        self._draw_entities(g)
        self.player.draw(g)
        self._draw_hud_and_overlays(g)
        # Tutorial hints
        if self.show_tutorial and self.tutorial_timer > 0:
            self._draw_tutorial(g)

    def _draw_paused(self, g: pygame.Surface) -> None:
        self._draw_entities(g)
        self.player.draw(g)
        self._draw_hud_and_overlays(g)
        draw_pause_overlay(g, self.fonts)
        draw_audio_settings(g, self.fonts, self.audio.sfx_volume, self.audio.music_volume)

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
