"""Core game loop, event handling, and orchestration."""

from __future__ import annotations

import random
import sys

import pygame

from .audio import build_sounds, play
from .constants import (
    C_BG, C_BLACK, C_ORANGE, C_RED, C_CYAN, C_WHITE,
    ENEMY_KILL_SCORE_BASE, FPS, H, MAX_DIFFICULTY, MAX_PARTICLES,
    N_STARS, PLAYER_COLLISION_DAMAGE, PLAYER_HIT_DAMAGE, SAMPLE_RATE, TITLE, W,
)
from .entities import (
    BulletPool, Enemy, Particle, ParticlePool, Player, ScreenShake, SpawnCtrl,
    Star, create_enemy,
)
from .highscore import load_high_score, save_high_score
from .rendering import draw_hud
from .spatial import SpatialGrid
from .state import GameState
from .ui import draw_gameover, draw_pause_overlay, draw_title_screen


def run_game(screen: pygame.Surface, clock: pygame.time.Clock,
             sounds: dict, fonts: dict) -> None:
    """Run one full play session (title → game-over → restart/quit)."""
    sfont = fonts["small"]
    font = fonts["med"]
    bigfont = fonts["big"]

    # ── shared state ───────────────────────────────────────────────────────────
    bullet_pool = BulletPool()
    particle_pool = ParticlePool()
    grid = SpatialGrid()

    player = Player(bullet_pool)
    enemies: list[Enemy] = []
    particles: list[Particle] = []
    stars = [Star(rand_y=True) for _ in range(N_STARS)]
    shake = ScreenShake()
    spawner = SpawnCtrl()
    score = 0
    frame = 0
    difficulty = 0.0
    state = GameState.TITLE
    high_score = load_high_score()
    is_new_high = False

    # title-screen also uses a tick counter (same as frame)
    title_tick = 0

    # game surface (blitted with shake offset onto screen)
    gsurf = pygame.Surface((W, H))

    # start drone loop
    bgm = sounds.get("bgm")
    if bgm:
        bgm.play(-1)

    while True:
        clock.tick(FPS)

        # ── events ──────────────────────────────────────────────────────────
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if state == GameState.TITLE:
                    if ev.key == pygame.K_SPACE:
                        state = GameState.PLAYING
                        # reset game state for a fresh start
                        bullet_pool = BulletPool()
                        particle_pool = ParticlePool()
                        grid = SpatialGrid()
                        player = Player(bullet_pool)
                        enemies = []
                        particles = []
                        spawner = SpawnCtrl()
                        score = 0
                        frame = 0
                        difficulty = 0.0
                        is_new_high = False

                elif state == GameState.PLAYING:
                    if ev.key in (pygame.K_p, pygame.K_ESCAPE):
                        state = GameState.PAUSED
                        if bgm:
                            bgm.pause()

                elif state == GameState.PAUSED:
                    if ev.key in (pygame.K_p, pygame.K_ESCAPE):
                        state = GameState.PLAYING
                        if bgm:
                            bgm.unpause()
                    elif ev.key == pygame.K_q:
                        if bgm: bgm.stop()
                        return  # quit to outer loop (which exits)

                elif state == GameState.GAME_OVER:
                    if ev.key == pygame.K_r:
                        if bgm: bgm.stop()
                        return  # restart (outer loop re-enters)
                    if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                        if bgm: bgm.stop()
                        pygame.quit(); sys.exit()

        # ── update ──────────────────────────────────────────────────────────
        if state == GameState.TITLE:
            title_tick += 1
            for s in stars:
                s.update()

        elif state == GameState.PLAYING:
            frame += 1
            difficulty = min(MAX_DIFFICULTY, frame / (FPS * 10))

            for s in stars:
                s.update()

            keys = pygame.key.get_pressed()
            player.update(keys, sounds)

            # spawn
            enemy_type = spawner.tick(difficulty)
            if enemy_type:
                enemies.append(create_enemy(enemy_type, difficulty, bullet_pool))
                if difficulty > 3 and random.random() < 0.35:
                    types = ["scout", "standard"]
                    if difficulty >= 3:
                        types.append("bomber")
                    if difficulty >= 5:
                        types.append("sniper")
                    extra_type = random.choice(types)
                    enemies.append(create_enemy(extra_type, difficulty, bullet_pool))

            for en in enemies:
                en.update(player.x, player.y, difficulty, sounds)

            # ── spatial grid collision ──────────────────────────────────────
            grid.clear()
            for en in enemies:
                if en.hp > 0:
                    grid.insert(en, en.rect())
                    for b in en.bullets:
                        if b.alive:
                            grid.insert(b, b.rect())

            # player bullets vs enemies
            for b in player.bullets:
                if not b.alive:
                    continue
                nearby = grid.query(b.rect())
                for obj in nearby:
                    if not isinstance(obj, Enemy):
                        continue
                    en = obj
                    if en.hp > 0 and b.rect().colliderect(en.rect()):
                        en.hp -= 1
                        b.y = -9999
                        b.active = False
                        if en.hp <= 0:
                            particle_pool.explode(
                                particles, en.x, en.y, en.color, 30)
                            score += ENEMY_KILL_SCORE_BASE * (int(difficulty) + 1)
                            play(sounds, "explode")
                        break

            # enemy bullets + enemy ships vs player
            prect = player.rect()
            nearby_player = grid.query(prect)
            for obj in nearby_player:
                if isinstance(obj, Enemy) and obj.hp > 0:
                    if obj.rect().colliderect(prect):
                        player.hit(PLAYER_COLLISION_DAMAGE, sounds)
                        particle_pool.explode(
                            particles, obj.x, obj.y, obj.color, 20)
                        obj.hp = 0
                        shake.trigger(12, 18)
                elif isinstance(obj, Particle):
                    continue  # skip any particles that shouldn't be in grid
                elif hasattr(obj, "alive") and obj.alive:
                    # enemy bullet
                    if obj.rect().colliderect(prect):
                        bx, by = obj.x, obj.y
                        player.hit(PLAYER_HIT_DAMAGE, sounds)
                        obj.y = H + 9999
                        obj.active = False
                        particle_pool.explode(
                            particles, bx, by, C_ORANGE, 10)
                        shake.trigger(6, 10)

            # remove dead enemies and release their bullets
            alive_enemies: list[Enemy] = []
            for e in enemies:
                if e.alive:
                    alive_enemies.append(e)
                else:
                    e.cleanup()
            enemies = alive_enemies

            for p in particles:
                p.update()
            alive_particles: list[Particle] = []
            for p in particles:
                if p.alive:
                    alive_particles.append(p)
                else:
                    particle_pool.release(p)
            particles = alive_particles

            if not player.alive:
                state = GameState.GAME_OVER
                if bgm:
                    bgm.stop()
                play(sounds, "gameover")
                particle_pool.explode(
                    particles, player.x, player.y, C_CYAN, 55)
                shake.trigger(22, 35)
                # check high score
                is_new_high = save_high_score(score)
                if not is_new_high:
                    high_score = load_high_score()

        elif state == GameState.PAUSED:
            # nothing updates
            pass

        elif state == GameState.GAME_OVER:
            # particles still animate on game-over screen
            for p in particles:
                p.update()
            alive_particles_go: list[Particle] = []
            for p in particles:
                if p.alive:
                    alive_particles_go.append(p)
                else:
                    particle_pool.release(p)
            particles = alive_particles_go
            frame += 1  # keep tick advancing for animation

        # ── draw ────────────────────────────────────────────────────────────
        gsurf.fill(C_BG)
        for s in stars:
            s.draw(gsurf)

        if state == GameState.TITLE:
            draw_title_screen(gsurf, fonts, title_tick, high_score)

        elif state == GameState.PLAYING:
            for en in enemies:
                en.draw(gsurf)
            player.draw(gsurf)
            draw_hud(gsurf, player.hp, score, difficulty, font, sfont)

        elif state == GameState.PAUSED:
            for en in enemies:
                en.draw(gsurf)
            player.draw(gsurf)
            draw_hud(gsurf, player.hp, score, difficulty, font, sfont)
            draw_pause_overlay(gsurf, fonts)

        elif state == GameState.GAME_OVER:
            for en in enemies:
                en.draw(gsurf)
            current_high = load_high_score()
            draw_gameover(gsurf, score, current_high, is_new_high,
                          frame, bigfont, font, sfont)

        for p in particles:
            p.draw(gsurf)

        ox, oy = shake.offset()
        screen.fill(C_BLACK)
        screen.blit(gsurf, (ox, oy))
        pygame.display.flip()


def main() -> None:
    """Entry point – initialise pygame and loop run_game forever."""
    pygame.init()
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)

    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    fonts = {
        "small": pygame.font.SysFont("monospace", 16, bold=True),
        "med": pygame.font.SysFont("monospace", 22, bold=True),
        "big": pygame.font.SysFont("monospace", 58, bold=True),
    }

    sounds = build_sounds()

    while True:  # outer loop = restart support
        run_game(screen, clock, sounds, fonts)