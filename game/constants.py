"""All constants, palette, and named magic numbers for PYKILLER."""

# ── Window ─────────────────────────────────────────────────────────────────────
W, H = 900, 700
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
