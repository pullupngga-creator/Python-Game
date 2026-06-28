"""All constants, palette, and named magic numbers for PYKILLER."""

# ── Window ─────────────────────────────────────────────────────────────────────
# Base design resolution – all game coordinates are authored for this size.
BASE_W, BASE_H = 900, 700

# Active resolution – may be overridden via PYKILLER_WIDTH / PYKILLER_HEIGHT
# environment variables for different display setups.
import os as _os
W = int(_os.environ.get("PYKILLER_WIDTH", BASE_W))
H = int(_os.environ.get("PYKILLER_HEIGHT", BASE_H))
del _os

# Scale factors for converting design coordinates to actual screen coordinates
SCALE_X = W / BASE_W
SCALE_Y = H / BASE_H

FPS = 60
TITLE = "PYKILLER"

# ── Palette ────────────────────────────────────────────────────────────────────
C_BG = (5, 5, 20)
C_BLACK = (0, 0, 0)
C_WHITE = (255, 255, 255)
C_GREY = (110, 110, 130)
C_DARK_GREY = (25, 25, 40)
C_CYAN = (0, 210, 255)
C_CYAN_D = (0, 100, 160)
C_GREEN = (50, 255, 100)
C_GREEN_D = (20, 150, 60)
C_RED = (255, 45, 45)
C_ORANGE = (255, 155, 25)
C_YELLOW = (255, 240, 50)
C_PURPLE = (175, 55, 255)
C_PINK = (255, 75, 175)

ENEMY_PALETTES = [C_RED, C_ORANGE, C_PURPLE, C_PINK, C_YELLOW]

# ── Player ─────────────────────────────────────────────────────────────────────
P_SPEED = 5
P_HP_MAX = 100
P_SHOOT_CD = 16  # frames between player shots
P_W, P_H = 36, 44
P_START_Y = H - 80  # initial player Y position

# ── Enemy ──────────────────────────────────────────────────────────────────────
E_W, E_H = 30, 36
E_BASE_SHOOT = 0.003  # probability per enemy per frame
E_SHOOT_DIFF_SCALE = 0.14  # difficulty multiplier on shoot chance

# ── Bullets ────────────────────────────────────────────────────────────────────
B_SPD = 11  # player bullet speed
EB_SPD = 5  # enemy bullet speed
B_R = 5  # bullet radius

# ── Particles ──────────────────────────────────────────────────────────────────
PART_LIFE = 44  # frames
MAX_PARTICLES = 400

# ── Stars ──────────────────────────────────────────────────────────────────────
N_STARS = 200

# ── Difficulty ─────────────────────────────────────────────────────────────────
MAX_DIFFICULTY = 15

# ── Player combat ──────────────────────────────────────────────────────────────
INVINCIBILITY_FRAMES = 55
DIAGONAL_FACTOR = 0.7071
HOMING_BASE = 0.005
HOMING_DIFF_SCALE = 0.04
PLAYER_HIT_DAMAGE = 12
PLAYER_COLLISION_DAMAGE = 30
ENEMY_KILL_SCORE_BASE = 10

# ── Scout ──────────────────────────────────────────────────────────────────────
SCOUT_W, SCOUT_H = 22, 22
SCOUT_SPEED_MULT = 2.5

# ── Bomber ─────────────────────────────────────────────────────────────────────
BOMBER_W, BOMBER_H = 40, 44
BOMBER_SHOOT_INTERVAL = 120  # frames
BOMBER_HP_BASE = 3

# ── Sniper ──────────────────────────────────────────────────────────────────────
SNIPER_W, SNIPER_H = 24, 40
SNIPER_SHOOT_INTERVAL = 90
SNIPER_STOP_Y = 150

# ── Swarm ──────────────────────────────────────────────────────────────────────
SWARM_W, SWARM_H = 16, 16
SWARM_SPEED_MULT = 2.0
SWARM_GROUP_SIZE = 5  # enemies per swarm spawn

