# PyKiller Full Enhancement

## Task 1: Gameplay - Power-up system

Add `game/powerups.py` with a `PowerUp` class and enum-based types.

**Types**: `SPREAD_SHOT`, `SHIELD`, `HEALTH`, `SPEED_BOOST`

- Power-ups drop from killed enemies (~15% chance)
- Each power-up is a small rotating shape that drifts downward
- `SPREAD_SHOT`: Triple bullet spread for 8 seconds (replace single bullet with 3-bullet fan)
- `SHIELD`: Absorbs 1 hit, shown as a glowing circle around player
- `HEALTH`: Restores 25 HP
- `SPEED_BOOST`: 1.5x speed for 6 seconds
- Add a `collect` sound effect in `audio.py` (rising pitch sweep)
- Player class gains `active_powerups: dict[PowerUpType, int]` tracking remaining frames
- Drawing: rotating geometric shapes with distinct colors per type

**Files touched**: new `game/powerups.py`, modify `game/entities.py` (Player shooting logic), `game/core.py` (spawn/collect logic), `game/constants.py` (new constants), `game/audio.py` (collect sound), `game/rendering.py` (power-up drawing)

## Task 2: Gameplay - Enemy archetypes

Refactor the single `Enemy` class into a base + 3 subclasses in `game/entities.py`:

| Type | Appearance | Behavior | HP | Speed |
|------|-----------|----------|----|----|
| **Scout** | Small diamond, green | Fast, fragile, zigzag movement, no shooting | 1 | 2.5x base |
| **Standard** | Current polygon (unchanged) | Gentle homing, occasional shots | 1-3 (scales) | 1x base |
| **Bomber** | Wide hexagon, purple | Slow, fires 3-bullet spread patterns every 2s | 3-5 | 0.6x base |
| **Sniper** | Thin triangle, red/orange | Stays near top, fires aimed shots at player position | 2 | 0.3x base, stops at y=150 |

- `SpawnCtrl` selects type based on difficulty: Scouts early, Bombers from wave 3, Snipers from wave 5
- Each type has distinct draw function in `rendering.py`

## Task 3: Gameplay - Combo scoring system

Add combo tracking to `game/core.py`:

- `combo_count: int` -- kills within 1.5 seconds of each other
- `combo_timer: int` -- frames remaining before combo resets (90 frames = 1.5s)
- Multiplier: `min(combo_count, 8)` (caps at 8x)
- Score formula: `ENEMY_KILL_SCORE_BASE * (wave + 1) * combo_multiplier`
- HUD display: show combo multiplier (e.g., "x3") with scaling text effect when active
- Combo display fades/shrinks when timer is decaying
- Add combo-increment sound (rising pitch per kill) in `audio.py`

## Task 4: Gameplay - Wave system with boss fights

Replace continuous difficulty scaling with discrete waves in `game/waves.py`:

- Each wave defines: enemy count, enemy types/weights, spawn interval
- Between waves: 3-second "WAVE X" banner, all enemies must be cleared first
- Difficulty still increases per wave but in discrete steps
- Spawn is batch-based: wave starts, enemies spawn over its duration, next wave after all cleared

**Boss fights** every 5 waves (wave 5, 10, 15):
- `Boss` class in `game/entities.py`: large ship (80x90), multi-phase HP bar (200/400/600 scaling)
- Boss movement patterns: horizontal sweeps with pauses
- Boss attack phases: aimed shots, bullet spread, ram dives
- Dedicated boss HP bar drawn at top of screen
- Boss explosion: massive particle burst + screen shake + special death sound
- "BOSS INCOMING" warning banner before boss wave

## Task 5: Visual - Parallax and nebula background

Enhance `Star` in `game/entities.py`:

- 3 distinct star layers already exist (speed-based). Enhance with explicit layer system:
  - Layer 1 (far): tiny, slow, dim (already exists)
  - Layer 2 (mid): medium, moderate speed
  - Layer 3 (near): large, fast, bright
- Add `Nebula` class: large semi-transparent colored circles (radius 40-100) that slowly drift, 3-5 on screen
- Nebulae use additive blending or alpha with colors from a purple/blue/pink palette
- Draw nebulae between star layers 1 and 2 for depth

## Task 6: Visual - Engine trails, bullet trails, shockwaves, screen flash

**Engine trails** (in `game/entities.py` Player):
- Store last 6 positions of player
- Draw fading circles at each past position (size decreasing)
- Only when player is moving

**Bullet trails** (in `Bullet` class):
- Store last 4 positions
- Draw fading line segments connecting them

**Shockwave rings** (new in `game/entities.py`):
- `Shockwave` class: expanding circle outline that fades over ~15 frames
- Triggered on enemy death (before particles)
- Color matches enemy color

**Screen flash** (in `game/core.py`):
- `flash_alpha: int` variable, starts at 180 on boss death/game-over
- Draw white overlay that fades over 8 frames
- Triggered on boss kills and game-over

## Task 7: Audio - Longer procedural BGM with dynamic layers

