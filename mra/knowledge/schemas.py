"""Pydantic schemas for knowledge base validation."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class DetectionType(str, Enum):
    """Types of mistake detection methods."""

    FRAME_COMPARISON = "frame_comparison"
    STATE_TRANSITION = "state_transition"
    STATE_SEQUENCE = "state_sequence"
    TRAJECTORY_ANALYSIS = "trajectory_analysis"
    SITUATION_OUTCOME = "situation_outcome"
    PATTERN_ANALYSIS = "pattern_analysis"


class SituationDetectionRule(BaseModel):
    """A single rule for detecting a game situation."""

    # Condition flags - at least one should be set
    both_actionable: Optional[bool] = None
    opponent_in_hitstun: Optional[bool] = None
    player_in_hitstun: Optional[bool] = None
    opponent_offstage: Optional[bool] = None
    player_offstage: Optional[bool] = None
    opponent_onstage: Optional[bool] = None
    player_onstage: Optional[bool] = None
    player_on_ledge: Optional[bool] = None
    opponent_on_ledge: Optional[bool] = None
    neither_in_hitstun: Optional[bool] = None
    distance_threshold: Optional[str] = None  # e.g., "> 20 units"
    opponent_percent_range: Optional[tuple[int, int]] = None
    player_percent_range: Optional[tuple[int, int]] = None


class SituationConfig(BaseModel):
    """Configuration for a game situation type."""

    description: str
    detection: list[SituationDetectionRule] = Field(default_factory=list)
    priority: int = 0


class SituationTaxonomy(BaseModel):
    """Complete taxonomy of game situations."""

    situations: dict[str, SituationConfig]


class MoveFrameData(BaseModel):
    """Frame data for a single move."""

    action_states: list[str] = Field(description="Action state names for this move")
    total_frames: int
    hitbox_start: int
    hitbox_end: int
    autocancels: list[int] = Field(default_factory=list, description="Frame ranges for autocancel")
    landing_lag: Optional[int] = None
    lcanceled_lag: Optional[int] = None
    iasa: Optional[int] = None  # Interruptible As Soon As
    invuln_frames: Optional[list[int]] = None
    jump_cancelable: Optional[int] = None


class OOSOption(BaseModel):
    """Out of shield option data."""

    frames: int = Field(description="Frames until hitbox active")
    input: str = Field(description="Input description")


class OnShieldData(BaseModel):
    """Data for move on shield."""

    shield_stun: int
    advantage: int = Field(description="Frame advantage (negative = unsafe)")


class CharacterConfig(BaseModel):
    """Complete character configuration."""

    character: str
    weight: int
    fall_speed: float
    fast_fall_speed: float
    moves: dict[str, MoveFrameData] = Field(default_factory=dict)
    shield_oos_options: dict[str, OOSOption] = Field(default_factory=dict)
    on_shield: dict[str, OnShieldData] = Field(default_factory=dict)


class MistakeDetectionConfig(BaseModel):
    """Configuration for how to detect a mistake."""

    type: DetectionType
    condition: Optional[str] = None
    from_states: Optional[list[str]] = None
    to_states: Optional[list[str]] = None
    pattern: Optional[list[dict[str, Any]]] = None
    initial_situation: Optional[str] = None
    outcome: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class MistakeConfig(BaseModel):
    """Configuration for a detectable mistake."""

    description: str
    severity: float = Field(ge=0.0, le=1.0)
    detection: MistakeDetectionConfig
    context_needed: list[str] = Field(default_factory=list)
    feedback_template: str
    context: Optional[dict[str, Any]] = None


class MistakeDefinitions(BaseModel):
    """Collection of mistake definitions."""

    mistakes: dict[str, MistakeConfig]


class PunishOption(BaseModel):
    """A punish option at a percent range."""

    percent_range: tuple[int, int]
    optimal: str
    expected_damage: int
    alternatives: list[str] = Field(default_factory=list)
    notes: Optional[str] = None


class PunishTree(BaseModel):
    """Punish tree for a starter by opponent type."""

    vs_fastfaller: list[PunishOption] = Field(default_factory=list)
    vs_floaty: list[PunishOption] = Field(default_factory=list)
    vs_mid_weight: list[PunishOption] = Field(default_factory=list)


class PunishTrees(BaseModel):
    """Collection of punish trees for a character."""

    grab_followups: Optional[PunishTree] = None
    shine_followups: Optional[dict[str, list[PunishOption]]] = None
    uptilt_followups: Optional[PunishTree] = None


class FeedbackTemplate(BaseModel):
    """Template for feedback output."""

    template: str


class FeedbackTemplates(BaseModel):
    """Collection of feedback templates."""

    templates: dict[str, str]


# Matchup configuration schemas

class MatchupModifier(BaseModel):
    """Modifier to apply in a specific matchup."""

    description: str
    severity_multiplier: float = Field(default=1.0, ge=0.0, le=2.0)
    detection_threshold: Optional[float] = None
    notes: Optional[str] = None


class EdgeguardConfig(BaseModel):
    """Edgeguard configuration for a matchup."""

    recovery_type: str  # "linear", "mixup_heavy", "invincible"
    edgeguard_difficulty: float = Field(ge=0.0, le=1.0)
    recommended_options: list[str] = Field(default_factory=list)
    avoid_options: list[str] = Field(default_factory=list)
    stage_specific: dict[str, str] = Field(default_factory=dict)


class NeutralConfig(BaseModel):
    """Neutral game configuration for a matchup."""

    approach_options: list[str] = Field(default_factory=list)
    anti_approach_options: list[str] = Field(default_factory=list)
    stage_control_priority: float = Field(default=0.5, ge=0.0, le=1.0)
    platform_importance: float = Field(default=0.5, ge=0.0, le=1.0)
    spacing_notes: Optional[str] = None


class ComboConfig(BaseModel):
    """Combo game configuration for a matchup."""

    weight_class: str  # "fastfaller", "floaty", "mid"
    fall_speed: str  # "fast", "medium", "slow"
    combo_percent_range: tuple[int, int] = (0, 80)
    kill_percent_range: tuple[int, int] = (80, 150)
    di_mixup_importance: float = Field(default=0.5, ge=0.0, le=1.0)
    tech_chase_difficulty: float = Field(default=0.5, ge=0.0, le=1.0)


class MatchupConfig(BaseModel):
    """Complete matchup configuration."""

    player_character: str
    opponent_character: str
    overall_difficulty: float = Field(ge=0.0, le=1.0)
    stage_preferences: list[str] = Field(default_factory=list)
    stage_bans: list[str] = Field(default_factory=list)

    # Matchup-specific adjustments
    mistake_modifiers: dict[str, MatchupModifier] = Field(default_factory=dict)

    # Detailed configurations
    edgeguard: Optional[EdgeguardConfig] = None
    neutral: Optional[NeutralConfig] = None
    combo: Optional[ComboConfig] = None

    # General notes
    key_interactions: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    notes: Optional[str] = None


class MatchupDatabase(BaseModel):
    """Collection of matchup configurations."""

    matchups: dict[str, MatchupConfig]  # keyed by "char1_vs_char2"


# Recovery analysis schemas

class RecoveryOption(BaseModel):
    """A recovery option and its properties."""

    name: str
    input: str
    distance: float  # Recovery distance
    frames: int  # Total frames
    invuln_frames: Optional[list[int]] = None
    hitbox_frames: Optional[list[int]] = None
    mixup_potential: float = Field(default=0.5, ge=0.0, le=1.0)
    punishability: float = Field(default=0.5, ge=0.0, le=1.0)


class RecoveryProfile(BaseModel):
    """Complete recovery profile for a character."""

    character: str
    overall_recovery_quality: float = Field(ge=0.0, le=1.0)
    horizontal_recovery: float  # Max horizontal distance
    vertical_recovery: float  # Max vertical distance
    options: list[RecoveryOption] = Field(default_factory=list)
    common_patterns: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