# ── Stealth ─────────────────────────────────────────────────────────────────────
STEALTH_W, STEALTH_H = 30, 36  # same as standard enemy
STEALTH_CYCLE_FRAMES = 60  # 1 second visible + 1 second invisible

# ── ShieldBearer ────────────────────────────────────────────────────────────────
SHIELD_W, SHIELD_H = 36, 36
SHIELD_HP_BASE = 4
SHIELD_ARC_DEG = 120  # front shield arc in degrees

# ── Audio ──────────────────────────────────────────────────────────────────────
SAMPLE_RATE = 44100

# ── HUD ────────────────────────────────────────────────────────────────────────
HUD_BAR_W = 210
HUD_BAR_H = 16
HUD_BAR_X = 18
HUD_BAR_Y = 18

# ── Power-ups ───────────────────────────────────────────────────────────────────
POWERUP_DROP_CHANCE = 0.15  # 15% chance on enemy kill
POWERUP_HEALTH_RESTORE = 25
POWERUP_SPEED_MULT = 1.5
POWERUP_SPREAD_ANGLE = 15  # degrees for spread shot

# ── Boss ───────────────────────────────────────────────────────────────────────
BOSS_W, BOSS_H = 80, 90
BOSS_HP_BASE = 200
BOSS_TARGET_Y = 100

# ── Entity boundary margin ─────────────────────────────────────────────────────
ENTITY_BOUNDARY_MARGIN = 20  # off-screen margin for alive checks

# ── Gameplay timing ─────────────────────────────────────────────────────────────
TRANSITION_SPEED = 15  # alpha change per frame for transitions
TUTORIAL_DURATION = 300  # frames (5 seconds at 60 FPS)
COMBO_TIMEOUT = 90  # frames (1.5 seconds at 60 FPS)

# ── Physics ─────────────────────────────────────────────────────────────────────
PARTICLE_GRAVITY = 0.09
PARTICLE_FRICTION = 0.97

# ── Boss HP bar ─────────────────────────────────────────────────────────────────
BOSS_BAR_W = 400
BOSS_BAR_H = 12
BOSS_BAR_Y = 60

# ── UI timing constants ─────────────────────────────────────────────────────────
BLINK_INTERVAL = 30  # frames for blinking text
PULSE_SPEED = 0.04  # speed of pulsing animations
COLOR_CYCLE_SPEED = 0.04  # speed of color cycling

# ── Volume control ───────────────────────────────────────────────────────────────
VOLUME_STEP = 0.1  # volume increment/decrement step
DEFAULT_VOLUME = 0.8  # default volume level

# ── Difficulty selection ─────────────────────────────────────────────────────────
DEFAULT_DIFFICULTY_INDEX = 1  # NORMAL difficulty

# ── Audio layer wave thresholds ───────────────────────────────────────────────────
DRUMS_WAVE_THRESHOLD = 3
ARP_WAVE_THRESHOLD = 6
BOSS_WAVE_INTERVAL = 5

# ── Debug constants ──────────────────────────────────────────────────────────────
FPS_HISTORY_SIZE = 60
FPS_GOOD_THRESHOLD = 55
FPS_WARNING_THRESHOLD = 30

# ── Toast notification timing ────────────────────────────────────────────────────
TOAST_DURATION = 360  # frames (6 seconds at 60 FPS)
TOAST_NEW_GAME_CLEAR = True  # clear toasts on new game

# ── LOD (Level of Detail) performance thresholds ─────────────────────────────────
LOD_FPS_HIGH = 55       # Above this: full quality
LOD_FPS_MEDIUM = 40     # Above this: reduced particles, no trails
LOD_FPS_LOW = 25        # Above this: minimal particles, simplified effects
LOD_PARTICLE_SCALE_HIGH = 1.0    # Full particle count
LOD_PARTICLE_SCALE_MEDIUM = 0.6  # 60% particle count
LOD_PARTICLE_SCALE_LOW = 0.3     # 30% particle count
LOD_MAX_PARTICLES_LOW = 150      # Hard cap when in LOW LOD
LOD_UPDATE_INTERVAL = 30         # Frames between LOD re-evaluation
