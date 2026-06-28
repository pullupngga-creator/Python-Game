"""Game state machine enum."""

from enum import Enum, auto


class GameState(Enum):
    TITLE = auto()
    PLAYING = auto()
    PAUSED = auto()
    GAME_OVER = auto()
    REPLAY = auto()       # watching a recorded replay
    RECORDING = auto()    # playing while recording input
    UPGRADE_SHOP = auto() # upgrade shop screen
