"""Type definitions for parsed replay data."""

from enum import IntEnum
from typing import Optional

from pydantic import BaseModel, Field


class Character(IntEnum):
    """Melee character IDs."""

    CAPTAIN_FALCON = 0
    DONKEY_KONG = 1
    FOX = 2
    GAME_AND_WATCH = 3
    KIRBY = 4
    BOWSER = 5
    LINK = 6
    LUIGI = 7
    MARIO = 8
    MARTH = 9
    MEWTWO = 10
    NESS = 11
    PEACH = 12
    PIKACHU = 13
    ICE_CLIMBERS = 14
    JIGGLYPUFF = 15
    SAMUS = 16
    YOSHI = 17
    ZELDA = 18
    SHEIK = 19
    FALCO = 20
    YOUNG_LINK = 21
    DR_MARIO = 22
    ROY = 23
    PICHU = 24
    GANONDORF = 25


class Stage(IntEnum):
    """Melee stage IDs (legal stages)."""

    FOUNTAIN_OF_DREAMS = 2
    POKEMON_STADIUM = 3
    YOSHIS_STORY = 8
    DREAM_LAND = 28
    BATTLEFIELD = 31
    FINAL_DESTINATION = 32


class ControllerState(BaseModel):
    """Controller input state for a single frame."""

    stick_x: float = Field(default=0.0, ge=-1.0, le=1.0, description="Main stick X axis")
    stick_y: float = Field(default=0.0, ge=-1.0, le=1.0, description="Main stick Y axis")
    cstick_x: float = Field(default=0.0, ge=-1.0, le=1.0, description="C-stick X axis")
    cstick_y: float = Field(default=0.0, ge=-1.0, le=1.0, description="C-stick Y axis")
    trigger_l: float = Field(default=0.0, ge=0.0, le=1.0, description="L trigger analog value")
    trigger_r: float = Field(default=0.0, ge=0.0, le=1.0, description="R trigger analog value")
    button_a: bool = False
    button_b: bool = False
    button_x: bool = False
    button_y: bool = False
    button_z: bool = False
    button_l: bool = False
    button_r: bool = False
    button_start: bool = False
    button_d_up: bool = False
    button_d_down: bool = False
    button_d_left: bool = False
    button_d_right: bool = False


class PlayerState(BaseModel):
    """Player state for a single frame."""

    position_x: float = Field(description="X position in stage coordinates")
    position_y: float = Field(description="Y position in stage coordinates")
    percent: float = Field(ge=0.0, description="Damage percentage")
    stock_count: int = Field(ge=0, le=4, description="Remaining stocks")
    action_state: int = Field(description="Current action state ID")
    action_frame: float = Field(description="Frame within current action")
    facing_direction: int = Field(description="1 = right, -1 = left")
    is_invulnerable: bool = False
    hitlag_remaining: float = 0.0
    hitstun_remaining: float = 0.0
    shield_health: float = Field(default=60.0, ge=0.0, le=60.0)
    is_grounded: bool = True
    jumps_remaining: int = Field(default=2, ge=0)
    is_shielding: bool = False
    is_in_hitlag: bool = False
    is_in_hitstun: bool = False
    controller: ControllerState = Field(default_factory=ControllerState)

    @property
    def is_offstage(self) -> bool:
        """Check if player is offstage (rough approximation)."""
        return abs(self.position_x) > 80 or self.position_y < -20

    @property
    def is_actionable(self) -> bool:
        """Check if player can act (rough approximation)."""
        return not self.is_in_hitstun and not self.is_in_hitlag


class FrameData(BaseModel):
    """Complete frame data for analysis."""

    frame: int = Field(description="Frame number (negative during countdown)")
    player: PlayerState
    opponent: PlayerState
    stage: Stage


class GameMetadata(BaseModel):
    """Metadata about the parsed game."""

    replay_path: str
    player_character: Character
    opponent_character: Character
    stage: Stage
    player_port: int = Field(ge=1, le=4)
    opponent_port: int = Field(ge=1, le=4)
    duration_frames: int
    winner_port: Optional[int] = None
    game_start_timestamp: Optional[str] = None
    slippi_version: Optional[str] = None


class ParsedGame(BaseModel):
    """Complete parsed game data."""

    metadata: GameMetadata
    frames: list[FrameData]

    # Private cache for O(1) frame lookup (built on first access)
    _frame_index: Optional[dict[int, FrameData]] = None

    model_config = {"arbitrary_types_allowed": True}

    def _build_frame_index(self) -> dict[int, FrameData]:
        """Build frame index for O(1) lookup."""
        return {frame.frame: frame for frame in self.frames}

    def get_frame(self, frame_number: int) -> Optional[FrameData]:
        """Get frame data by frame number (O(1) lookup)."""
        if self._frame_index is None:
            self._frame_index = self._build_frame_index()
        return self._frame_index.get(frame_number)

    def frame_range(self, start: int, end: int) -> list[FrameData]:
        """Get frames within a range."""
        return [f for f in self.frames if start <= f.frame <= end]

    @property
    def duration_seconds(self) -> float:
        """Game duration in seconds (60 fps)."""
        return self.metadata.duration_frames / 60.0

    def to_timestamp(self, frame: int) -> str:
        """Convert frame number to MM:SS.ff timestamp."""
        if frame < 0:
            return "countdown"
        total_seconds = frame / 60.0
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:05.2f}"
