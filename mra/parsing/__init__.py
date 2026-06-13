"""Parsing layer for .slp replay files."""

from mra.parsing.types import (
    Character,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage,
)
from mra.parsing.slippi import parse_replay
from mra.parsing.action_states import (
    ActionState,
    ACTIONABLE_STATES,
    AERIAL_ATTACK_STATES,
    DAMAGE_STATES,
    HITSTUN_STATES,
    LANDING_LAG_STATES,
    LEDGE_STATES,
    is_actionable,
    is_attacking,
    is_in_hitstun,
    is_on_ledge,
    is_shielding,
    get_aerial_name,
)
from mra.parsing.stages import (
    StageGeometry,
    STAGE_GEOMETRY,
    get_stage_geometry,
)

__all__ = [
    # Types
    "Character",
    "ControllerState",
    "FrameData",
    "GameMetadata",
    "ParsedGame",
    "PlayerState",
    "Stage",
    # Parsing
    "parse_replay",
    # Action States
    "ActionState",
    "ACTIONABLE_STATES",
    "AERIAL_ATTACK_STATES",
    "DAMAGE_STATES",
    "HITSTUN_STATES",
    "LANDING_LAG_STATES",
    "LEDGE_STATES",
    "is_actionable",
    "is_attacking",
    "is_in_hitstun",
    "is_on_ledge",
    "is_shielding",
    "get_aerial_name",
    # Stages
    "StageGeometry",
    "STAGE_GEOMETRY",
    "get_stage_geometry",
]
