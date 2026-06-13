"""Data models for calculator queries and results."""
from pydantic import BaseModel, Field
from typing import Optional, List, Tuple
from enum import Enum


class Character(str, Enum):
    """Melee character identifiers."""
    FOX = "fox"
    FALCO = "falco"
    MARTH = "marth"
    SHEIK = "sheik"
    JIGGLYPUFF = "puff"
    PEACH = "peach"
    ICE_CLIMBERS = "ics"
    CAPTAIN_FALCON = "falcon"
    PIKACHU = "pika"
    SAMUS = "samus"
    DR_MARIO = "doc"
    YOSHI = "yoshi"
    LUIGI = "luigi"
    GANONDORF = "ganon"
    MARIO = "mario"
    YOUNG_LINK = "ylink"
    DONKEY_KONG = "dk"
    LINK = "link"
    MR_GAME_AND_WATCH = "gnw"
    ROY = "roy"
    MEWTWO = "mewtwo"
    ZELDA = "zelda"
    NESS = "ness"
    PICHU = "pichu"
    BOWSER = "bowser"
    KIRBY = "kirby"
    # ICs partner
    NANA = "nana"
    POPO = "popo"


class Stage(str, Enum):
    """Tournament-legal stages."""
    BATTLEFIELD = "bf"
    FINAL_DESTINATION = "fd"
    YOSHIS_STORY = "ys"
    FOUNTAIN_OF_DREAMS = "fod"
    DREAMLAND = "dl"
    POKEMON_STADIUM = "ps"


class CalculatorQuery(BaseModel):
    """Input parameters for a knockback calculation."""
    attacker: Character
    victim: Character
    move: str
    percent: int = Field(ge=0, le=999)
    stage: Stage = Stage.BATTLEFIELD
    di_angle: Optional[float] = Field(default=None, ge=0, le=360)
    di_strength: float = Field(default=1.0, ge=0, le=1.0)
    crouch_cancel: bool = False
    v_cancel: bool = False
    smash_charge_frames: int = Field(default=0, ge=0)


class KnockbackResult(BaseModel):
    """Result of a knockback calculation."""
    query: CalculatorQuery
    knockback_units: float
    launch_angle: float  # degrees
    hitstun_frames: int
    kills: bool
    kill_direction: Optional[str] = None  # "top", "left", "right", "bottom"
    trajectory: Optional[List[Tuple[float, float]]] = None  # [(x, y), ...]


class KillPercentResult(BaseModel):
    """Result of a kill percent search."""
    attacker: Character
    victim: Character
    move: str
    stage: Stage
    kill_percent_no_di: int
    kill_percent_optimal_di: int
    optimal_di_angle: float


class DIComparisonResult(BaseModel):
    """Comparison between actual and optimal DI."""
    actual_di_angle: float
    optimal_di_angle: float
    actual_kills: bool
    optimal_would_kill: bool
    survival_percent_diff: int  # Positive = optimal DI survives longer
    di_grade: str  # "A", "B", "C", "D", "F"
    grade_explanation: str


def grade_di(actual_angle: float, optimal_angle: float, survival_diff: int) -> Tuple[str, str]:
    """Calculate DI grade based on angle difference and survival impact.

    Returns (grade, explanation) tuple.
    """
    # Normalize angle difference to 0-180 range
    angle_diff = abs(actual_angle - optimal_angle)
    if angle_diff > 180:
        angle_diff = 360 - angle_diff

    if angle_diff <= 15 and survival_diff <= 5:
        return "A", "Excellent DI - near optimal angle"
    elif angle_diff <= 30 and survival_diff <= 10:
        return "B", "Good DI - close to optimal"
    elif angle_diff <= 60 and survival_diff <= 20:
        return "C", "Acceptable DI - room for improvement"
    elif angle_diff <= 90 or survival_diff <= 30:
        return "D", "Poor DI - significantly suboptimal"
    else:
        return "F", "Bad DI - opposite or no DI input"
