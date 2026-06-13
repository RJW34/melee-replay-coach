"""Data models for multi-game session pattern tracking.

This module defines the core data structures for:
- Player profiles and identity
- Session and game tracking
- Situational context for pattern detection
- Habit patterns and exploitability
- Mental state inference
- Adaptation tracking
- Skill tier benchmarks
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from mra.parsing.types import Character, Stage


# =============================================================================
# Enums for categorization
# =============================================================================


class PercentState(Enum):
    """Relative percent comparison to opponent."""
    BEHIND = "behind"           # 20%+ more damage than opponent
    EVEN = "even"               # Within 20% of opponent
    AHEAD = "ahead"             # 20%+ less damage than opponent


class GamePhase(Enum):
    """Phase of the game based on time/stocks."""
    EARLY = "early"             # First 30 seconds or 4v4 stocks
    MID = "mid"                 # Middle of game
    LATE = "late"               # Last stock situations or low time


class StageRegion(Enum):
    """Horizontal stage position."""
    LEFT_LEDGE = "left_ledge"
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    RIGHT_LEDGE = "right_ledge"


class Platform(Enum):
    """Vertical platform position."""
    GROUND = "ground"
    SIDE_PLAT = "side_platform"
    TOP_PLAT = "top_platform"
    OFFSTAGE = "offstage"


class Distance(Enum):
    """Distance to opponent."""
    CLOSE = "close"             # Within grab range (~10 units)
    MID = "mid"                 # Dash dance / poke range (10-40 units)
    FAR = "far"                 # Full stage apart (40+ units)


class AdvantageState(Enum):
    """Current advantage state."""
    NEUTRAL = "neutral"
    ADVANTAGE = "advantage"         # Comboing, edgeguarding, etc.
    DISADVANTAGE = "disadvantage"   # Being comboed, offstage, etc.


class PressureContext(Enum):
    """What just happened before this decision."""
    NONE = "none"
    AFTER_SHIELD_PRESSURE = "after_shield_pressure"
    AFTER_HITSTUN = "after_hitstun"
    AFTER_KNOCKDOWN = "after_knockdown"
    AFTER_LEDGE = "after_ledge"
    AFTER_WHIFF = "after_whiff"
    AFTER_LOST_STOCK = "after_lost_stock"
    AFTER_TOOK_STOCK = "after_took_stock"


class ActionCategory(Enum):
    """Categorized player actions for pattern tracking."""
    # Movement
    DASH_FORWARD = "dash_forward"
    DASH_BACK = "dash_back"
    WAVEDASH_FORWARD = "wavedash_forward"
    WAVEDASH_BACK = "wavedash_back"
    JUMP = "jump"
    DOUBLE_JUMP = "double_jump"

    # Defensive
    SHIELD = "shield"
    ROLL_FORWARD = "roll_forward"
    ROLL_BACK = "roll_back"
    SPOT_DODGE = "spot_dodge"

    # Offensive
    GRAB = "grab"
    JAB = "jab"
    TILT = "tilt"
    SMASH = "smash"
    AERIAL = "aerial"
    SPECIAL = "special"

    # Situational
    TECH_IN_PLACE = "tech_in_place"
    TECH_ROLL = "tech_roll"
    MISSED_TECH = "missed_tech"
    LEDGE_GETUP = "ledge_getup"
    LEDGE_ROLL = "ledge_roll"
    LEDGE_JUMP = "ledge_jump"
    LEDGE_ATTACK = "ledge_attack"

    # Meta
    WAIT = "wait"
    OTHER = "other"


class Outcome(Enum):
    """Result of an action."""
    HIT = "hit"                 # Successfully hit opponent
    WHIFF = "whiff"             # Missed, but safe
    PUNISHED = "punished"       # Got hit for doing this
    NEUTRAL = "neutral"         # No clear result
    ESCAPED = "escaped"         # Got out of disadvantage


class Trend(Enum):
    """Direction of change over time."""
    INCREASING = "increasing"
    STABLE = "stable"
    DECREASING = "decreasing"


class Exploitability(Enum):
    """How exploitable a pattern is."""
    LOW = "low"                 # <30% frequency or rarely punished
    MEDIUM = "medium"           # 30-50% frequency, sometimes punished
    HIGH = "high"               # 50-70% frequency, often punished
    CRITICAL = "critical"       # >70% frequency, easily punished


class MentalState(Enum):
    """Inferred mental/emotional state."""
    FOCUSED = "focused"         # High diversity, good execution
    AUTOPILOT = "autopilot"     # Low diversity, repetitive patterns
    TILTED = "tilted"           # Aggressive after losses, poor decisions
    PANICKING = "panicking"     # Fast inputs, defensive spam
    DEFEATED = "defeated"       # Slow inputs, giving up


class Grade(Enum):
    """Letter grade for scoring."""
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"


class SkillTier(Enum):
    """Skill tier classification."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    COMPETITIVE = "competitive"
    HIGH_LEVEL = "high_level"
    TOP_LEVEL = "top_level"


