"""Crouch Cancel (CC) analysis module.

This module provides:
- Detection of crouch cancel opportunities
- CC breakpoint queries via calculator
- CC effectiveness grading
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.parsing.action_states import (
    CROUCH_STATES,
    GROUNDED_ATTACK_STATES,
    HITSTUN_STATES,
    is_crouching,
)
from mra.parsing.types import ParsedGame


# Moves that can be crouch cancelled (generally grounded moves with KB)
# Multi-hit moves and certain specials may not CC well
CC_IMMUNE_MOVES = {
    "grab", "pummel", "throw",
    "rest",  # Puff rest ignores CC
}

# Default CC breakpoints by move type (approximations when calculator unavailable)
DEFAULT_CC_BREAKPOINTS = {
    "jab": 30,
    "jab1": 25,
    "jab2": 30,
    "jab3": 35,
    "ftilt": 45,
    "dtilt": 40,
    "utilt": 35,
    "fsmash": 25,
    "dsmash": 20,
    "usmash": 30,
    "nair": 40,
    "fair": 35,
    "bair": 30,
    "uair": 35,
    "dair": 25,
    "dash": 35,
}


@dataclass
class CCOpportunity:
    """A frame where crouch cancel was viable."""
    frame: int
    incoming_move: str
    cc_breakpoint: int  # Max % where CC works
    player_percent: float
    player_was_crouching: bool
    result: str  # "cc_success", "cc_missed", "too_high_percent"

    # Calculator-enhanced data
    calculator_verified: bool = False
    hitstun_with_cc: Optional[int] = None
    hitstun_without_cc: Optional[int] = None
    hitstun_saved: Optional[int] = None

    # Context
    could_have_punished: bool = False  # If CC would enable punish
    opponent_endlag: Optional[int] = None

    @property
    def cc_was_viable(self) -> bool:
        """Check if CC was viable at this percent."""
        return self.player_percent <= self.cc_breakpoint

    @property
    def missed_opportunity(self) -> bool:
        """Check if player missed a CC opportunity."""
        return self.cc_was_viable and not self.player_was_crouching


@dataclass
class CCAnalysisResult:
    """Summary of CC analysis for a game."""
    opportunities: list[CCOpportunity] = field(default_factory=list)

    @property
    def total_opportunities(self) -> int:
        """Total CC opportunities in the game."""
        return len([o for o in self.opportunities if o.cc_was_viable])

    @property
    def successful_ccs(self) -> int:
        """Number of successful crouch cancels."""
        return len([o for o in self.opportunities if o.result == "cc_success"])

    @property
    def missed_ccs(self) -> int:
        """Number of missed CC opportunities."""
        return len([o for o in self.opportunities if o.missed_opportunity])

    @property
    def cc_rate(self) -> float:
        """CC success rate (successful / viable opportunities)."""
        viable = self.total_opportunities
        if viable == 0:
            return 0.0
        return self.successful_ccs / viable

    @property
    def total_hitstun_saved(self) -> int:
        """Total hitstun frames saved by successful CCs."""
        return sum(
            o.hitstun_saved or 0
            for o in self.opportunities
            if o.result == "cc_success" and o.hitstun_saved
        )

    def get_missed_by_move(self) -> dict[str, int]:
        """Get count of missed CCs by move type."""
        missed: dict[str, int] = {}
        for opp in self.opportunities:
            if opp.missed_opportunity:
                move = opp.incoming_move
                missed[move] = missed.get(move, 0) + 1
        return missed


class CCAnalyzer:
    """Analyzes crouch cancel opportunities in a game."""

    # Minimum hitstun reduction to consider CC "effective"
    MIN_HITSTUN_REDUCTION = 5

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: Optional[str] = None,
        opponent_character: Optional[str] = None,
        stage: Optional[str] = None,
    ):
        """Initialize CC analyzer.

        Args:
            calculator: Optional calculator for accurate CC breakpoints
            player_character: Player's character for queries
            opponent_character: Opponent's character for queries
            stage: Stage for queries
        """
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

        # Cache CC breakpoints to avoid repeated queries
        self._breakpoint_cache: dict[tuple, int] = {}

    def analyze(self, game: ParsedGame) -> CCAnalysisResult:
        """Analyze CC opportunities in a game.

        Args:
            game: Parsed game data

        Returns:
            CCAnalysisResult with all opportunities
        """
        opportunities: list[CCOpportunity] = []

        # Track state for detecting hits
        prev_hitstun = 0.0

        for frame_data in game.frames:
            player = frame_data.player
            opponent = frame_data.opponent

            # Detect when player gets hit (entering hitstun)
            entering_hitstun = (
                player.hitstun_remaining > 0 and
                prev_hitstun == 0 and
                player.is_grounded  # CC only works grounded
            )

            if entering_hitstun:
                # Identify incoming move
                incoming_move = self._identify_opponent_move(opponent)

                if incoming_move and incoming_move.lower() not in CC_IMMUNE_MOVES:
                    # Get CC breakpoint for this move
                    cc_breakpoint = self._get_cc_breakpoint(incoming_move)

                    # Check if player was crouching when hit
                    was_crouching = is_crouching(player.action_state)

                    # Determine result
                    if player.percent > cc_breakpoint:
                        result = "too_high_percent"
                    elif was_crouching:
                        result = "cc_success"
                    else:
                        result = "cc_missed"

                    # Get enhanced data from calculator if available
                    hitstun_with_cc = None
                    hitstun_without_cc = None
                    hitstun_saved = None
                    calculator_verified = False

                    if self._can_use_calculator():
                        cc_data = self._query_cc_effect(
                            incoming_move,
                            int(player.percent)
                        )
                        if cc_data:
                            hitstun_with_cc = cc_data.get("hitstun_with_cc")
                            hitstun_without_cc = cc_data.get("hitstun_without_cc")
                            if hitstun_with_cc and hitstun_without_cc:
                                hitstun_saved = hitstun_without_cc - hitstun_with_cc
                            calculator_verified = True
                            # Update breakpoint with calculator value if available
                            if cc_data.get("cc_breakpoint"):
                                cc_breakpoint = cc_data["cc_breakpoint"]

                    opportunities.append(CCOpportunity(
                        frame=frame_data.frame,
                        incoming_move=incoming_move,
                        cc_breakpoint=cc_breakpoint,
                        player_percent=player.percent,
                        player_was_crouching=was_crouching,
                        result=result,
                        calculator_verified=calculator_verified,
                        hitstun_with_cc=hitstun_with_cc,
                        hitstun_without_cc=hitstun_without_cc,
                        hitstun_saved=hitstun_saved,
                    ))

            prev_hitstun = player.hitstun_remaining

        return CCAnalysisResult(opportunities=opportunities)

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
            ActionState.ATTACK_11: "jab1",
            ActionState.ATTACK_12: "jab2",
            ActionState.ATTACK_13: "jab3",
        }

        return attack_state_map.get(opponent.action_state)

    def _get_cc_breakpoint(self, move: str) -> int:
        """Get CC breakpoint for a move.

        If calculator is available, queries for accurate value.
        Otherwise uses default approximations.
        """
        move_lower = move.lower()

        # Check cache first
        cache_key = (self.opponent_character, self.player_character, move_lower)
        if cache_key in self._breakpoint_cache:
            return self._breakpoint_cache[cache_key]

        # Try calculator
        if self._can_use_calculator():
            breakpoint = self._query_cc_breakpoint(move_lower)
            if breakpoint is not None:
                self._breakpoint_cache[cache_key] = breakpoint
                return breakpoint

        # Fallback to defaults
        return DEFAULT_CC_BREAKPOINTS.get(move_lower, 35)

    def _can_use_calculator(self) -> bool:
        """Check if calculator can be used for queries."""
        return (
            self.calculator is not None
            and self.calculator.is_available()
            and self.player_character is not None
            and self.opponent_character is not None
        )

    def _query_cc_breakpoint(self, move: str) -> Optional[int]:
        """Query calculator for CC breakpoint.

        Binary searches to find max percent where CC is effective.
        """
        if not self._can_use_calculator():
            return None

        try:
            from mra.calculator import CalculatorQuery, Character, Stage

            attacker = Character(self.opponent_character.lower())
            victim = Character(self.player_character.lower())
            stage = Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD

            # Binary search for CC threshold
            # CC is "effective" when hitstun is significantly reduced
            low, high = 0, 100
            last_effective = 0

            while low <= high:
                mid = (low + high) // 2

                # Query with CC
                cc_query = CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    crouch_cancel=True,
                )
                cc_result = self.calculator.query_sync(cc_query)

                # Query without CC
                no_cc_query = CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    crouch_cancel=False,
                )
                no_cc_result = self.calculator.query_sync(no_cc_query)

                if cc_result and no_cc_result:
                    hitstun_diff = no_cc_result.hitstun_frames - cc_result.hitstun_frames

                    if hitstun_diff >= self.MIN_HITSTUN_REDUCTION:
                        # CC is still effective at this percent
                        last_effective = mid
                        low = mid + 1
                    else:
                        # CC no longer effective
                        high = mid - 1
                else:
                    # Query failed, move down
                    high = mid - 1

            return last_effective if last_effective > 0 else None

        except Exception:
            return None

    def _query_cc_effect(self, move: str, percent: int) -> Optional[dict]:
        """Query calculator for CC effect at specific percent."""
        if not self._can_use_calculator():
            return None

        try:
            from mra.calculator import CalculatorQuery, Character, Stage

            attacker = Character(self.opponent_character.lower())
            victim = Character(self.player_character.lower())
            stage = Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD

            # Query with CC
            cc_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                crouch_cancel=True,
            )
            cc_result = self.calculator.query_sync(cc_query)

            # Query without CC
            no_cc_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                crouch_cancel=False,
            )
            no_cc_result = self.calculator.query_sync(no_cc_query)

            if cc_result and no_cc_result:
                return {
                    "hitstun_with_cc": cc_result.hitstun_frames,
                    "hitstun_without_cc": no_cc_result.hitstun_frames,
                    "knockback_with_cc": cc_result.knockback_units,
                    "knockback_without_cc": no_cc_result.knockback_units,
                }

            return None

        except Exception:
            return None


def get_cc_grade(cc_rate: float) -> tuple[str, str]:
    """Grade CC usage based on success rate.

    Args:
        cc_rate: CC success rate (0.0 to 1.0)

    Returns:
        (grade, explanation) tuple
    """
    if cc_rate >= 0.8:
        return "A", "Excellent CC usage - taking advantage of most opportunities"
    elif cc_rate >= 0.6:
        return "B", "Good CC usage - catching most moves"
    elif cc_rate >= 0.4:
        return "C", "Average CC usage - room for improvement"
    elif cc_rate >= 0.2:
        return "D", "Below average CC usage - missing many opportunities"
    else:
        return "F", "Poor CC usage - not utilizing crouch cancel"
