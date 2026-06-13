"""Mistake detection system.

This module provides:
- Base classes for mistake detectors
- Concrete detector implementations for:
  - Missed L-cancels
  - Missed techs
  - No DI / bad DI
  - Panic options
  - Dropped punishes (with optional calculator enhancement)
- A registry for managing detectors
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.analysis.frame_utils import (
    ComboSequence,
    FrameAnalyzer,
    FrameContext,
)
from mra.analysis.situations import Situation, SituationFrame
from mra.parsing.action_states import (
    ACTIONABLE_STATES,
    HITSTUN_STATES,
    LEDGE_STATES,
    ROLL_STATES,
    SPOTDODGE_STATES,
    ActionState,
    is_in_hitstun,
)
from mra.parsing.types import ParsedGame, PlayerState


def get_situation_at_frame(
    situations: list[SituationFrame] | None,
    frame: int,
) -> Situation | None:
    """Get the situation at a specific frame.

    Args:
        situations: List of situation frames (may be None)
        frame: Frame number to look up

    Returns:
        The situation at that frame, or None if not found
    """
    if not situations:
        return None
    for sf in situations:
        if sf.frame == frame:
            return sf.situation
    return None


class MistakeSeverity(float, Enum):
    """Severity levels for mistakes."""

    MINOR = 0.2  # Small optimization miss
    MODERATE = 0.4  # Noticeable error
    SIGNIFICANT = 0.6  # Clear mistake with consequences
    MAJOR = 0.8  # Big mistake, likely lost position/stock
    CRITICAL = 1.0  # Game-losing error


class MistakeType(str, Enum):
    """Types of detectable mistakes."""

    MISSED_LCANCEL = "missed_lcancel"
    MISSED_TECH = "missed_tech"
    NO_DI = "no_di"
    BAD_DI = "bad_di"
    PANIC_OPTION = "panic_option"
    DROPPED_PUNISH = "dropped_punish"
    DROPPED_EDGEGUARD = "dropped_edgeguard"
    DROPPED_COMBO = "dropped_combo"
    PREDICTABLE_RECOVERY = "predictable_recovery"
    UNSAFE_OPTION = "unsafe_option"
    MISSED_EDGEGUARD_OPPORTUNITY = "missed_edgeguard_opportunity"
    POOR_SPACING = "poor_spacing"
    WHIFFED_PUNISH = "whiffed_punish"
    MISSED_KILL_CONFIRM = "missed_kill_confirm"
    SURVIVABLE_DEATH = "survivable_death"


@dataclass
class LCancelContext:
    """Context for L-cancel mistakes."""
    aerial_name: str
    expected_lag: int  # L-canceled landing lag
    actual_lag: int  # What they got
    extra_lag: int  # Frames wasted
    was_autocancel_possible: bool = False
    trigger_timing: int | None = None  # Frames before landing L was pressed


@dataclass
class TechContext:
    """Context for tech mistakes."""
    tech_situation: str  # "grounded", "platform", "wall"
    was_meteor: bool = False
    followup_damage: float = 0.0
    knockdown_frames: int = 0
    opponent_punish: str | None = None


@dataclass
class DIContext:
    """Context for DI mistakes."""
    stick_x: float
    stick_y: float
    stick_magnitude: float
    recommended_direction: str  # "up-and-away", "down-and-in", etc.
    knockback_angle: float  # Angle of the hit
    kill_percent: float | None = None  # Would have killed at this %
    di_effectiveness: float = 0.0  # 0-1 how effective the DI was


@dataclass
class PunishContext:
    """Context for punish-related mistakes."""
    damage_dealt: float
    optimal_damage: float
    efficiency: float  # dealt/optimal ratio
    hit_count: int
    opening_type: str | None = None  # "grab", "stray hit", "whiff punish"
    opponent_percent_start: float = 0.0
    opponent_percent_end: float = 0.0
    was_kill_opportunity: bool = False


@dataclass
class EdgeguardContext:
    """Context for edgeguard mistakes."""
    opponent_percent: float
    recovery_type: str  # "high", "low", "side_b", "up_b"
    player_position: str  # "ledge", "stage", "offstage"
    opponent_recovered_to: str  # "ledge", "stage"
    frames_to_react: int = 0


@dataclass
class KillConfirmContext:
    """Context for missed kill confirm mistakes."""
    opponent_percent: float
    available_kill_moves: list[str]
    actual_move_used: str | None = None
    was_punish_situation: bool = False
    calculator_verified: bool = False


@dataclass
class RecoveryContext:
    """Context for recovery pattern mistakes."""
    pattern_description: str
    times_used: int
    pattern_predictability: float  # 0-1
    suggested_mixup: str


@dataclass
class MistakeEvent:
    """A detected mistake instance with rich context."""

    type: MistakeType
    frame: int
    severity: float
    description: str
    situation: Situation | None = None

    # Typed context - use the appropriate one based on mistake type
    lcancel_context: LCancelContext | None = None
    tech_context: TechContext | None = None
    di_context: DIContext | None = None
    punish_context: PunishContext | None = None
    edgeguard_context: EdgeguardContext | None = None
    recovery_context: RecoveryContext | None = None

    # Legacy support - generic details dict
    details: dict[str, Any] = field(default_factory=dict)

    # Legacy fields (kept for backwards compatibility)
    aerial_name: str | None = None
    extra_lag: int | None = None
    stick_x: float | None = None
    stick_y: float | None = None
    recommended_di: str | None = None
    damage_dealt: float | None = None
    optimal_damage: float | None = None

    # Calculator-enhanced fields
    calculator_verified: bool = False
    available_kill_moves: list[str] | None = None

    def to_timestamp(self, fps: float = 60.0) -> str:
        """Convert frame to timestamp string."""
        if self.frame < 0:
            return "countdown"
        total_seconds = self.frame / fps
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:05.2f}"

    def get_context(self) -> Any | None:
        """Get the typed context based on mistake type."""
        context_map = {
            MistakeType.MISSED_LCANCEL: self.lcancel_context,
            MistakeType.MISSED_TECH: self.tech_context,
            MistakeType.NO_DI: self.di_context,
            MistakeType.BAD_DI: self.di_context,
            MistakeType.DROPPED_PUNISH: self.punish_context,
            MistakeType.DROPPED_COMBO: self.punish_context,
            MistakeType.WHIFFED_PUNISH: self.punish_context,
            MistakeType.DROPPED_EDGEGUARD: self.edgeguard_context,
            MistakeType.MISSED_EDGEGUARD_OPPORTUNITY: self.edgeguard_context,
            MistakeType.PREDICTABLE_RECOVERY: self.recovery_context,
        }
        return context_map.get(self.type)

    @property
    def impact_description(self) -> str:
        """Get a description of the impact of this mistake."""
        if self.severity >= 0.8:
            return "Critical - likely lost stock or game"
        elif self.severity >= 0.6:
            return "Major - significant position loss"
        elif self.severity >= 0.4:
            return "Moderate - gave up advantage"
        elif self.severity >= 0.2:
            return "Minor - small optimization miss"
        return "Minimal - negligible impact"


class MistakeDetector(ABC):
    """Base class for mistake detectors."""

    name: str = "base"
    description: str = "Base detector"
    default_severity: float = 0.5

    @abstractmethod
    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect mistakes in a game.

        Args:
            game: Parsed game data
            analyzer: FrameAnalyzer with pre-computed analysis
            situations: Optional situation classifications per frame
            character_data: Optional character-specific frame data

        Returns:
            List of detected mistake events
        """
        pass


