"""Charged smash attack detection and analysis.

This module provides:
- Detection of charged smash attacks
- Charge frame estimation
- Calculator integration for charged knockback

Smash attacks can be charged for up to 60 frames, increasing damage
and knockback. This module detects charged smashes and can query
the calculator for accurate knockback with charge frames.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.parsing.action_states import ActionState
from mra.parsing.types import ParsedGame


# Maximum smash charge frames
MAX_CHARGE_FRAMES = 60

# Smash attack states
SMASH_ATTACK_STATES = {
    ActionState.ATTACK_S4_HI,
    ActionState.ATTACK_S4_HI_S,
    ActionState.ATTACK_S4_S,
    ActionState.ATTACK_S4_LW_S,
    ActionState.ATTACK_S4_LW,
    ActionState.ATTACK_HI4,
    ActionState.ATTACK_LW4,
}

# Map states to move names
SMASH_STATE_NAMES = {
    ActionState.ATTACK_S4_HI: "fsmash",
    ActionState.ATTACK_S4_HI_S: "fsmash",
    ActionState.ATTACK_S4_S: "fsmash",
    ActionState.ATTACK_S4_LW_S: "fsmash",
    ActionState.ATTACK_S4_LW: "fsmash",
    ActionState.ATTACK_HI4: "usmash",
    ActionState.ATTACK_LW4: "dsmash",
}


@dataclass
class ChargedSmashEvent:
    """A detected charged smash attack."""
    frame: int
    move: str  # "fsmash", "usmash", "dsmash"
    charge_frames: int  # 0-60
    hit_opponent: bool
    opponent_percent: Optional[float] = None

    # Calculator-enhanced data
    calculator_verified: bool = False
    knockback_uncharged: Optional[float] = None
    knockback_charged: Optional[float] = None
    knockback_increase: Optional[float] = None  # % increase

    # Kill potential
    kills_uncharged: Optional[bool] = None
    kills_charged: Optional[bool] = None

    @property
    def is_fully_charged(self) -> bool:
        """Check if smash was fully charged (60 frames)."""
        return self.charge_frames >= 60

    @property
    def charge_level(self) -> str:
        """Get charge level description."""
        if self.charge_frames == 0:
            return "uncharged"
        elif self.charge_frames < 20:
            return "light"
        elif self.charge_frames < 40:
            return "medium"
        elif self.charge_frames < 60:
            return "heavy"
        else:
            return "full"


@dataclass
class SmashChargeAnalysisResult:
    """Summary of charged smash analysis for a game."""
    events: list[ChargedSmashEvent] = field(default_factory=list)

    @property
    def total_smash_attacks(self) -> int:
        """Total smash attacks detected."""
        return len(self.events)

    @property
    def charged_smashes(self) -> int:
        """Number of smashes with any charge."""
        return len([e for e in self.events if e.charge_frames > 0])

    @property
    def fully_charged_smashes(self) -> int:
        """Number of fully charged smashes."""
        return len([e for e in self.events if e.is_fully_charged])

    @property
    def average_charge(self) -> float:
        """Average charge frames per smash."""
        if not self.events:
            return 0.0
        return sum(e.charge_frames for e in self.events) / len(self.events)

    def get_by_move(self) -> dict[str, list[ChargedSmashEvent]]:
        """Group events by move type."""
        result: dict[str, list[ChargedSmashEvent]] = {}
        for event in self.events:
            if event.move not in result:
                result[event.move] = []
            result[event.move].append(event)
        return result


class SmashChargeAnalyzer:
    """Analyzes charged smash attacks in a game."""

    # Minimum frames in smash state to consider it "started"
    MIN_SMASH_DURATION = 5

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: Optional[str] = None,
        opponent_character: Optional[str] = None,
        stage: Optional[str] = None,
    ):
        """Initialize smash charge analyzer.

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

    def analyze(self, game: ParsedGame) -> SmashChargeAnalysisResult:
        """Analyze charged smash attacks in a game.

        Detects smash attacks and estimates charge frames based on
        action_frame progression.

        Args:
            game: Parsed game data

        Returns:
            SmashChargeAnalysisResult with all detected smashes
        """
        events: list[ChargedSmashEvent] = []

        # Track smash attack state
        in_smash = False
        smash_start_frame = 0
        smash_state = 0
        prev_action_frame = 0.0
        charge_frames = 0

        for frame_data in game.frames:
            player = frame_data.player
            opponent = frame_data.opponent

            current_state = player.action_state
            is_smash_state = current_state in SMASH_ATTACK_STATES

            if is_smash_state and not in_smash:
                # Starting a smash attack
                in_smash = True
                smash_start_frame = frame_data.frame
                smash_state = current_state
                prev_action_frame = player.action_frame
                charge_frames = 0

            elif is_smash_state and in_smash:
                # Continuing smash - detect charging
                # Charging occurs when action_frame stays at 1 (or doesn't advance)
                if player.action_frame <= prev_action_frame + 0.5:
                    # Frame didn't advance much - likely charging
                    charge_frames += 1
                    charge_frames = min(charge_frames, MAX_CHARGE_FRAMES)

                prev_action_frame = player.action_frame

            elif not is_smash_state and in_smash:
                # Smash ended
                smash_duration = frame_data.frame - smash_start_frame

                if smash_duration >= self.MIN_SMASH_DURATION:
                    move = SMASH_STATE_NAMES.get(smash_state, "smash")

                    # Check if opponent got hit
                    hit_opponent = opponent.is_in_hitstun or opponent.hitstun_remaining > 0

                    event = ChargedSmashEvent(
                        frame=smash_start_frame,
                        move=move,
                        charge_frames=charge_frames,
                        hit_opponent=hit_opponent,
                        opponent_percent=opponent.percent if hit_opponent else None,
                    )

                    # Get calculator data if available and smash hit
                    if hit_opponent and self._can_use_calculator():
                        calc_data = self._query_charge_effect(
                            move, int(opponent.percent), charge_frames
                        )
                        if calc_data:
                            event.calculator_verified = True
                            event.knockback_uncharged = calc_data.get("kb_uncharged")
                            event.knockback_charged = calc_data.get("kb_charged")
                            event.kills_uncharged = calc_data.get("kills_uncharged")
                            event.kills_charged = calc_data.get("kills_charged")

                            if event.knockback_uncharged and event.knockback_charged:
                                event.knockback_increase = (
                                    (event.knockback_charged - event.knockback_uncharged) /
                                    event.knockback_uncharged * 100
                                )

                    events.append(event)

                in_smash = False
                charge_frames = 0

        return SmashChargeAnalysisResult(events=events)

    def _can_use_calculator(self) -> bool:
        """Check if calculator can be used for queries."""
        return (
            self.calculator is not None
            and self.calculator.is_available()
            and self.player_character is not None
            and self.opponent_character is not None
        )

    def _query_charge_effect(
        self, move: str, percent: int, charge_frames: int
    ) -> Optional[dict]:
        """Query calculator for charge effect on knockback."""
        if not self._can_use_calculator():
            return None

        try:
            from mra.calculator import CalculatorQuery, Character, Stage

            attacker = Character(self.player_character.lower())
            victim = Character(self.opponent_character.lower())
            stage = Stage(self.stage.lower()) if self.stage else Stage.BATTLEFIELD

            # Query with charge
            charged_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                smash_charge_frames=charge_frames,
            )
            charged_result = self.calculator.query_sync(charged_query)

            # Query without charge
            uncharged_query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
                smash_charge_frames=0,
            )
            uncharged_result = self.calculator.query_sync(uncharged_query)

            if charged_result and uncharged_result:
                return {
                    "kb_charged": charged_result.knockback_units,
                    "kb_uncharged": uncharged_result.knockback_units,
                    "kills_charged": charged_result.kills,
                    "kills_uncharged": uncharged_result.kills,
                }

            return None

        except Exception:
            return None