Replace the 2-second drone in `game/audio.py`:

**Base BGM** (12 seconds, looped):
- 4-bar chord progression: Am - F - C - G (using sine+square harmonics)
- Arpeggiated bass line following root notes
- Soft pad layer with detuned oscillators for warmth

**Dynamic layers** (separate Sound objects, played/stopped based on difficulty):
- Layer 1 (always): Base pad + bass
- Layer 2 (wave 3+): Add rhythmic pulse/kick pattern
- Layer 3 (wave 6+): Add high arpeggio pattern
- Layer 4 (boss): Replace with tense boss theme (minor key, faster tempo)

Store layers in sounds dict as `"bgm_base"`, `"bgm_drums"`, `"bgm_arp"`, `"bgm_boss"`.
Manage in `core.py` -- check difficulty each frame, start/stop layers as thresholds are crossed.

## Task 8: Audio - Sound pooling and volume controls

**Sound pooling** in `game/audio.py`:
- `SoundPool` class wrapping `pygame.mixer.Sound` with max concurrent plays
- Each sound gets a pool size: shoot=4, eshoot=3, explode=3, others=1
- Track active channels, only play if under limit

**Volume controls**:
- Add `master_volume: float` (0.0-1.0) in constants, default 0.7
- `+`/`-` keys adjust volume in 0.1 steps
- `M` key mutes/unmutes
- Show brief volume indicator on screen when changed (fades after 2s)
- All sound playback respects master volume via `Sound.set_volume()`
- Display volume in pause screen

## Task 9: Performance - Spatial grid collision detection

Add `game/spatial.py`:

- `SpatialGrid` class with configurable cell size (default 50x50)
- Methods: `clear()`, `insert(entity, rect)`, `query(rect) -> list[entity]`
- Divides the 900x700 screen into 18x14 cells
- Replace O(n^2) collision loops in `core.py`:
  - Insert all enemies and enemy bullets into grid each frame
  - For each player bullet, query grid for nearby enemies only
  - For player rect, query grid for nearby enemy bullets/ships only
- Expected reduction from checking all pairs to checking only same/adjacent cells

## Task 10: Performance - Object pooling for bullets and particles

Add pooling to `game/entities.py`:

- `BulletPool` class: pre-allocates 200 Bullet objects with `active` flag
  - `acquire(x, y, dy, color) -> Bullet` -- activates and configures a pooled bullet
  - `release(bullet)` -- deactivates
  - Falls back to creating new if pool exhausted
- `ParticlePool` class: pre-allocates 400 Particle objects
  - Same acquire/release pattern
  - `explode()` helper uses pool instead of creating new objects
- Player/Enemy classes use pool references instead of `list.append(Bullet(...))`
- Avoids GC pressure from constant create/destroy cycles

## Task 11: UX - Post-game statistics

Track statistics during gameplay in a `GameStats` dataclass (in `game/core.py` or new `game/stats.py`):

- `enemies_destroyed: int`
- `bullets_fired: int`
- `bullets_hit: int` (for accuracy calc)
- `time_survived: float` (seconds)
- `max_combo: int`
- `waves_cleared: int`
- `bosses_defeated: int`
- `powerups_collected: int`

Display on game-over screen below score:
- Show accuracy as percentage
- Time survived formatted as M:SS
- Best combo achieved
- Enemies destroyed count

## Task 12: UX - Tutorial hints and smooth transitions

**Tutorial hints** (first-time play detection via high score file):
- If no high score file exists, show contextual hints during first 30 seconds:
  - Frame 0-180: "Use WASD or Arrow keys to move" (top center, fading)
  - Frame 180-360: "Press SPACE to shoot" (appears when first enemy spawns)
  - Frame 360+: "Dodge red bullets!" (appears after first enemy shoots)
- Each hint shows once per session, uses alpha fade in/out
- Store `tutorial_shown: bool` in high score JSON to disable after first play

**Smooth transitions**:
- `Transition` class in `game/ui.py`: handles fade-in/fade-out between states
- Title -> Playing: 20-frame fade to black then fade in
- Playing -> Game Over: 10-frame flash white then fade overlay in
- Game Over -> Title (restart): 15-frame fade out then fade in
- Implementation: draw a black (or white) surface with decreasing alpha over N frames
- State transitions delayed until fade completes

## Execution Order (dependency-based)

1. **Task 9 + 10** (Performance) -- foundational; other features build on these
2. **Task 2** (Enemy archetypes) -- needed before waves/bosses
3. **Task 1** (Power-ups) -- independent of enemies
4. **Task 3** (Combo scoring) -- depends on kill events existing
5. **Task 4** (Wave system + bosses) -- depends on enemy archetypes
6. **Task 5 + 6** (Visual enhancements) -- independent of gameplay
7. **Task 7 + 8** (Audio) -- independent of gameplay
8. **Task 11** (Post-game stats) -- needs game loop finalized
9. **Task 12** (Tutorial + transitions) -- final polish layer