class LCancelDetector(MistakeDetector):
    """Detects missed L-cancels."""

    name = "missed_lcancel"
    description = "Detects missed L-cancels based on landing lag duration"
    default_severity = MistakeSeverity.MINOR

    # Default landing lag values if no character data provided
    DEFAULT_LAGS = {
        "nair": (15, 7),   # (normal, l-cancelled)
        "fair": (18, 9),
        "bair": (15, 7),
        "uair": (18, 9),
        "dair": (24, 12),
    }

    # Autocancel landing lag is typically 4 frames (standard landing lag)
    AUTOCANCEL_LAG_THRESHOLD = 5

    # L-cancel window is 7 frames before landing
    LCANCEL_WINDOW = 7

    # Trigger threshold (analog value) to count as pressed
    TRIGGER_THRESHOLD = 0.3

    def _is_in_autocancel_window(
        self, action_frame: int, autocancels: list[int]
    ) -> bool:
        """Check if the action frame is within an autocancel window.

        Autocancel windows are stored as pairs: [early_start, early_end, late_start, late_end]
        For example: [1, 3, 33, 45] means frames 1-3 (early) and 33-45 (late) autocancel.
        """
        if not autocancels or len(autocancels) < 2:
            return False

        # Check each pair of frames as a window
        for i in range(0, len(autocancels) - 1, 2):
            window_start = autocancels[i]
            window_end = autocancels[i + 1]
            if window_start <= action_frame <= window_end:
                return True

        return False

    def _detect_trigger_timing(
        self, game: ParsedGame, landing_frame: int
    ) -> str | None:
        """Detect when L/R trigger was pressed relative to landing.

        Returns:
            - "early" if pressed too early (> 7 frames before landing)
            - "late" if pressed after landing
            - "in_window" if pressed within window but still missed (timing issue)
            - None if no trigger press detected
        """
        # Look at frames around landing
        # Check 15 frames before to 10 frames after landing
        search_start = landing_frame - 15
        search_end = landing_frame + 10

        trigger_press_frame = None

        for frame in game.frames:
            if frame.frame < search_start:
                continue
            if frame.frame > search_end:
                break

            # Check if trigger is pressed
            ctrl = frame.player.controller
            trigger_pressed = (
                ctrl.trigger_l > self.TRIGGER_THRESHOLD or
                ctrl.trigger_r > self.TRIGGER_THRESHOLD
            )

            if trigger_pressed and trigger_press_frame is None:
                trigger_press_frame = frame.frame
                break

        if trigger_press_frame is None:
            return None

        # Calculate timing relative to landing
        frames_before_landing = landing_frame - trigger_press_frame

        if frames_before_landing > self.LCANCEL_WINDOW:
            return "early"  # Pressed too early
        elif frames_before_landing < 0:
            return "late"  # Pressed after landing
        else:
            return "in_window"  # Within window but still missed (rare)

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect missed L-cancels."""
        mistakes: list[MistakeEvent] = []

        # Get lag values from character data or defaults
        move_data = {}
        if character_data and "moves" in character_data:
            move_data = character_data["moves"]

        for aerial in analyzer.aerial_events:
            if aerial.landing_frame is None:
                continue

            # Get expected lags and autocancel windows
            aerial_name = aerial.aerial_name
            autocancels: list[int] = []
            if aerial_name in move_data:
                normal_lag = move_data[aerial_name].get("landing_lag", 15)
                lcancel_lag = move_data[aerial_name].get("lcanceled_lag", normal_lag // 2)
                autocancels = move_data[aerial_name].get("autocancels", [])
            elif aerial_name in self.DEFAULT_LAGS:
                normal_lag, lcancel_lag = self.DEFAULT_LAGS[aerial_name]
            else:
                continue

            # Check if L-cancel was missed
            # Tolerance of 1 frame for timing variance
            actual_lag = aerial.landing_lag_frames
            if actual_lag > lcancel_lag + 1:
                extra_lag = actual_lag - lcancel_lag

                # Get situation at this frame
                situation = get_situation_at_frame(situations, aerial.landing_frame)

                # Calculate action frame at landing (1-indexed)
                action_frame_at_landing = aerial.landing_frame - aerial.start_frame + 1

                # Check if autocancel was possible at this frame
                was_autocancel_possible = self._is_in_autocancel_window(
                    action_frame_at_landing, autocancels
                )

                # If landing lag was very low, it actually was an autocancel
                # (they timed the landing correctly but we're flagging it as missed L-cancel)
                was_actually_autocanceled = actual_lag <= self.AUTOCANCEL_LAG_THRESHOLD

                # Skip if they successfully autocanceled
                if was_actually_autocanceled:
                    continue

                # Detect trigger timing
                trigger_timing = self._detect_trigger_timing(game, aerial.landing_frame)

                # Create typed context
                lcancel_ctx = LCancelContext(
                    aerial_name=aerial_name,
                    expected_lag=lcancel_lag,
                    actual_lag=actual_lag,
                    extra_lag=extra_lag,
                    was_autocancel_possible=was_autocancel_possible,
                    trigger_timing=trigger_timing,
                )

                mistakes.append(MistakeEvent(
                    type=MistakeType.MISSED_LCANCEL,
                    frame=aerial.landing_frame,
                    severity=self.default_severity,
                    description=f"Missed L-cancel on {aerial_name}",
                    situation=situation,
                    lcancel_context=lcancel_ctx,
                    aerial_name=aerial_name,  # Keep legacy field for compatibility
                    extra_lag=extra_lag,  # Keep legacy field for compatibility
                    details={
                        "expected_lag": lcancel_lag,
                        "actual_lag": actual_lag,
                        "normal_lag": normal_lag,
                    },
                ))

        return mistakes


class MissedTechDetector(MistakeDetector):
    """Detects missed techs."""

    name = "missed_tech"
    description = "Detects when player fails to tech after being knocked down"
    default_severity = MistakeSeverity.MODERATE

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect missed techs."""
        mistakes: list[MistakeEvent] = []

        # Get tech events from analyzer
        for tech_event in analyzer.tech_events:
            if not tech_event.was_successful:
                # Get situation at this frame
                situation = get_situation_at_frame(situations, tech_event.frame)

                # Calculate followup damage if we have the data
                followup_damage = self._calculate_followup_damage(
                    game, tech_event.frame
                )

                # Calculate knockdown duration
                knockdown_frames = self._calculate_knockdown_duration(
                    game, tech_event.frame
                )

                # Determine tech situation from frame data
                frame_data = game.get_frame(tech_event.frame)
                tech_situation = "grounded"
                if frame_data:
                    # Check if on platform (y > 5) or main stage
                    if frame_data.player.position_y > 5:
                        tech_situation = "platform"

                # Detect if this was a meteor situation
                was_meteor = self._detect_meteor(game, tech_event.frame)

                # Identify opponent's followup move
                opponent_punish = self._identify_opponent_punish(game, tech_event.frame)

                # Create typed context
                tech_ctx = TechContext(
                    tech_situation=tech_situation,
                    was_meteor=was_meteor,
                    followup_damage=followup_damage,
                    knockdown_frames=knockdown_frames,
                    opponent_punish=opponent_punish,
                )

                mistakes.append(MistakeEvent(
                    type=MistakeType.MISSED_TECH,
                    frame=tech_event.frame,
                    severity=self._calculate_severity(followup_damage),
                    description="Missed tech",
                    situation=situation,
                    tech_context=tech_ctx,
                    details={
                        "followup_damage": followup_damage,
                        "tech_type": tech_event.tech_type,
                        "tech_situation": tech_situation,
                    },
                ))

        return mistakes

    def _calculate_followup_damage(self, game: ParsedGame, tech_frame: int) -> float:
        """Calculate damage taken after missed tech."""
        # Look at next 60 frames (1 second) for damage
        start_percent = None
        end_percent = None

        for frame in game.frames:
            if frame.frame == tech_frame:
                start_percent = frame.player.percent
            elif frame.frame == tech_frame + 60:
                end_percent = frame.player.percent
                break

        if start_percent is not None and end_percent is not None:
            return max(0, end_percent - start_percent)
        return 0.0

    def _calculate_knockdown_duration(self, game: ParsedGame, tech_frame: int) -> int:
        """Calculate how many frames the player was in knockdown state."""
        from mra.parsing.action_states import DOWN_STATES

        knockdown_frames = 0
        in_knockdown = False

        for frame in game.frames:
            if frame.frame < tech_frame:
                continue
            if frame.frame > tech_frame + 120:  # Max 2 seconds to look
                break

            is_down = frame.player.action_state in DOWN_STATES
            if is_down:
                in_knockdown = True
                knockdown_frames += 1
            elif in_knockdown:
                # Exited knockdown state
                break

        return knockdown_frames

    def _detect_meteor(self, game: ParsedGame, tech_frame: int) -> bool:
        """Detect if the tech situation was caused by a meteor smash.

        A meteor is detected when:
        - Player was airborne before landing
        - Player's trajectory was primarily downward
        - Player came from above the landing position
        """
        from mra.parsing.action_states import HITSTUN_STATES, TUMBLE_STATES

        # Look at frames before the tech to see trajectory
        frames_to_check = 30  # About half second before tech

        prev_y = None
        was_airborne = False
        downward_frames = 0

        for frame in game.frames:
            if frame.frame < tech_frame - frames_to_check:
                continue
            if frame.frame >= tech_frame:
                break

            # Check if in tumble or hitstun (meteor would put you in tumble)
            if frame.player.action_state in TUMBLE_STATES | HITSTUN_STATES:
                was_airborne = True

                # Track vertical movement
                if prev_y is not None:
                    if frame.player.position_y < prev_y:
                        downward_frames += 1

                prev_y = frame.player.position_y

        # Meteor if: was airborne and moving mostly downward
        if was_airborne and downward_frames >= 5:
            return True

        return False

    def _identify_opponent_punish(
        self, game: ParsedGame, tech_frame: int
    ) -> str | None:
        """Identify what move the opponent used after the missed tech.

        Looks at opponent's action state in frames after the tech.
        """
        from mra.parsing.action_states import (
            AERIAL_ATTACK_STATES,
            GRAB_STATES,
            GROUNDED_ATTACK_STATES,
            ActionState,
        )

        # Look at frames after tech for opponent's punish
        for frame in game.frames:
            if frame.frame < tech_frame:
                continue
            if frame.frame > tech_frame + 30:  # Look 0.5 seconds ahead
                break

            opp_state = frame.opponent.action_state

            # Check if opponent is attacking or grabbing
            if opp_state in GROUNDED_ATTACK_STATES | AERIAL_ATTACK_STATES | GRAB_STATES:
                # Try to get a readable name from ActionState enum
                try:
                    return ActionState(opp_state).name.lower().replace("_", " ")
                except ValueError:
                    return f"attack (state {opp_state})"

        return None

    def _calculate_severity(self, followup_damage: float) -> float:
        """Calculate severity based on followup damage."""
        if followup_damage >= 50:
            return MistakeSeverity.MAJOR
        elif followup_damage >= 30:
            return MistakeSeverity.SIGNIFICANT
        elif followup_damage >= 15:
            return MistakeSeverity.MODERATE
        else:
            return MistakeSeverity.MINOR