# =============================================================================
# Core Data Models
# =============================================================================


@dataclass
class SituationalContext:
    """The context in which a decision was made - trigger for pattern detection."""

    # Game state
    stock_differential: int = 0             # -3 to +3
    percent_state: PercentState = PercentState.EVEN
    game_phase: GamePhase = GamePhase.MID

    # Positional
    stage_region: StageRegion = StageRegion.CENTER
    platform: Platform = Platform.GROUND
    opponent_distance: Distance = Distance.MID

    # Advantage
    advantage_state: AdvantageState = AdvantageState.NEUTRAL

    # What just happened
    pressure_context: PressureContext = PressureContext.NONE

    # Matchup
    opponent_character: Optional[Character] = None

    def to_key(self) -> str:
        """Generate a hashable key for this context."""
        return (
            f"{self.advantage_state.value}|"
            f"{self.pressure_context.value}|"
            f"{self.opponent_distance.value}|"
            f"{self.stage_region.value}"
        )


@dataclass
class ActionWithRate:
    """An action paired with its usage rate."""
    action: ActionCategory
    rate: float                 # 0.0 - 1.0
    success_rate: float         # 0.0 - 1.0
    sample_size: int


@dataclass
class HabitPattern:
    """A detected behavioral pattern."""
    pattern_id: str = field(default_factory=lambda: str(uuid4())[:8])

    # The pattern definition
    trigger: SituationalContext = field(default_factory=SituationalContext)
    action: ActionCategory = ActionCategory.OTHER

    # Statistics
    frequency: float = 0.0              # 0.0 - 1.0 (how often you do this)
    sample_size: int = 0                # Number of observations
    punishment_rate: float = 0.0        # How often opponent punished
    success_rate: float = 0.0           # How often it worked

    # Outcome breakdown
    outcomes: dict[Outcome, int] = field(default_factory=dict)

    # Trend over time
    trend: Trend = Trend.STABLE
    trend_confidence: float = 0.0

    # Exploitability
    exploitability: Exploitability = Exploitability.LOW
    exploitability_reason: str = ""

    # Positive context - alternatives you use
    alternatives: list[ActionWithRate] = field(default_factory=list)

    # When pattern was last observed
    last_observed: Optional[datetime] = None
    first_observed: Optional[datetime] = None

    def describe(self) -> str:
        """Human-readable description of the pattern."""
        trigger_desc = f"After {self.trigger.pressure_context.value.replace('_', ' ')}"
        if self.trigger.pressure_context == PressureContext.NONE:
            trigger_desc = f"In {self.trigger.advantage_state.value}"

        return (
            f"{trigger_desc} → {self.action.value.replace('_', ' ')} "
            f"({self.frequency:.0%} of the time, punished {self.punishment_rate:.0%})"
        )


@dataclass
class MentalStateSnapshot:
    """Mental state inference at a point in time."""
    timestamp_frame: int = 0
    game_number: int = 0

    # Indicators (0.0 - 1.0)
    input_diversity: float = 0.5        # Variety of options used
    tech_skill_level: float = 1.0       # Current vs baseline L-cancel/tech rate
    aggression_index: float = 0.5       # Approach frequency
    defensive_index: float = 0.5        # Shield/retreat frequency
    autopilot_score: float = 0.0        # Pattern repetition (higher = more autopilot)

    # Inferred state
    inferred_state: MentalState = MentalState.FOCUSED
    confidence: float = 0.0

    # Evidence for the inference
    evidence: list[str] = field(default_factory=list)


