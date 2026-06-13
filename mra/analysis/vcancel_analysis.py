"""V-Cancel (Velocity Cancel) analysis module.

This module provides:
- Detection of V-Cancel opportunities (landing during knockback)
- V-Cancel effectiveness analysis via calculator
- V-Cancel usage grading

V-Cancel Mechanics:
- Occurs when landing during the "damage fly" animation states
- Halves VERTICAL velocity (not horizontal) when landing during knockback
- The window is approximately floor(knockback/3) frames, not a fixed duration
- This is distinct from ASDI down, which shifts position during hitlag

For analysis purposes, we use an approximation since exact knockback
values require calculator integration.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.parsing.action_states import (
    DAMAGE_STATES,
    LANDING_LAG_STATES,
    NORMAL_LANDING_STATES,
    TUMBLE_STATES,
)
from mra.parsing.types import ParsedGame


# V-Cancel window approximation (actual: floor(knockback/3) frames)
# We use a reasonable default for mid-strength knockback (~60 KB units)
VCANCEL_WINDOW_FRAMES_DEFAULT = 20

# Minimum knockback to consider V-Cancel relevant
MIN_KNOCKBACK_FOR_VCANCEL = 30


def estimate_vcancel_window(knockback_units: float) -> int:
    """Estimate V-Cancel window based on knockback.

    Actual formula: window = floor(knockback / 3) frames.
    Strong knockback = longer window, weak knockback = shorter.

    Args:
        knockback_units: Knockback strength

    Returns:
        Estimated V-Cancel window in frames
    """
    if knockback_units <= 0:
        return VCANCEL_WINDOW_FRAMES_DEFAULT
    return max(1, int(knockback_units / 3))


@dataclass
class VCancelOpportunity:
    """A frame where V-Cancel was possible or occurred."""
    frame: int
    hit_frame: int  # Frame when player was hit
    landing_frame: int  # Frame when player landed
    frames_after_hit: int  # How many frames after hit did they land
    incoming_move: Optional[str]
    player_percent: float

    # Result
    vcanceled: bool  # Did V-Cancel occur (landed within window)
    in_vcancel_window: bool  # Was landing within V-Cancel timing

    # Calculator-enhanced data
    calculator_verified: bool = False
    knockback_without_vcancel: Optional[float] = None
    knockback_with_vcancel: Optional[float] = None
    velocity_reduction: Optional[float] = None  # % reduction

    # Context
    was_survival_relevant: bool = False  # Was this at kill percent

    @property
    def could_have_vcanceled(self) -> bool:
        """Check if V-Cancel was possible but missed."""
        return self.in_vcancel_window and not self.vcanceled

    @property
    def successful(self) -> bool:
        """Check if V-Cancel was successfully executed."""
        return self.vcanceled


@dataclass
class VCancelAnalysisResult:
    """Summary of V-Cancel analysis for a game."""
    opportunities: list[VCancelOpportunity] = field(default_factory=list)

    @property
    def total_opportunities(self) -> int:
        """Total V-Cancel opportunities (landings during knockback)."""
        return len([o for o in self.opportunities if o.in_vcancel_window])

    @property
    def successful_vcancels(self) -> int:
        """Number of successful V-Cancels."""
        return len([o for o in self.opportunities if o.successful])

    @property
    def vcancel_rate(self) -> float:
        """V-Cancel success rate."""
        total = self.total_opportunities
        if total == 0:
            return 0.0
        return self.successful_vcancels / total

    @property
    def survival_relevant_vcancels(self) -> int:
        """V-Cancels that mattered for survival (high %)."""
        return len([
            o for o in self.opportunities
            if o.successful and o.was_survival_relevant
        ])


class VCancelAnalyzer:
    """Analyzes V-Cancel opportunities in a game."""

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: Optional[str] = None,
        opponent_character: Optional[str] = None,
        stage: Optional[str] = None,
    ):
        """Initialize V-Cancel analyzer.

        Args:
            calculator: Optional calculator for knockback queries
            player_character: Player's character for queries
            opponent_character: Opponent's character for queries
            stage: Stage for queries
        """
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

    def analyze(self, game: ParsedGame) -> VCancelAnalysisResult:
        """Analyze V-Cancel opportunities in a game.

        Args:
            game: Parsed game data

        Returns:
            VCancelAnalysisResult with all opportunities
        """
        opportunities: list[VCancelOpportunity] = []

        # Track knockback state
        in_knockback = False
        knockback_start_frame = 0
        knockback_start_airborne = False
        incoming_move: Optional[str] = None
        percent_when_hit = 0.0

        for frame_data in game.frames:
            player = frame_data.player
            opponent = frame_data.opponent

            # Check if player is in knockback (hitstun, not tumble yet)
            is_in_damage = player.action_state in DAMAGE_STATES
            is_in_tumble = player.action_state in TUMBLE_STATES
            is_in_knockback = is_in_damage or is_in_tumble

            # Detect entering knockback
            if is_in_knockback and not in_knockback:
                in_knockback = True
                knockback_start_frame = frame_data.frame
                knockback_start_airborne = not player.is_grounded
                percent_when_hit = player.percent
                incoming_move = self._identify_opponent_move(opponent)

            # Detect landing during knockback
            if in_knockback:
                is_landing = (
                    player.action_state in NORMAL_LANDING_STATES or
                    player.action_state in LANDING_LAG_STATES or
                    (player.is_grounded and not knockback_start_airborne)
                )

                if is_landing or player.is_grounded:
                    frames_since_hit = frame_data.frame - knockback_start_frame

                    # V-Cancel window depends on knockback strength
                    # Without exact KB data, use generous default
                    vcancel_window = VCANCEL_WINDOW_FRAMES_DEFAULT
                    in_window = frames_since_hit <= vcancel_window

                    # V-Cancel only happens if landing within window while airborne
                    vcanceled = in_window and knockback_start_airborne

                    # Check if this was survival-relevant (high %)
                    survival_relevant = percent_when_hit >= 80

                    # Get calculator data if available
                    calculator_verified = False
                    knockback_without = None
                    knockback_with = None
                    velocity_reduction = None

                    if vcanceled and self._can_use_calculator() and incoming_move:
                        vcancel_data = self._query_vcancel_effect(
                            incoming_move, int(percent_when_hit)
                        )
                        if vcancel_data:
                            calculator_verified = True
                            knockback_without = vcancel_data.get("knockback_normal")
                            knockback_with = vcancel_data.get("knockback_vcancel")
                            if knockback_without and knockback_with:
                                velocity_reduction = (
                                    (knockback_without - knockback_with) /
                                    knockback_without * 100
                                )

                    opportunities.append(VCancelOpportunity(
                        frame=frame_data.frame,
                        hit_frame=knockback_start_frame,
                        landing_frame=frame_data.frame,
                        frames_after_hit=frames_since_hit,
                        incoming_move=incoming_move,
                        player_percent=percent_when_hit,
                        vcanceled=vcanceled,
                        in_vcancel_window=in_window,
                        calculator_verified=calculator_verified,
                        knockback_without_vcancel=knockback_without,
                        knockback_with_vcancel=knockback_with,
                        velocity_reduction=velocity_reduction,
                        was_survival_relevant=survival_relevant,
                    ))

                    # Reset tracking
                    in_knockback = False

            # Also reset if knockback ends without landing (full hitstun)
            if not is_in_knockback and in_knockback:
                in_knockback = False

        return VCancelAnalysisResult(opportunities=opportunities)

    def _identify_opponent_move(self, opponent) -> Optional[str]:
        """Identify what move the opponent used based on action state."""
        from mra.parsing.action_states import ActionState

        attack_state_map = {
            ActionState.ATTACK_AIR_N: "nair",
            ActionState.ATTACK_AIR_F: "fair",
            ActionState.ATTACK_AIR_B: "bair",
            ActionState.ATTACK_AIR_HI: "uair",
            ActionState.ATTACK_AIR_LW: "dair",
            ActionState.ATTACK_S3_HI: "ftilt",
            ActionState.ATTACK_S3_HI_S: "ftilt",
            ActionState.ATTACK_S3_S: "ftilt",
            ActionState.ATTACK_S3_LW_S: "ftilt",
            ActionState.ATTACK_S3_LW: "ftilt",
            ActionState.ATTACK_HI3: "utilt",
            ActionState.ATTACK_LW3: "dtilt",
            ActionState.ATTACK_S4_HI: "fsmash",
            ActionState.ATTACK_S4_HI_S: "fsmash",
            ActionState.ATTACK_S4_S: "fsmash",
            ActionState.ATTACK_S4_LW_S: "fsmash",
            ActionState.ATTACK_S4_LW: "fsmash",
            ActionState.ATTACK_HI4: "usmash",
            ActionState.ATTACK_LW4: "dsmash",
            ActionState.ATTACK_DASH: "dash",
        }

        return attack_state_map.get(opponent.action_state)

    def _can_use_calculator(self) -> bool:
        """Check if calculator can be used for queries."""
        return (
            self.calculator is not None
            and self.calculator.is_available()
            and self.player_character is not None
            and self.opponent_character is not None
        )

    def _query_vcancel_effect(self, move: str, percent: int) -> Optional[dict]:
        """Query calculator for V-Cancel effect at specific percent."""
        if not self._can_use_calculator():
            return None

        try:
            from mra.calculator import CalculatorQuery, Character, Stage

            attacker = Character(self.opponent_character.lower())
            victim = Character(self.player_character.lower())
            stage = Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD

            # Query with V-Cancel
            vc_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                v_cancel=True,
            )
            vc_result = self.calculator.query_sync(vc_query)

            # Query without V-Cancel
            normal_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                v_cancel=False,
            )
            normal_result = self.calculator.query_sync(normal_query)

            if vc_result and normal_result:
                return {
                    "knockback_vcancel": vc_result.knockback_units,
                    "knockback_normal": normal_result.knockback_units,
                    "hitstun_vcancel": vc_result.hitstun_frames,
                    "hitstun_normal": normal_result.hitstun_frames,
                }

            return None

        except Exception:
            return None


def get_vcancel_grade(vcancel_rate: float) -> tuple[str, str]:
    """Grade V-Cancel usage based on success rate.

    Args:
        vcancel_rate: V-Cancel success rate (0.0 to 1.0)

    Returns:
        (grade, explanation) tuple
    """
    if vcancel_rate >= 0.7:
        return "A", "Excellent V-Cancel usage - consistently landing early"
    elif vcancel_rate >= 0.5:
        return "B", "Good V-Cancel usage - landing within window often"
    elif vcancel_rate >= 0.3:
        return "C", "Average V-Cancel usage - some opportunities taken"
    elif vcancel_rate >= 0.1:
        return "D", "Below average V-Cancel usage - rarely landing early"
    else:
        return "F", "Poor V-Cancel usage - not using this technique"