class NoDIDetector(MistakeDetector):
    """Detects when player doesn't DI or uses suboptimal DI during hitstun.

    When calculator is available, provides accurate DI grading by:
    - Querying the actual knockback angle from the move
    - Computing optimal DI based on trajectory
    - Comparing player's actual DI to optimal and grading it

    Without calculator, falls back to heuristic-based detection.
    """

    name = "no_di"
    description = "Detects lack of DI input during knockback"
    default_severity = MistakeSeverity.SIGNIFICANT

    # Stick magnitude threshold for "no input"
    STICK_THRESHOLD = 0.3
    # Threshold for "weak DI"
    WEAK_DI_THRESHOLD = 0.7

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: str | None = None,
        opponent_character: str | None = None,
        stage: str | None = None,
    ):
        """Initialize with optional calculator for enhanced accuracy.

        Args:
            calculator: Calculator interface for knockback/DI queries
            player_character: Player's character for calculator queries
            opponent_character: Opponent's character for calculator queries
            stage: Stage name for calculator queries
        """
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

    def _estimate_knockback_angle(
        self, position_samples: list[tuple[float, float]]
    ) -> float | None:
        """Estimate knockback angle from position changes during hitstun.

        Uses early frames of hitstun to determine trajectory direction.

        Args:
            position_samples: List of (x, y) positions during hitstun

        Returns:
            Angle in degrees (0=right, 90=up, 180=left, 270=down), or None if
            insufficient movement to determine.
        """
        import math

        if len(position_samples) < 3:
            return None

        # Use positions from start to a few frames in (after hitlag ends)
        # This captures the initial knockback direction
        start = position_samples[0]
        # Use frame 3-5 to get past hitlag
        end_idx = min(5, len(position_samples) - 1)
        end = position_samples[end_idx]

        dx = end[0] - start[0]
        dy = end[1] - start[1]

        # Need meaningful movement to determine angle
        distance = math.sqrt(dx**2 + dy**2)
        if distance < 1.0:  # Less than 1 unit moved
            return None

        angle = math.degrees(math.atan2(dy, dx))
        if angle < 0:
            angle += 360

        return angle

    def _calculate_optimal_di(
        self,
        knockback_angle: float,
        player_x: float,
        player_y: float,
        is_high_knockback: bool = True,
    ) -> tuple[float, str]:
        """Calculate optimal DI angle based on knockback trajectory.

        For survival DI (high knockback), DI perpendicular to knockback trajectory.
        We choose the perpendicular direction that sends us more toward stage center
        or away from the nearest blast zone.

        For combo DI (low knockback), may want to DI toward platforms/stage.

        Args:
            knockback_angle: Estimated knockback trajectory in degrees
            player_x: Player's X position
            player_y: Player's Y position
            is_high_knockback: True if this is survival situation

        Returns:
            (optimal_angle, description) tuple
        """
        import math

        # Calculate optimal DI direction heuristically.
        # NOTE: DI shifts the launch angle by up to ~18 degrees, it doesn't
        # move you directly. Perpendicular DI gives maximum angle shift.
        # We calculate both perpendicular directions and score them based
        # on which shift would help survival more.
        perp1 = (knockback_angle + 90) % 360
        perp2 = (knockback_angle - 90) % 360

        # Convert to direction vectors (representing where stick would point)
        perp1_x = math.cos(math.radians(perp1))
        perp1_y = math.sin(math.radians(perp1))
        perp2_x = math.cos(math.radians(perp2))
        perp2_y = math.sin(math.radians(perp2))

        # Determine which perpendicular is better based on context
        # General heuristic: DI toward stage center horizontally,
        # and consider vertical position for up/down preference

        # Score each option based on how much it helps survival
        score1 = 0.0
        score2 = 0.0

        # Horizontal: prefer DI toward center (x=0)
        if player_x > 0:
            # Player is right of center, prefer leftward DI
            score1 += -perp1_x
            score2 += -perp2_x
        else:
            # Player is left of center, prefer rightward DI
            score1 += perp1_x
            score2 += perp2_x

        # Vertical consideration for diagonal knockbacks
        # If being knocked up, DI that brings you down slightly is better
        # If being knocked horizontally near top, DI down
        if player_y > 30:  # High up
            score1 += -perp1_y * 0.5  # Prefer downward component
            score2 += -perp2_y * 0.5
        elif player_y < -10:  # Low/offstage
            score1 += perp1_y * 0.5  # Prefer upward component
            score2 += perp2_y * 0.5

        # Choose better option
        if score1 >= score2:
            optimal = perp1
            opt_x, opt_y = perp1_x, perp1_y
        else:
            optimal = perp2
            opt_x, opt_y = perp2_x, perp2_y

        # Generate human-readable description
        if opt_y > 0.7:
            direction = "up"
        elif opt_y < -0.7:
            direction = "down"
        elif opt_x > 0.7:
            direction = "right"
        elif opt_x < -0.7:
            direction = "left"
        elif opt_x > 0 and opt_y > 0:
            direction = "up-right"
        elif opt_x < 0 and opt_y > 0:
            direction = "up-left"
        elif opt_x > 0 and opt_y < 0:
            direction = "down-right"
        else:
            direction = "down-left"

        # Add context about why this DI
        kb_direction = self._angle_to_direction(knockback_angle)
        description = f"{direction} ({optimal:.0f}°) - perpendicular to {kb_direction} knockback"

        return optimal, description

    def _angle_to_direction(self, angle: float) -> str:
        """Convert angle to human-readable direction."""
        # Normalize to 0-360
        angle = angle % 360

        if 337.5 <= angle or angle < 22.5:
            return "rightward"
        elif 22.5 <= angle < 67.5:
            return "up-right"
        elif 67.5 <= angle < 112.5:
            return "upward"
        elif 112.5 <= angle < 157.5:
            return "up-left"
        elif 157.5 <= angle < 202.5:
            return "leftward"
        elif 202.5 <= angle < 247.5:
            return "down-left"
        elif 247.5 <= angle < 292.5:
            return "downward"
        else:
            return "down-right"

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect no DI and bad DI situations."""
        mistakes: list[MistakeEvent] = []

        # Track hitstun sequences
        in_hitstun = False
        hitstun_start = None
        hitstun_di_samples: list[tuple[float, float]] = []  # (stick_x, stick_y)
        hitstun_positions: list[tuple[float, float]] = []  # (pos_x, pos_y) for knockback estimation
        percent_when_hit = 0.0
        opponent_move: str | None = None
        stock_at_hitstun_start = 0

        for ctx in analyzer.iterate_frames():
            player = ctx.player
            is_hit = is_in_hitstun(player.action_state)

            if is_hit and not in_hitstun:
                # Entering hitstun
                in_hitstun = True
                hitstun_start = ctx.current.frame
                hitstun_di_samples = []
                hitstun_positions = [(player.position_x, player.position_y)]
                percent_when_hit = player.percent
                stock_at_hitstun_start = player.stock_count
                # Try to identify the move that hit (from opponent's action state)
                opponent_move = self._identify_opponent_move(ctx.opponent)

            elif is_hit and in_hitstun:
                # Still in hitstun - sample stick position and player position
                stick_x = player.controller.stick_x
                stick_y = player.controller.stick_y
                hitstun_di_samples.append((stick_x, stick_y))
                hitstun_positions.append((player.position_x, player.position_y))

            elif not is_hit and in_hitstun:
                # Exiting hitstun - analyze DI quality
                # Check if player lost a stock (died from this hit)
                player_died = player.stock_count < stock_at_hitstun_start

                if hitstun_start is not None and len(hitstun_di_samples) > 0:
                    mistake = self._analyze_di_quality(
                        ctx, hitstun_start, hitstun_di_samples,
                        hitstun_positions, percent_when_hit,
                        opponent_move, situations, player_died
                    )
                    if mistake:
                        mistakes.append(mistake)

                in_hitstun = False
                hitstun_start = None
                hitstun_di_samples = []
                hitstun_positions = []

        return mistakes

    def _analyze_di_quality(
        self,
        ctx: FrameContext,
        hitstun_start: int,
        di_samples: list[tuple[float, float]],
        position_samples: list[tuple[float, float]],
        percent_when_hit: float,
        opponent_move: str | None,
        situations: list[SituationFrame] | None,
        player_died: bool = False,
    ) -> MistakeEvent | None:
        """Analyze DI quality during a hitstun sequence.

        Returns a MistakeEvent if DI was poor/missing, None otherwise.
        Also checks for survivable deaths when player died with bad DI.
        """
        import math

        # Compute average DI direction
        avg_x = sum(s[0] for s in di_samples) / len(di_samples)
        avg_y = sum(s[1] for s in di_samples) / len(di_samples)
        avg_magnitude = math.sqrt(avg_x**2 + avg_y**2)

        # Compute DI angle (0 = right, 90 = up, 180 = left, 270 = down)
        if avg_magnitude > 0.1:
            actual_di_angle = math.degrees(math.atan2(avg_y, avg_x))
            if actual_di_angle < 0:
                actual_di_angle += 360
        else:
            actual_di_angle = None  # No meaningful DI direction

        # Get situation
        situation = get_situation_at_frame(situations, hitstun_start)

        # Determine if we should use calculator for enhanced analysis
        optimal_di_angle = None
        di_grade = None
        grade_explanation = None
        calculator_verified = False
        could_have_survived = False  # Track if optimal DI would have survived

        if (
            self.calculator is not None
            and self.calculator.is_available()
            and opponent_move is not None
            and self.player_character is not None
            and self.opponent_character is not None
        ):
            # Use calculator for accurate DI grading
            try:
                from mra.calculator import CalculatorQuery, Character, Stage
                from mra.calculator.models import grade_di

                # Map character strings to enums
                try:
                    attacker_char = Character(self.opponent_character.lower())
                    victim_char = Character(self.player_character.lower())
                    stage_enum = Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD
                except ValueError:
                    attacker_char = None
                    victim_char = None
                    stage_enum = Stage.BATTLEFIELD

                if attacker_char and victim_char:
                    # Get optimal DI for this situation
                    optimal_di_angle = self.calculator.get_optimal_di_sync(
                        attacker=attacker_char,
                        victim=victim_char,
                        move=opponent_move,
                        percent=int(percent_when_hit),
                        stage=stage_enum,
                    )

                    if optimal_di_angle is not None:
                        calculator_verified = True

                        # Grade the DI
                        if actual_di_angle is not None:
                            # Query with actual DI to see survival difference
                            actual_query = CalculatorQuery(
                                attacker=attacker_char,
                                victim=victim_char,
                                move=opponent_move,
                                percent=int(percent_when_hit),
                                stage=stage_enum,
                                di_angle=actual_di_angle,
                            )
                            actual_result = self.calculator.query_sync(actual_query)

                            optimal_query = CalculatorQuery(
                                attacker=attacker_char,
                                victim=victim_char,
                                move=opponent_move,
                                percent=int(percent_when_hit),
                                stage=stage_enum,
                                di_angle=optimal_di_angle,
                            )
                            optimal_result = self.calculator.query_sync(optimal_query)

                            # Calculate survival difference
                            survival_diff = 0
                            could_have_survived = False
                            if actual_result and optimal_result:
                                if actual_result.kills and not optimal_result.kills:
                                    survival_diff = 15  # Died when could have survived
                                    could_have_survived = True
                                elif not actual_result.kills and optimal_result.kills:
                                    survival_diff = -5  # Survived unexpectedly

                            di_grade, grade_explanation = grade_di(
                                actual_di_angle, optimal_di_angle, survival_diff
                            )
                        else:
                            # No DI at all - check if optimal DI survives
                            di_grade = "F"
                            grade_explanation = "No DI input detected"
                            # Query with optimal DI to check survivability
                            optimal_query = CalculatorQuery(
                                attacker=attacker_char,
                                victim=victim_char,
                                move=opponent_move,
                                percent=int(percent_when_hit),
                                stage=stage_enum,
                                di_angle=optimal_di_angle,
                            )
                            optimal_result = self.calculator.query_sync(optimal_query)
                            if optimal_result and not optimal_result.kills:
                                could_have_survived = True

            except Exception as e:
                # Calculator failed, fall back to heuristic
                import logging
                logging.getLogger(__name__).debug(f"Calculator DI grading failed: {e}")

        # Fallback: heuristic-based analysis using knockback trajectory
        if optimal_di_angle is None:
            # Estimate knockback angle from position changes during hitstun
            estimated_kb_angle = self._estimate_knockback_angle(position_samples)

            if estimated_kb_angle is not None:
                # Calculate perpendicular DI based on actual knockback trajectory
                optimal_di_angle, recommended_direction = self._calculate_optimal_di(
                    knockback_angle=estimated_kb_angle,
                    player_x=ctx.player.position_x,
                    player_y=ctx.player.position_y,
                    is_high_knockback=(len(position_samples) > 10),  # Longer hitstun = higher KB
                )
            else:
                # Fallback when we can't determine knockback (very short hitstun)
                # Use stage position as last resort
                if ctx.player.position_x > 0:
                    optimal_di_angle = 180.0  # DI left toward center
                    recommended_direction = "left (toward center)"
                else:
                    optimal_di_angle = 0.0  # DI right toward center
                    recommended_direction = "right (toward center)"
        else:
            recommended_direction = f"{optimal_di_angle:.0f}° (calculator-verified)"

        # Determine mistake type and severity
        if avg_magnitude < self.STICK_THRESHOLD:
            # No DI
            mistake_type = MistakeType.NO_DI
            severity = MistakeSeverity.SIGNIFICANT
            description = "No DI during knockback"
            di_effectiveness = 0.0
        elif avg_magnitude < self.WEAK_DI_THRESHOLD:
            # Weak DI
            mistake_type = MistakeType.BAD_DI
            severity = MistakeSeverity.MODERATE
            description = f"Weak DI (magnitude {avg_magnitude:.2f})"
            di_effectiveness = avg_magnitude
        elif di_grade and di_grade in ["D", "F"]:
            # Wrong direction DI (only if calculator verified)
            mistake_type = MistakeType.BAD_DI
            severity = MistakeSeverity.SIGNIFICANT if di_grade == "F" else MistakeSeverity.MODERATE
            angle_diff = abs(actual_di_angle - optimal_di_angle) if actual_di_angle else 180
            if angle_diff > 180:
                angle_diff = 360 - angle_diff
            description = f"Suboptimal DI direction ({angle_diff:.0f}° off)"
            di_effectiveness = max(0, 1.0 - (angle_diff / 180))
        elif di_grade and di_grade == "C":
            # Acceptable but not great - only flag if severity warrants it
            # Don't create mistake for C-grade DI
            return None
        else:
            # Good or excellent DI - no mistake
            return None

        # Check for survivable death - player died but could have survived with proper DI
        if player_died and could_have_survived and calculator_verified:
            mistake_type = MistakeType.SURVIVABLE_DEATH
            severity = MistakeSeverity.CRITICAL
            description = (
                f"Died at {percent_when_hit:.0f}% - "
                f"proper DI ({recommended_direction}) would have survived"
            )

        # Create detailed DI context
        di_ctx = DIContext(
            stick_x=avg_x,
            stick_y=avg_y,
            stick_magnitude=avg_magnitude,
            recommended_direction=recommended_direction,
            knockback_angle=optimal_di_angle or 0.0,
            di_effectiveness=di_effectiveness,
            kill_percent=None,  # Could be enhanced with calculator
        )

        return MistakeEvent(
            type=mistake_type,
            frame=hitstun_start,
            severity=float(severity),
            description=description,
            situation=situation,
            di_context=di_ctx,
            calculator_verified=calculator_verified,
            stick_x=avg_x,
            stick_y=avg_y,
            recommended_di=recommended_direction,
            details={
                "stick_magnitude": avg_magnitude,
                "actual_di_angle": actual_di_angle,
                "optimal_di_angle": optimal_di_angle,
                "di_grade": di_grade,
                "grade_explanation": grade_explanation,
                "hitstun_duration": len(di_samples),
                "percent_when_hit": percent_when_hit,
                "opponent_move": opponent_move,
                "calculator_verified": calculator_verified,
                "player_died": player_died,
                "could_have_survived": could_have_survived,
            },
        )

    def _identify_opponent_move(self, opponent: PlayerState) -> str | None:
        """Try to identify what move the opponent used based on action state."""

        # Map common attack states to move names
        attack_state_map = {
            ActionState.ATTACK_AIR_N: "nair",
            ActionState.ATTACK_AIR_F: "fair",
            ActionState.ATTACK_AIR_B: "bair",
            ActionState.ATTACK_AIR_HI: "uair",
            ActionState.ATTACK_AIR_LW: "dair",
            ActionState.ATTACK_S3_HI: "utilt",
            ActionState.ATTACK_S3_S: "ftilt",
            ActionState.ATTACK_S3_LW: "dtilt",
            ActionState.ATTACK_HI3: "utilt",
            ActionState.ATTACK_LW3: "dtilt",
            ActionState.ATTACK_S4_HI: "usmash",
            ActionState.ATTACK_S4_S: "fsmash",
            ActionState.ATTACK_S4_LW: "dsmash",
            ActionState.ATTACK_HI4: "usmash",
            ActionState.ATTACK_LW4: "dsmash",
            ActionState.ATTACK_DASH: "dash",
        }

        return attack_state_map.get(opponent.action_state)

    def _get_recommended_di(self, ctx: FrameContext) -> str:
        """Get recommended DI direction based on context (fallback method)."""
        # Simple heuristic: DI away from opponent
        if ctx.opponent.position_x > ctx.player.position_x:
            return "left (away from opponent)"
        else:
            return "right (away from opponent)"


class PanicOptionDetector(MistakeDetector):
    """Detects panic options (immediate defensive action after hitstun)."""

    name = "panic_option"
    description = "Detects predictable defensive options immediately after hitstun"
    default_severity = MistakeSeverity.MODERATE

    # Frames after hitstun to check for panic option
    PANIC_WINDOW = 5

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect panic options."""
        mistakes: list[MistakeEvent] = []

        # Find transitions from hitstun to defensive options
        for i, transition in enumerate(analyzer.transitions):
            if transition.player != "player":
                continue

            # Check if exiting hitstun
            if transition.from_state not in HITSTUN_STATES:
                continue

            # Look for defensive option within window
            hitstun_end_frame = transition.frame

            for later_transition in analyzer.transitions[i:]:
                if later_transition.player != "player":
                    continue

                frame_diff = later_transition.frame - hitstun_end_frame
                if frame_diff > self.PANIC_WINDOW:
                    break

                # Check for panic options
                if later_transition.to_state in ROLL_STATES:
                    option_name = "roll"
                elif later_transition.to_state in SPOTDODGE_STATES:
                    option_name = "spot dodge"
                else:
                    continue

                # Check if opponent was actually threatening
                frame_data = game.get_frame(later_transition.frame)
                if frame_data is None:
                    continue

                opponent_dist = (
                    (frame_data.player.position_x - frame_data.opponent.position_x) ** 2 +
                    (frame_data.player.position_y - frame_data.opponent.position_y) ** 2
                ) ** 0.5

                # If opponent is far, this might be panic
                if opponent_dist > 30:
                    situation = get_situation_at_frame(situations, later_transition.frame)

                    # Determine opponent state for context
                    opp_state = frame_data.opponent.action_state
                    if opp_state in HITSTUN_STATES:
                        opponent_state_desc = "in hitstun (you had advantage)"
                    elif opp_state in ACTIONABLE_STATES:
                        opponent_state_desc = f"far away ({opponent_dist:.0f} units)"
                    else:
                        opponent_state_desc = "not threatening"

                    # Provide specific alternatives based on option used
                    if option_name == "roll":
                        alternatives_str = "wavedash back, dash away, or shield"
                    else:  # spot dodge
                        alternatives_str = "wait and punish, dash away, or shield"

                    mistakes.append(MistakeEvent(
                        type=MistakeType.PANIC_OPTION,
                        frame=later_transition.frame,
                        severity=self.default_severity,
                        description=f"Panic {option_name} after hitstun",
                        situation=situation,
                        details={
                            "option_used": option_name,
                            "frames_after_hitstun": frame_diff,
                            "opponent_distance": opponent_dist,
                            "alternatives": alternatives_str,
                            "opponent_state": opponent_state_desc,
                        },
                    ))

                break  # Only detect first panic option per hitstun

        return mistakes


