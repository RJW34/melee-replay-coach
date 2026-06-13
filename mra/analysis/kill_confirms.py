"""Kill confirm detection and analysis.

This module provides:
- Database of known kill confirms per character
- Detection of kill confirm opportunities
- Analysis of missed kill confirms
- Calculator integration for confirm verification

Kill confirms are guaranteed kill sequences where:
1. A starter move connects at the right percent
2. The followup is guaranteed if executed correctly
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.parsing.action_states import ActionState
from mra.parsing.types import Character, ParsedGame


@dataclass
class KillConfirmDefinition:
    """Definition of a kill confirm for a character."""
    character: str
    starter: str  # Move that starts the confirm
    followup: str  # Move that kills
    min_percent: int  # Minimum % this works
    max_percent: int  # Maximum % before starter stops comboing
    execution_frames: int  # Frame window to execute followup
    di_dependent: bool = False  # Does DI affect viability?
    notes: str = ""

    @property
    def percent_range(self) -> tuple[int, int]:
        """Get the working percent range."""
        return (self.min_percent, self.max_percent)


@dataclass
class MissedKillConfirm:
    """A detected missed kill confirm opportunity."""
    frame: int
    confirm: KillConfirmDefinition
    starter_hit: bool  # Did the starter connect?
    followup_attempted: Optional[str]  # What move they did instead
    opponent_percent: int
    reason_missed: str  # "timing", "wrong_move", "no_followup"

    @property
    def severity(self) -> float:
        """Get severity based on how good the opportunity was."""
        # Higher severity if opponent was in kill percent range
        if self.confirm.min_percent <= self.opponent_percent <= self.confirm.max_percent:
            return 0.8  # Perfect opportunity
        elif self.opponent_percent > self.confirm.max_percent:
            return 0.4  # Slightly late
        else:
            return 0.6  # Slightly early


@dataclass
class KillConfirmOpportunity:
    """A detected kill confirm opportunity."""
    frame: int
    confirm: KillConfirmDefinition
    opponent_percent: int
    in_percent_range: bool
    executed: bool  # Was the confirm executed?
    resulted_in_kill: bool  # Did it kill?

    # What happened
    followup_move: Optional[str] = None
    frames_to_followup: Optional[int] = None


@dataclass
class KillConfirmAnalysisResult:
    """Summary of kill confirm analysis."""
    opportunities: list[KillConfirmOpportunity] = field(default_factory=list)
    missed_confirms: list[MissedKillConfirm] = field(default_factory=list)

    @property
    def total_opportunities(self) -> int:
        """Total kill confirm opportunities."""
        return len([o for o in self.opportunities if o.in_percent_range])

    @property
    def executed_confirms(self) -> int:
        """Number of confirms that were executed."""
        return len([o for o in self.opportunities if o.executed])

    @property
    def successful_kills(self) -> int:
        """Confirms that resulted in kills."""
        return len([o for o in self.opportunities if o.resulted_in_kill])

    @property
    def execution_rate(self) -> float:
        """Kill confirm execution rate."""
        total = self.total_opportunities
        if total == 0:
            return 0.0
        return self.executed_confirms / total


# Known kill confirms by character
# These are common tournament-viable confirms
KILL_CONFIRMS: dict[str, list[KillConfirmDefinition]] = {
    "fox": [
        KillConfirmDefinition(
            "fox", "uair", "uair", 60, 100, 15,
            di_dependent=True,
            notes="Uair chains into kill uair"
        ),
        KillConfirmDefinition(
            "fox", "uair", "usmash", 65, 85, 12,
            di_dependent=True,
            notes="Uair to upsmash at mid percent"
        ),
        KillConfirmDefinition(
            "fox", "shine", "usmash", 80, 100, 8,
            di_dependent=False,
            notes="Shine to upsmash (waveshine)"
        ),
        KillConfirmDefinition(
            "fox", "dair", "shine", 0, 30, 8,
            notes="Dair to shine (drill shine)"
        ),
    ],
    "falco": [
        KillConfirmDefinition(
            "falco", "dair", "shine", 0, 50, 8,
            notes="Dair to shine (pillar)"
        ),
        KillConfirmDefinition(
            "falco", "shine", "dair", 0, 80, 10,
            notes="Shine to dair (pillar)"
        ),
        KillConfirmDefinition(
            "falco", "fthrow", "fsmash", 90, 120, 20,
            di_dependent=True,
            notes="Forward throw to forward smash"
        ),
    ],
    "marth": [
        KillConfirmDefinition(
            "marth", "utilt", "tipper_fsmash", 85, 110, 20,
            di_dependent=True,
            notes="Uptilt to tipper forward smash"
        ),
        KillConfirmDefinition(
            "marth", "uthrow", "tipper_fsmash", 70, 90, 14,
            di_dependent=False,
            notes="Upthrow to tipper fsmash (chaingrab ender)"
        ),
        KillConfirmDefinition(
            "marth", "fair", "fair", 40, 80, 12,
            notes="Fair chains at mid percent"
        ),
        KillConfirmDefinition(
            "marth", "dthrow", "fsmash", 80, 110, 18,
            di_dependent=True,
            notes="Down throw to forward smash"
        ),
    ],
    "sheik": [
        KillConfirmDefinition(
            "sheik", "dthrow", "fair", 0, 70, 12,
            notes="Down throw to fair (tech chase)"
        ),
        KillConfirmDefinition(
            "sheik", "ftilt", "ftilt", 0, 50, 15,
            notes="Forward tilt chains"
        ),
        KillConfirmDefinition(
            "sheik", "fair", "fair", 60, 100, 15,
            di_dependent=True,
            notes="Fair to fair at kill percent"
        ),
    ],
    "falcon": [
        KillConfirmDefinition(
            "falcon", "stomp", "knee", 60, 100, 12,
            di_dependent=True,
            notes="Stomp to knee (classic)"
        ),
        KillConfirmDefinition(
            "falcon", "nair", "knee", 80, 120, 15,
            di_dependent=True,
            notes="Nair to knee"
        ),
        KillConfirmDefinition(
            "falcon", "uair", "uair", 40, 80, 12,
            notes="Uair chains"
        ),
        KillConfirmDefinition(
            "falcon", "uthrow", "knee", 70, 100, 18,
            di_dependent=True,
            notes="Upthrow to knee"
        ),
    ],
    "puff": [
        KillConfirmDefinition(
            "puff", "uair", "rest", 30, 60, 10,
            notes="Upair to rest"
        ),
        KillConfirmDefinition(
            "puff", "utilt", "rest", 20, 50, 8,
            notes="Uptilt to rest"
        ),
        KillConfirmDefinition(
            "puff", "pound", "rest", 0, 40, 12,
            notes="Pound to rest (guaranteed)"
        ),
    ],
    "peach": [
        KillConfirmDefinition(
            "peach", "dsmash", "dsmash", 0, 30, 20,
            notes="Dsmash chains at low percent"
        ),
        KillConfirmDefinition(
            "peach", "fair", "fair", 50, 100, 15,
            notes="Fair to fair"
        ),
        KillConfirmDefinition(
            "peach", "nair", "fsmash", 80, 120, 18,
            di_dependent=True,
            notes="Nair to forward smash"
        ),
    ],
}


# Move name mapping for detection
MOVE_STATE_MAP = {
    ActionState.ATTACK_AIR_N: "nair",
    ActionState.ATTACK_AIR_F: "fair",
    ActionState.ATTACK_AIR_B: "bair",
    ActionState.ATTACK_AIR_HI: "uair",
    ActionState.ATTACK_AIR_LW: "dair",
    ActionState.ATTACK_S3_S: "ftilt",
    ActionState.ATTACK_HI3: "utilt",
    ActionState.ATTACK_LW3: "dtilt",
    ActionState.ATTACK_S4_S: "fsmash",
    ActionState.ATTACK_HI4: "usmash",
    ActionState.ATTACK_LW4: "dsmash",
    ActionState.ATTACK_DASH: "dash",
    ActionState.THROW_F: "fthrow",
    ActionState.THROW_B: "bthrow",
    ActionState.THROW_HI: "uthrow",
    ActionState.THROW_LW: "dthrow",
}


class KillConfirmAnalyzer:
    """Analyzes kill confirm opportunities in a game."""

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: Optional[str] = None,
        opponent_character: Optional[str] = None,
        stage: Optional[str] = None,
    ):
        """Initialize kill confirm analyzer.

        Args:
            calculator: Optional calculator for verification
            player_character: Player's character
            opponent_character: Opponent's character
            stage: Stage for kill percent calculations
        """
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

        # Get confirms for this character
        self.confirms = KILL_CONFIRMS.get(
            player_character.lower() if player_character else "", []
        )

    def analyze(self, game: ParsedGame) -> KillConfirmAnalysisResult:
        """Analyze kill confirm opportunities in a game.

        Args:
            game: Parsed game data

        Returns:
            KillConfirmAnalysisResult with opportunities and missed confirms
        """
        opportunities: list[KillConfirmOpportunity] = []
        missed: list[MissedKillConfirm] = []

        if not self.confirms:
            return KillConfirmAnalysisResult(opportunities, missed)

        # Track state
        last_starter_frame = 0
        last_starter_confirm: Optional[KillConfirmDefinition] = None
        opponent_percent_at_starter = 0

        for frame_data in game.frames:
            player = frame_data.player
            opponent = frame_data.opponent

            # Get current move
            current_move = MOVE_STATE_MAP.get(player.action_state)

            # Check if current move is a kill confirm starter
            if current_move:
                for confirm in self.confirms:
                    if current_move == confirm.starter:
                        # Check if opponent is in hitstun (starter hit)
                        if opponent.hitstun_remaining > 0:
                            last_starter_frame = frame_data.frame
                            last_starter_confirm = confirm
                            opponent_percent_at_starter = int(opponent.percent)

            # Check if we're in a confirm window
            if last_starter_confirm:
                frames_since_starter = frame_data.frame - last_starter_frame

                # Within execution window?
                if frames_since_starter <= last_starter_confirm.execution_frames:
                    # Check if followup was executed
                    if current_move == last_starter_confirm.followup:
                        # Confirm was executed!
                        in_range = (
                            last_starter_confirm.min_percent <=
                            opponent_percent_at_starter <=
                            last_starter_confirm.max_percent
                        )

                        # Did it kill?
                        killed = opponent.stock_count < game.get_frame(
                            last_starter_frame
                        ).opponent.stock_count if game.get_frame(last_starter_frame) else False

                        opportunities.append(KillConfirmOpportunity(
                            frame=last_starter_frame,
                            confirm=last_starter_confirm,
                            opponent_percent=opponent_percent_at_starter,
                            in_percent_range=in_range,
                            executed=True,
                            resulted_in_kill=killed,
                            followup_move=current_move,
                            frames_to_followup=frames_since_starter,
                        ))

                        last_starter_confirm = None

                else:
                    # Window expired - missed opportunity
                    in_range = (
                        last_starter_confirm.min_percent <=
                        opponent_percent_at_starter <=
                        last_starter_confirm.max_percent
                    )

                    if in_range:
                        # This was a real missed opportunity
                        missed.append(MissedKillConfirm(
                            frame=last_starter_frame,
                            confirm=last_starter_confirm,
                            starter_hit=True,
                            followup_attempted=current_move,
                            opponent_percent=opponent_percent_at_starter,
                            reason_missed="timing" if current_move else "no_followup",
                        ))

                        opportunities.append(KillConfirmOpportunity(
                            frame=last_starter_frame,
                            confirm=last_starter_confirm,
                            opponent_percent=opponent_percent_at_starter,
                            in_percent_range=True,
                            executed=False,
                            resulted_in_kill=False,
                        ))

                    last_starter_confirm = None

        return KillConfirmAnalysisResult(opportunities, missed)


def get_confirms_for_character(character: str) -> list[KillConfirmDefinition]:
    """Get kill confirms for a character.

    Args:
        character: Character name

    Returns:
        List of kill confirm definitions
    """
    return KILL_CONFIRMS.get(character.lower(), [])