@dataclass
class AdaptationEvent:
    """Tracking when player did/didn't adapt to opponent patterns."""
    event_id: str = field(default_factory=lambda: str(uuid4())[:8])

    # The opponent's pattern that needed adapting to
    opponent_pattern: str = ""
    first_occurrence_frame: int = 0
    times_opponent_used: int = 0
    times_you_got_hit: int = 0

    # Your response
    adapted: bool = False
    frames_to_adapt: Optional[int] = None
    games_to_adapt: Optional[int] = None
    adaptation_action: Optional[str] = None

    # Scoring
    adaptation_grade: Grade = Grade.C
    explanation: str = ""


@dataclass
class GameRecord:
    """Record of a single game within a session."""
    game_id: str = field(default_factory=lambda: str(uuid4())[:8])
    replay_path: str = ""

    # Game info
    player_character: Optional[Character] = None
    opponent_character: Optional[Character] = None
    stage: Optional[Stage] = None

    # Result
    won: bool = False
    player_stocks_remaining: int = 0
    opponent_stocks_remaining: int = 0
    duration_seconds: float = 0.0

    # Key metrics from this game
    lcancel_rate: float = 0.0
    tech_rate: float = 0.0
    avg_punish_damage: float = 0.0

    # Patterns detected this game
    patterns_observed: list[str] = field(default_factory=list)  # Pattern IDs

    # Mental state summary
    mental_state_avg: MentalState = MentalState.FOCUSED

    # Reference to full analysis
    analysis_id: Optional[str] = None


@dataclass
class SessionPatterns:
    """Aggregated patterns across a session."""

    # Habit patterns with session-specific stats
    habit_frequencies: dict[str, float] = field(default_factory=dict)  # pattern_id -> frequency

    # New patterns detected this session
    new_patterns: list[str] = field(default_factory=list)

    # Patterns that got exploited
    exploited_patterns: list[str] = field(default_factory=list)

    # Positive - patterns you mixed up well
    well_mixed_situations: list[str] = field(default_factory=list)


@dataclass
class SessionSummary:
    """Summary of a single play session."""
    session_id: str = field(default_factory=lambda: str(uuid4())[:8])
    date: datetime = field(default_factory=datetime.now)

    # Games in this session
    games: list[GameRecord] = field(default_factory=list)

    # Aggregated metrics
    total_games: int = 0
    wins: int = 0
    losses: int = 0

    # Session patterns
    session_patterns: SessionPatterns = field(default_factory=SessionPatterns)

    # Mental state over session
    mental_state_timeline: list[MentalStateSnapshot] = field(default_factory=list)

    # Adaptation events
    adaptation_events: list[AdaptationEvent] = field(default_factory=list)
    adaptation_score: float = 0.0       # Overall adaptation rating

    # Context
    opponents_played: list[str] = field(default_factory=list)
    matchups_played: dict[str, int] = field(default_factory=dict)  # Character name -> count

    # Duration
    session_duration_minutes: int = 0

    @property
    def win_rate(self) -> float:
        """Calculate win rate for the session."""
        if self.total_games == 0:
            return 0.0
        return self.wins / self.total_games


@dataclass
class TierRequirements:
    """Requirements to be classified in a skill tier."""
    lcancel_rate: tuple[float, float] = (0.0, 1.0)
    tech_rate: tuple[float, float] = (0.0, 1.0)
    avg_punish_damage: tuple[float, float] = (0.0, 100.0)
    openings_per_kill: tuple[float, float] = (1.0, 10.0)
    neutral_win_rate: tuple[float, float] = (0.0, 1.0)
    adaptation_score: tuple[float, float] = (0.0, 1.0)

    # Character-specific metrics
    character_specific: dict[str, tuple[float, float]] = field(default_factory=dict)