class DetectorRegistry:
    """Registry for managing mistake detectors."""

    def __init__(self):
        self._detectors: dict[str, MistakeDetector] = {}

    def register(self, detector: MistakeDetector) -> None:
        """Register a detector."""
        self._detectors[detector.name] = detector

    def get(self, name: str) -> MistakeDetector | None:
        """Get a detector by name."""
        return self._detectors.get(name)

    def get_all(self) -> list[MistakeDetector]:
        """Get all registered detectors."""
        return list(self._detectors.values())

    def detect_all(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Run all detectors and aggregate results."""
        all_mistakes: list[MistakeEvent] = []

        for detector in self._detectors.values():
            mistakes = detector.detect(game, analyzer, situations, character_data)
            all_mistakes.extend(mistakes)

        # Sort by frame
        all_mistakes.sort(key=lambda m: m.frame)
        return all_mistakes


class DroppedPunishDetector(MistakeDetector):
    """Detects when a punish deals less damage than optimal.

    When calculator is available, also detects missed kill confirms
    by checking if any moves would have killed at the opponent's percent.
    """

    name = "dropped_punish"
    description = "Detects suboptimal punish damage compared to known punish trees"
    default_severity = MistakeSeverity.MODERATE

    # Minimum expected damage to trigger detection
    MIN_EXPECTED_DAMAGE = 15

    # Threshold for "dropped" - if actual is less than this % of expected
    DROPPED_THRESHOLD = 0.6  # 60%

    # Minimum percent to check for kill confirms
    KILL_CONFIRM_PERCENT_THRESHOLD = 60

    def __init__(
        self,
        punish_trees: dict | None = None,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: str | None = None,
        opponent_character: str | None = None,
        stage: str | None = None,
    ):
        """Initialize with optional punish tree data and calculator.

        Args:
            punish_trees: Punish tree data from knowledge base
            calculator: Optional calculator for enhanced kill confirm detection
            player_character: Player's character for calculator queries
            opponent_character: Opponent's character for calculator queries
            stage: Stage name for calculator queries
        """
        self.punish_trees = punish_trees or {}
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect dropped punishes and missed kill confirms."""
        mistakes: list[MistakeEvent] = []

        for combo in analyzer.combos:
            # Skip very short interactions
            if combo.total_damage < 5:
                continue

            # Get opponent percent at combo start and end
            start_frame = game.get_frame(combo.start_frame)
            end_frame = game.get_frame(combo.end_frame)
            if not start_frame:
                continue

            opponent_percent_start = start_frame.opponent.percent
            opponent_percent_end = (
                end_frame.opponent.percent if end_frame else opponent_percent_start
            )

            # Get expected damage from punish trees
            expected_damage = self._get_expected_damage(
                combo.opener, opponent_percent_start, character_data
            )

            if expected_damage < self.MIN_EXPECTED_DAMAGE:
                continue

            # Check if punish was dropped
            actual_damage = combo.total_damage
            damage_ratio = actual_damage / expected_damage

            if damage_ratio < self.DROPPED_THRESHOLD:
                situation = get_situation_at_frame(situations, combo.start_frame)

                # Calculate severity based on how much damage was left on table
                missed_damage = expected_damage - actual_damage
                severity = min(1.0, missed_damage / 40)  # Max severity at 40% missed

                mistakes.append(MistakeEvent(
                    type=MistakeType.DROPPED_PUNISH,
                    frame=combo.start_frame,
                    severity=severity,
                    description=(
                        f"Dropped punish: dealt {actual_damage:.0f}% "
                        f"vs {expected_damage:.0f}% expected"
                    ),
                    situation=situation,
                    damage_dealt=actual_damage,
                    optimal_damage=expected_damage,
                    details={
                        "opener": combo.opener,
                        "hit_count": combo.hit_count,
                        "opponent_percent": opponent_percent_start,
                        "damage_ratio": damage_ratio,
                    },
                ))

            # Check for missed kill confirms using calculator
            # Only check if combo didn't kill and opponent was at kill percent
            if (
                not combo.killed
                and opponent_percent_end >= self.KILL_CONFIRM_PERCENT_THRESHOLD
            ):
                kill_confirm_mistake = self._check_missed_kill_confirm(
                    combo, opponent_percent_end, situations
                )
                if kill_confirm_mistake:
                    mistakes.append(kill_confirm_mistake)

        return mistakes

    def _check_missed_kill_confirm(
        self,
        combo: ComboSequence,
        opponent_percent: float,
        situations: list[SituationFrame] | None,
    ) -> MistakeEvent | None:
        """Check if kill moves were available but not used.

        Uses calculator to find which moves would have killed at this percent.
        """
        if (
            self.calculator is None
            or not self.calculator.is_available()
            or not self.player_character
            or not self.opponent_character
        ):
            return None

        try:
            from mra.calculator import Character, Stage

            # Map character strings to enums
            try:
                attacker_char = Character(self.player_character.lower())
                victim_char = Character(self.opponent_character.lower())
                stage_enum = (
                    Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD
                )
            except ValueError:
                return None

            # Get list of kill moves at this percent
            kill_moves = self.calculator.get_kill_moves_sync(
                attacker=attacker_char,
                victim=victim_char,
                percent=int(opponent_percent),
                stage=stage_enum,
            )

            if not kill_moves:
                return None

            # Check if any of the kill moves are realistic confirms
            # Filter to common kill confirms (not all kill moves are confirmable)
            confirmable_kills = self._filter_confirmable_moves(kill_moves)

            if not confirmable_kills:
                return None

            situation = get_situation_at_frame(situations, combo.end_frame)

            return MistakeEvent(
                type=MistakeType.MISSED_KILL_CONFIRM,
                frame=combo.end_frame,
                severity=MistakeSeverity.MAJOR,
                description=(
                    f"Missed kill confirm at {opponent_percent:.0f}%: "
                    f"{', '.join(confirmable_kills[:3])} would have killed"
                ),
                situation=situation,
                calculator_verified=True,
                details={
                    "opponent_percent": opponent_percent,
                    "available_kill_moves": kill_moves,
                    "confirmable_kill_moves": confirmable_kills,
                    "combo_opener": combo.opener,
                    "combo_damage": combo.total_damage,
                },
            )

        except Exception as e:
            import logging
            logging.getLogger(__name__).debug(f"Kill confirm check failed: {e}")
            return None

    def _filter_confirmable_moves(self, kill_moves: list[str]) -> list[str]:
        """Filter kill moves to those that are realistically confirmable.

        Not all kill moves can be easily confirmed - this filters to common
        kill confirms based on character-agnostic heuristics.
        """
        # Common confirmable kill moves (character-agnostic)
        confirmable_patterns = [
            "usmash", "upsmash", "up_smash",  # Most common kill confirm
            "fsmash", "fwdsmash", "forward_smash",
            "bair", "back_air",
            "uair", "up_air",
            "knee",  # Falcon
            "tipper",  # Marth
            "rest",  # Puff
        ]

        result = []
        for move in kill_moves:
            move_lower = move.lower()
            for pattern in confirmable_patterns:
                if pattern in move_lower:
                    result.append(move)
                    break

        return result

    def _get_expected_damage(
        self,
        opener: str | None,
        opponent_percent: float,
        character_data: dict | None,
    ) -> float:
        """Get expected damage from punish trees."""
        # Default expected damages by opener
        default_expected = {
            "grab": 25,
            "shine": 15,
            "uptilt": 22,
            "nair": 18,
            "dair": 20,
        }

        if not opener:
            return 20  # Default for unknown opener

        # Try to get from punish trees
        if self.punish_trees:
            followups = self.punish_trees.get(f"{opener}_followups", {})
            if followups:
                # Check vs_fastfaller first (most common)
                for category in ["vs_fastfaller", "vs_floaty", "grounded"]:
                    options = followups.get(category, [])
                    for opt in options:
                        if isinstance(opt, dict):
                            percent_range = opt.get("percent_range", [0, 999])
                            if percent_range[0] <= opponent_percent <= percent_range[1]:
                                return opt.get("expected_damage", 20)

        return default_expected.get(opener, 20)


class DroppedEdgeguardDetector(MistakeDetector):
    """Detects when opponent recovers for free during edgeguard."""

    name = "dropped_edgeguard"
    description = "Detects when opponent recovers while player had edgeguard advantage"
    default_severity = MistakeSeverity.SIGNIFICANT

    # Minimum opponent percent to consider it a dropped edgeguard
    MIN_PERCENT_THRESHOLD = 40

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect dropped edgeguards."""
        mistakes: list[MistakeEvent] = []

        if not situations:
            return mistakes

        # Find edgeguard situation sequences
        in_edgeguard = False
        edgeguard_start = None
        opponent_percent_at_start = 0.0
        opponent_offstage_frames = 0

        for i, sf in enumerate(situations):
            frame_data = game.get_frame(sf.frame)
            if not frame_data:
                continue

            is_edgeguard = sf.situation == Situation.ADVANTAGE_EDGEGUARD

            if is_edgeguard and not in_edgeguard:
                # Started edgeguard
                in_edgeguard = True
                edgeguard_start = sf.frame
                opponent_percent_at_start = frame_data.opponent.percent
                opponent_offstage_frames = 1

            elif is_edgeguard and in_edgeguard:
                # Still in edgeguard
                opponent_offstage_frames += 1

            elif not is_edgeguard and in_edgeguard:
                # Edgeguard ended - check if opponent recovered
                if edgeguard_start is not None:
                    # Check if opponent is back on stage with same stock
                    start_data = game.get_frame(edgeguard_start)
                    if start_data and frame_data:
                        opponent_recovered = (
                            frame_data.opponent.stock_count == start_data.opponent.stock_count
                            and not self._is_offstage(frame_data.opponent, analyzer)
                        )

                        # Only flag as dropped if:
                        # 1. Opponent was at significant percent
                        # 2. They were offstage for enough frames to react
                        # 3. They recovered successfully
                        if (
                            opponent_recovered
                            and opponent_percent_at_start >= self.MIN_PERCENT_THRESHOLD
                            and opponent_offstage_frames >= 30
                        ):
                            situation = Situation.ADVANTAGE_EDGEGUARD

                            # Higher severity at higher percents
                            severity = min(1.0, opponent_percent_at_start / 120)

                            # Determine recovery type based on position
                            opponent_y = frame_data.opponent.position_y
                            if opponent_y > 20:
                                recovery_type = "high"
                            elif opponent_y < -20:
                                recovery_type = "low"
                            else:
                                recovery_type = "side_b"

                            # Determine player position
                            player_x = frame_data.player.position_x
                            if abs(player_x) < 30:
                                player_position = "stage"
                            else:
                                player_position = "offstage" if abs(player_x) > 60 else "ledge"

                            # Create typed context
                            eg_ctx = EdgeguardContext(
                                opponent_percent=opponent_percent_at_start,
                                recovery_type=recovery_type,
                                player_position=player_position,
                                opponent_recovered_to="stage",
                                frames_to_react=opponent_offstage_frames,
                            )

                            mistakes.append(MistakeEvent(
                                type=MistakeType.DROPPED_EDGEGUARD,
                                frame=edgeguard_start,
                                severity=severity,
                                description=(
                                    f"Opponent recovered at {opponent_percent_at_start:.0f}%"
                                ),
                                situation=situation,
                                edgeguard_context=eg_ctx,
                                details={
                                    "opponent_percent": opponent_percent_at_start,
                                    "offstage_frames": opponent_offstage_frames,
                                    "recovery_duration_seconds": opponent_offstage_frames / 60.0,
                                },
                            ))

                in_edgeguard = False
                edgeguard_start = None
                opponent_offstage_frames = 0

        return mistakes

    def _is_offstage(self, player: PlayerState, analyzer: FrameAnalyzer) -> bool:
        """Check if player is offstage."""
        if analyzer.stage_geometry:
            return analyzer.stage_geometry.is_offstage(
                player.position_x, player.position_y
            )
        # Fallback: check if player is on ledge or far from center
        return player.action_state in LEDGE_STATES or abs(player.position_x) > 60


class DroppedComboDetector(MistakeDetector):
    """Detects when a combo ends while opponent is still at combo percent."""

    name = "dropped_combo"
    description = "Detects combos that end early while opponent was still comboable"
    default_severity = MistakeSeverity.MODERATE

    # Percent ranges where combos are typically possible
    COMBO_PERCENT_THRESHOLD = 80  # Below this, combos are usually possible

    # Minimum hits for it to be considered a "real" combo
    MIN_COMBO_HITS = 2

    # Minimum damage to be considered a notable combo
    MIN_COMBO_DAMAGE = 10

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect dropped combos."""
        mistakes: list[MistakeEvent] = []

        for combo in analyzer.combos:
            if combo.hit_count < self.MIN_COMBO_HITS:
                continue

            if combo.total_damage < self.MIN_COMBO_DAMAGE:
                continue

            # Get opponent percent at combo end
            if combo.end_frame is None:
                continue

            end_frame = game.get_frame(combo.end_frame)
            if not end_frame:
                continue

            opponent_percent = end_frame.opponent.percent

            # If opponent is still at combo percent, combo was likely dropped
            if opponent_percent < self.COMBO_PERCENT_THRESHOLD and not combo.killed:
                # Check if opponent escaped or if we dropped it
                # (If opponent is actionable but we didn't continue, it's dropped)

                situation = get_situation_at_frame(situations, combo.start_frame)

                # Higher severity at lower percent (more combo potential lost)
                severity = max(0.3, 1.0 - (opponent_percent / self.COMBO_PERCENT_THRESHOLD))

                # Estimate optimal damage: actual + potential remaining combo damage
                # At lower percent, more combo potential was lost
                remaining_combo_potential = (self.COMBO_PERCENT_THRESHOLD - opponent_percent) * 0.5
                optimal_damage = combo.total_damage + remaining_combo_potential
                efficiency = combo.total_damage / optimal_damage if optimal_damage > 0 else 1.0

                # Get opponent percent at combo start
                start_frame_data = game.get_frame(combo.start_frame)
                if start_frame_data:
                    opponent_percent_start = start_frame_data.opponent.percent
                else:
                    opponent_percent_start = opponent_percent - combo.total_damage

                punish_ctx = PunishContext(
                    damage_dealt=combo.total_damage,
                    optimal_damage=optimal_damage,
                    efficiency=efficiency,
                    hit_count=combo.hit_count,
                    opening_type="combo",
                    opponent_percent_start=opponent_percent_start,
                    opponent_percent_end=opponent_percent,
                    was_kill_opportunity=False,
                )

                mistakes.append(MistakeEvent(
                    type=MistakeType.DROPPED_COMBO,
                    frame=combo.end_frame,
                    severity=severity,
                    description=(
                        f"Dropped combo at {opponent_percent:.0f}% "
                        f"after {combo.total_damage:.0f}% damage"
                    ),
                    situation=situation,
                    damage_dealt=combo.total_damage,
                    optimal_damage=optimal_damage,
                    punish_context=punish_ctx,
                    details={
                        "hit_count": combo.hit_count,
                        "opponent_percent_at_end": opponent_percent,
                        "combo_duration_frames": combo.end_frame - combo.start_frame,
                    },
                ))

        return mistakes


class PredictableRecoveryDetector(MistakeDetector):
    """Detects predictable recovery patterns."""

    name = "predictable_recovery"
    description = "Detects when player uses the same recovery option repeatedly"
    default_severity = MistakeSeverity.MODERATE

    # Minimum recoveries to analyze for pattern
    MIN_RECOVERY_COUNT = 3

    # Threshold for "predictable" - same option this % of time
    PREDICTABLE_THRESHOLD = 0.8  # 80%

    def detect(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame] | None = None,
        character_data: dict | None = None,
    ) -> list[MistakeEvent]:
        """Detect predictable recovery patterns."""
        mistakes: list[MistakeEvent] = []

        if not situations:
            return mistakes

        # Track recovery options used
        recovery_options: list[tuple[int, str]] = []  # (frame, option)

        # Find all recovery situations
        in_recovery = False
        recovery_start = None

        for i, sf in enumerate(situations):
            is_offstage = sf.situation == Situation.DISADVANTAGE_OFFSTAGE

            if is_offstage and not in_recovery:
                in_recovery = True
                recovery_start = sf.frame

            elif not is_offstage and in_recovery and recovery_start is not None:
                # Recovery ended - determine what option was used
                option = self._detect_recovery_option(
                    game, recovery_start, sf.frame, analyzer
                )
                if option:
                    recovery_options.append((recovery_start, option))

                in_recovery = False
                recovery_start = None

        # Analyze patterns
        if len(recovery_options) >= self.MIN_RECOVERY_COUNT:
            option_counts: dict[str, int] = {}
            for _, option in recovery_options:
                option_counts[option] = option_counts.get(option, 0) + 1

            most_common = max(option_counts.items(), key=lambda x: x[1])
            usage_rate = most_common[1] / len(recovery_options)

            if usage_rate >= self.PREDICTABLE_THRESHOLD:
                # Find the last recovery where this pattern was used
                last_frame = recovery_options[-1][0]

                situation = Situation.DISADVANTAGE_OFFSTAGE

                # Suggest a mixup based on most common option
                mixup_suggestions = {
                    "up-b": "Try recovering low to ledge or stalling with double jump",
                    "ledge": "Mix in going high to stage or sweetspotting from different angles",
                    "jump": "Consider going lower or using side-B to mix up timing",
                    "double-jump": "Mix in air dodging to ledge or going directly to stage",
                }
                suggested_mixup = mixup_suggestions.get(
                    most_common[0],
                    "Vary your recovery timing and trajectory"
                )

                # Create typed context
                pattern_desc = (
                    f"Used '{most_common[0]}' for "
                    f"{most_common[1]}/{len(recovery_options)} recoveries"
                )
                recovery_ctx = RecoveryContext(
                    pattern_description=pattern_desc,
                    times_used=most_common[1],
                    pattern_predictability=usage_rate,
                    suggested_mixup=suggested_mixup,
                )

                desc = (
                    f"Predictable recovery: used '{most_common[0]}' "
                    f"{usage_rate:.0%} of time"
                )
                mistakes.append(MistakeEvent(
                    type=MistakeType.PREDICTABLE_RECOVERY,
                    frame=last_frame,
                    severity=self.default_severity,
                    description=desc,
                    situation=situation,
                    recovery_context=recovery_ctx,
                    details={
                        "most_common_option": most_common[0],
                        "usage_rate": usage_rate,
                        "total_recoveries": len(recovery_options),
                        "option_counts": option_counts,
                        "suggested_mixup": suggested_mixup,
                    },
                ))

        return mistakes

    def _detect_recovery_option(
        self,
        game: ParsedGame,
        start_frame: int,
        end_frame: int,
        analyzer: FrameAnalyzer,
    ) -> str | None:
        """Detect what recovery option was used."""

        # Recovery is detected by the state after using special moves
        # FALL_SPECIAL states occur after up-b
        fall_special_states = {
            ActionState.FALL_SPECIAL,
            ActionState.FALL_SPECIAL_F,
            ActionState.FALL_SPECIAL_B,
        }

        for transition in analyzer.transitions:
            if transition.player != "player":
                continue
            if transition.frame < start_frame or transition.frame > end_frame:
                continue

            if transition.to_state in fall_special_states:
                return "up-b"
            elif transition.to_state in LEDGE_STATES:
                return "ledge"
            elif transition.to_state in (ActionState.JUMP_F, ActionState.JUMP_B):
                return "jump"
            elif transition.to_state in (
                ActionState.JUMP_AERIAL_F, ActionState.JUMP_AERIAL_B
            ):
                return "double-jump"

        return None


# Create default registry with standard detectors
def create_default_registry(
    calculator: Optional["CalculatorInterface"] = None,
    player_character: str | None = None,
    opponent_character: str | None = None,
    stage: str | None = None,
    punish_trees: dict | None = None,
) -> DetectorRegistry:
    """Create a registry with all standard detectors.

    Args:
        calculator: Optional calculator for enhanced DI/punish analysis
        player_character: Player's character for calculator queries
        opponent_character: Opponent's character for calculator queries
        stage: Stage name for calculator queries
        punish_trees: Optional punish tree data from knowledge base

    Returns:
        DetectorRegistry with all standard detectors configured
    """
    registry = DetectorRegistry()
    registry.register(LCancelDetector())
    registry.register(MissedTechDetector())
    registry.register(NoDIDetector(
        calculator=calculator,
        player_character=player_character,
        opponent_character=opponent_character,
        stage=stage,
    ))
    registry.register(PanicOptionDetector())
    registry.register(DroppedPunishDetector(
        punish_trees=punish_trees,
        calculator=calculator,
        player_character=player_character,
        opponent_character=opponent_character,
        stage=stage,
    ))
    registry.register(DroppedEdgeguardDetector())
    registry.register(DroppedComboDetector())
    registry.register(PredictableRecoveryDetector())
    return registry