@dataclass
class CharacterBenchmarks:
    """Character-specific skill tier benchmarks."""
    character: Character = Character.FOX

    # Tier thresholds
    beginner: TierRequirements = field(default_factory=TierRequirements)
    intermediate: TierRequirements = field(default_factory=TierRequirements)
    competitive: TierRequirements = field(default_factory=TierRequirements)
    high_level: TierRequirements = field(default_factory=TierRequirements)
    top_level: TierRequirements = field(default_factory=TierRequirements)

    def get_tier_requirements(self, tier: SkillTier) -> TierRequirements:
        """Get requirements for a specific tier."""
        tier_map = {
            SkillTier.BEGINNER: self.beginner,
            SkillTier.INTERMEDIATE: self.intermediate,
            SkillTier.COMPETITIVE: self.competitive,
            SkillTier.HIGH_LEVEL: self.high_level,
            SkillTier.TOP_LEVEL: self.top_level,
        }
        return tier_map[tier]


@dataclass
class SkillSnapshot:
    """A point-in-time skill assessment."""
    snapshot_id: str = field(default_factory=lambda: str(uuid4())[:8])
    date: datetime = field(default_factory=datetime.now)
    character: Optional[Character] = None

    # Current tier
    tier: SkillTier = SkillTier.INTERMEDIATE

    # Metrics at this snapshot
    lcancel_rate: float = 0.0
    tech_rate: float = 0.0
    avg_punish_damage: float = 0.0
    openings_per_kill: float = 0.0
    neutral_win_rate: float = 0.0
    adaptation_score: float = 0.0

    # Character-specific
    character_metrics: dict[str, float] = field(default_factory=dict)

    # What's holding you back from next tier
    tier_blockers: list[str] = field(default_factory=list)

    # Sample size
    games_analyzed: int = 0


@dataclass
class SkillProgression:
    """Track skill progression over time."""
    snapshots: list[SkillSnapshot] = field(default_factory=list)

    # Trend analysis
    overall_trend: Trend = Trend.STABLE
    improving_metrics: list[str] = field(default_factory=list)
    declining_metrics: list[str] = field(default_factory=list)

    # Milestone tracking
    tier_history: list[tuple[datetime, SkillTier]] = field(default_factory=list)

    def current_tier(self) -> Optional[SkillTier]:
        """Get most recent tier."""
        if self.snapshots:
            return self.snapshots[-1].tier
        return None


@dataclass
class CareerPatterns:
    """Long-term pattern data across all sessions."""

    # All detected patterns
    patterns: dict[str, HabitPattern] = field(default_factory=dict)  # pattern_id -> pattern

    # Patterns by category
    exploitable_patterns: list[str] = field(default_factory=list)   # Pattern IDs
    improving_patterns: list[str] = field(default_factory=list)     # Getting better
    resolved_patterns: list[str] = field(default_factory=list)      # Fixed issues

    # Matchup-specific patterns
    matchup_patterns: dict[str, list[str]] = field(default_factory=dict)  # Character -> pattern IDs

    # Last updated
    last_updated: Optional[datetime] = None


@dataclass
class PlayerProfile:
    """Persistent player identity and career tracking."""
    profile_id: str = field(default_factory=lambda: str(uuid4()))
    tag: str = ""

    # Identity
    connect_codes: list[str] = field(default_factory=list)
    main_character: Optional[Character] = None
    secondary_characters: list[Character] = field(default_factory=list)

    # Career data
    total_games_analyzed: int = 0
    sessions: list[SessionSummary] = field(default_factory=list)
    career_patterns: CareerPatterns = field(default_factory=CareerPatterns)
    skill_progression: SkillProgression = field(default_factory=SkillProgression)

    # Timestamps
    created_at: datetime = field(default_factory=datetime.now)
    last_updated: datetime = field(default_factory=datetime.now)

    def get_recent_sessions(self, count: int = 10) -> list[SessionSummary]:
        """Get most recent sessions."""
        return sorted(self.sessions, key=lambda s: s.date, reverse=True)[:count]

    def get_win_rate(self, last_n_games: Optional[int] = None) -> float:
        """Calculate overall or recent win rate."""
        all_games = []
        for session in self.sessions:
            all_games.extend(session.games)

        if last_n_games:
            all_games = sorted(all_games, key=lambda g: g.game_id, reverse=True)[:last_n_games]

        if not all_games:
            return 0.0

        wins = sum(1 for g in all_games if g.won)
        return wins / len(all_games)
