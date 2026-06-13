"""Edgeguard advisor for optimal edgeguard decision making.

Analyzes recovery situations and suggests optimal edgeguard options
based on character matchup, percent, and stage geometry.
"""

from dataclasses import dataclass, field
from enum import Enum

from mra.calculator.models import Character, Stage
from mra.parsing.stages import StageGeometry
from mra.scouting.report import KillThreshold, MatchupScoutingReport


class RecoveryResource(Enum):
    """Resources available for recovery."""

    DOUBLE_JUMP = "double_jump"
    SIDE_B = "side_b"
    UP_B = "up_b"
    AIRDODGE = "airdodge"
    WALL_JUMP = "wall_jump"  # Fox/Falco on Yoshi's


class RecoveryHeight(Enum):
    """Height categories for recovery."""

    HIGH = "high"  # Above stage level
    MID = "mid"  # Around ledge level
    LOW = "low"  # Below ledge, must up-B


class EdgeguardOption(Enum):
    """Edgeguard options available to the player."""

    # Stage positions
    WAIT_CENTER = "wait_center"  # Cover high recovery, react to low
    WAIT_LEDGE = "wait_ledge"  # Hold ledge to deny it
    LEDGE_DROP = "ledge_drop"  # Drop from ledge for aerial

    # Offstage options
    JUMP_OUT = "jump_out"  # Single jump offstage
    DOUBLE_JUMP_OUT = "double_jump_out"  # Commit hard
    RUN_OFF = "run_off"  # Run off stage without jumping

    # Specific coverage
    COVER_HIGH = "cover_high"  # Intercept high recovery
    COVER_LOW = "cover_low"  # Go deep to cover low
    COVER_LEDGE = "cover_ledge"  # Cover ledge snap


class EdgeguardRisk(Enum):
    """Risk level of edgeguard options."""

    SAFE = "safe"  # Low commitment, can reset
    MODERATE = "moderate"  # Some commitment needed
    RISKY = "risky"  # High commitment, can trade/die


@dataclass
class RecoveryProfile:
    """Recovery capabilities for a character."""

    character: Character

    # Recovery move properties
    up_b_distance: float  # Approximate units of recovery
    up_b_has_hitbox: bool  # Can attack during up-B
    up_b_sweetspot_only: bool  # Must sweetspot ledge (no high)

    side_b_useful: bool  # Side-B aids recovery
    side_b_distance: float  # Horizontal distance if useful

    # Jump height
    double_jump_height: float  # Approximate units

    # Special properties
    can_wall_jump: bool = False
    has_tether: bool = False  # Samus, Link, etc.
    has_float: bool = False  # Peach
    multiple_jumps: int = 1  # Puff/Kirby have 5

    # Vulnerability windows
    up_b_startup_frames: int = 0  # Frames before active
    up_b_endlag_frames: int = 0  # Frames of endlag if whiffs

    @property
    def recovery_rating(self) -> str:
        """Rate recovery quality."""
        total_distance = self.up_b_distance + self.double_jump_height
        if self.side_b_useful:
            total_distance += self.side_b_distance

        if total_distance > 150 or self.multiple_jumps > 1:
            return "excellent"
        elif total_distance > 100:
            return "good"
        elif total_distance > 70:
            return "average"
        else:
            return "poor"


# Character recovery profiles
CHARACTER_RECOVERY: dict[Character, RecoveryProfile] = {
    Character.FOX: RecoveryProfile(
        character=Character.FOX,
        up_b_distance=80.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=False,
        side_b_useful=True,
        side_b_distance=50.0,
        double_jump_height=35.0,
        can_wall_jump=True,
        up_b_startup_frames=21,
        up_b_endlag_frames=0,  # Goes into special fall
    ),
    Character.FALCO: RecoveryProfile(
        character=Character.FALCO,
        up_b_distance=60.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=True,  # Shorter than Fox
        side_b_useful=True,
        side_b_distance=45.0,
        double_jump_height=40.0,
        can_wall_jump=True,
        up_b_startup_frames=16,
        up_b_endlag_frames=0,
    ),
    Character.MARTH: RecoveryProfile(
        character=Character.MARTH,
        up_b_distance=70.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=False,  # Can go high
        side_b_useful=True,  # Can stall/mix up
        side_b_distance=20.0,
        double_jump_height=35.0,
        up_b_startup_frames=5,
        up_b_endlag_frames=24,
    ),
    Character.SHEIK: RecoveryProfile(
        character=Character.SHEIK,
        up_b_distance=65.0,
        up_b_has_hitbox=False,  # Vanish poof only
        up_b_sweetspot_only=False,
        side_b_useful=False,
        side_b_distance=0.0,
        double_jump_height=35.0,
        up_b_startup_frames=17,
        up_b_endlag_frames=29,
    ),
    Character.CAPTAIN_FALCON: RecoveryProfile(
        character=Character.CAPTAIN_FALCON,
        up_b_distance=55.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=True,
        side_b_useful=True,  # Can grab ledge
        side_b_distance=35.0,
        double_jump_height=40.0,
        up_b_startup_frames=14,
        up_b_endlag_frames=30,
    ),
    Character.JIGGLYPUFF: RecoveryProfile(
        character=Character.JIGGLYPUFF,
        up_b_distance=20.0,  # Sing is useless
        up_b_has_hitbox=False,
        up_b_sweetspot_only=False,
        side_b_useful=True,  # Pound gains horizontal
        side_b_distance=25.0,
        double_jump_height=25.0,
        multiple_jumps=5,
        up_b_startup_frames=24,
        up_b_endlag_frames=40,
    ),
    Character.PEACH: RecoveryProfile(
        character=Character.PEACH,
        up_b_distance=40.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=False,
        side_b_useful=True,  # Bomber
        side_b_distance=30.0,
        double_jump_height=30.0,
        has_float=True,
        up_b_startup_frames=15,
        up_b_endlag_frames=20,
    ),
    Character.ICE_CLIMBERS: RecoveryProfile(
        character=Character.ICE_CLIMBERS,
        up_b_distance=55.0,
        up_b_has_hitbox=True,
        up_b_sweetspot_only=True,
        side_b_useful=True,  # Squall
        side_b_distance=15.0,
        double_jump_height=35.0,
        has_tether=True,  # Belay
        up_b_startup_frames=17,
        up_b_endlag_frames=25,
    ),
}

# Default recovery for unknown characters
DEFAULT_RECOVERY = RecoveryProfile(
    character=Character.FOX,  # Placeholder
    up_b_distance=60.0,
    up_b_has_hitbox=True,
    up_b_sweetspot_only=False,
    side_b_useful=False,
    side_b_distance=0.0,
    double_jump_height=35.0,
)


@dataclass
class EdgeguardScenario:
    """A specific edgeguard situation to analyze."""

    opponent_x: float
    opponent_y: float
    opponent_percent: float

    # Resources remaining
    has_double_jump: bool = True
    has_used_side_b: bool = False
    has_used_up_b: bool = False

    # Stage info
    recovering_to_side: str = "right"  # "left" or "right"

    @property
    def distance_to_stage(self) -> float:
        """Approximate distance to stage center."""
        return (self.opponent_x**2 + self.opponent_y**2) ** 0.5

    @property
    def height_category(self) -> RecoveryHeight:
        """Categorize recovery height."""
        if self.opponent_y > 20:
            return RecoveryHeight.HIGH
        elif self.opponent_y > -30:
            return RecoveryHeight.MID
        else:
            return RecoveryHeight.LOW


@dataclass
class EdgeguardRecommendation:
    """A recommended edgeguard option with scoring."""

    option: EdgeguardOption
    risk: EdgeguardRisk
    score: float  # 0-1, higher is better

    description: str
    coverage: list[str]  # What this covers
    weakness: list[str]  # What this loses to

    # Kill data (if available from scouting report)
    kill_moves_available: list[KillThreshold] = field(default_factory=list)
    guaranteed_kills: list[KillThreshold] = field(default_factory=list)

    def __lt__(self, other: "EdgeguardRecommendation") -> bool:
        """Sort by score descending."""
        return self.score > other.score


class EdgeguardAdvisor:
    """Analyzes edgeguard situations and recommends options.

    Uses recovery profiles and scouting data to suggest optimal
    edgeguard positioning and timing.
    """

    def __init__(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
        stage_geometry: StageGeometry | None = None,
        scouting_report: MatchupScoutingReport | None = None,
    ):
        """Initialize advisor.

        Args:
            player: Player's character
            opponent: Opponent's character
            stage: Stage being played
            stage_geometry: Stage geometry data
            scouting_report: Optional scouting report for kill data
        """
        self.player = player
        self.opponent = opponent
        self.stage = stage
        self.stage_geometry = stage_geometry
        self.scouting_report = scouting_report

        # Get recovery profiles
        self.player_recovery = CHARACTER_RECOVERY.get(player, DEFAULT_RECOVERY)
        self.opponent_recovery = CHARACTER_RECOVERY.get(opponent, DEFAULT_RECOVERY)

    def analyze_scenario(
        self,
        scenario: EdgeguardScenario,
    ) -> list[EdgeguardRecommendation]:
        """Analyze an edgeguard scenario and recommend options.

        Args:
            scenario: The current edgeguard situation

        Returns:
            List of recommendations sorted by score
        """
        recommendations: list[EdgeguardRecommendation] = []

        # Get kill options at current percent
        kill_moves = []
        guaranteed_kills = []
        if self.scouting_report:
            kill_moves = self.scouting_report.get_kill_options_at_percent(
                scenario.opponent_percent
            )
            guaranteed_kills = self.scouting_report.get_guaranteed_kill_options(
                scenario.opponent_percent
            )

        height = scenario.height_category

        # Analyze based on recovery height
        if height == RecoveryHeight.HIGH:
            recommendations.extend(
                self._analyze_high_recovery(scenario, kill_moves, guaranteed_kills)
            )
        elif height == RecoveryHeight.LOW:
            recommendations.extend(
                self._analyze_low_recovery(scenario, kill_moves, guaranteed_kills)
            )
        else:  # MID
            recommendations.extend(
                self._analyze_mid_recovery(scenario, kill_moves, guaranteed_kills)
            )

        # Always add safe options
        recommendations.append(
            self._get_safe_option(scenario, kill_moves)
        )

        # Sort by score
        recommendations.sort()

        return recommendations

    def _analyze_high_recovery(
        self,
        scenario: EdgeguardScenario,
        kill_moves: list[KillThreshold],
        guaranteed_kills: list[KillThreshold],
    ) -> list[EdgeguardRecommendation]:
        """Analyze options for high recovery."""
        recs = []

        # Wait center - cover high with aerial
        recs.append(EdgeguardRecommendation(
            option=EdgeguardOption.WAIT_CENTER,
            risk=EdgeguardRisk.SAFE,
            score=0.7,
            description="Wait center stage and react to high recovery",
            coverage=["high aerial approach", "platform landing"],
            weakness=["low recovery", "ledge snap"],
            kill_moves_available=kill_moves,
            guaranteed_kills=guaranteed_kills,
        ))

        # Jump out to intercept
        if scenario.opponent_y > 30:  # Really high
            recs.append(EdgeguardRecommendation(
                option=EdgeguardOption.COVER_HIGH,
                risk=EdgeguardRisk.MODERATE,
                score=0.8 if kill_moves else 0.5,
                description="Jump up to intercept high recovery",
                coverage=["high recovery", "drift to stage"],
                weakness=["empty land to ledge", "fadeback"],
                kill_moves_available=kill_moves,
                guaranteed_kills=guaranteed_kills,
            ))

        return recs

    def _analyze_low_recovery(
        self,
        scenario: EdgeguardScenario,
        kill_moves: list[KillThreshold],
        guaranteed_kills: list[KillThreshold],
    ) -> list[EdgeguardRecommendation]:
        """Analyze options for low recovery."""
        recs = []

        # Must up-B from here - can be punished
        opp = self.opponent_recovery

        if opp.up_b_sweetspot_only:
            # Must go to ledge - can ledge guard
            recs.append(EdgeguardRecommendation(
                option=EdgeguardOption.WAIT_LEDGE,
                risk=EdgeguardRisk.SAFE,
                score=0.9,
                description=(
                    "Hold ledge to force worse recovery "
                    f"({self.opponent.value} must sweetspot)"
                ),
                coverage=["ledge snap", "low up-B"],
                weakness=["going really deep"],
                kill_moves_available=kill_moves,
                guaranteed_kills=guaranteed_kills,
            ))

        # Can go deep to punish up-B startup
        if scenario.opponent_y < -50:  # Very low
            risk = EdgeguardRisk.RISKY
            score = 0.6

            # Higher score if we have kill moves
            if guaranteed_kills:
                score = 0.85
            elif kill_moves:
                score = 0.75

            recs.append(EdgeguardRecommendation(
                option=EdgeguardOption.COVER_LOW,
                risk=risk,
                score=score,
                description="Go deep to intercept low recovery",
                coverage=[
                    "up-B startup",
                    "double jump",
                ],
                weakness=["trading", "getting hit by up-B"],
                kill_moves_available=kill_moves,
                guaranteed_kills=guaranteed_kills,
            ))

        # Ledge drop aerial for ledge coverage
        recs.append(EdgeguardRecommendation(
            option=EdgeguardOption.LEDGE_DROP,
            risk=EdgeguardRisk.MODERATE,
            score=0.7,
            description="Drop from ledge with aerial to cover up-B",
            coverage=["ledge snap", "up-B near ledge"],
            weakness=["recovering high", "going very deep"],
            kill_moves_available=kill_moves,
            guaranteed_kills=guaranteed_kills,
        ))

        return recs

    def _analyze_mid_recovery(
        self,
        scenario: EdgeguardScenario,
        kill_moves: list[KillThreshold],
        guaranteed_kills: list[KillThreshold],
    ) -> list[EdgeguardRecommendation]:
        """Analyze options for mid-height recovery."""
        recs = []

        # Most options available at mid height
        opp = self.opponent_recovery

        # Cover ledge
        recs.append(EdgeguardRecommendation(
            option=EdgeguardOption.COVER_LEDGE,
            risk=EdgeguardRisk.MODERATE,
            score=0.75,
            description="Cover ledge to force high or punish snap",
            coverage=["ledge snap", "side-B to ledge"],
            weakness=["going high", "going low"],
            kill_moves_available=kill_moves,
            guaranteed_kills=guaranteed_kills,
        ))

        # Run off for reactive coverage
        if self.player_recovery.recovery_rating in ["excellent", "good"]:
            recs.append(EdgeguardRecommendation(
                option=EdgeguardOption.RUN_OFF,
                risk=EdgeguardRisk.MODERATE,
                score=0.7,
                description="Run off stage to react to their option",
                coverage=["high approach", "horizontal recovery"],
                weakness=["up-B through you"],
                kill_moves_available=kill_moves,
                guaranteed_kills=guaranteed_kills,
            ))

        # If opponent has weak recovery, commit harder
        if opp.recovery_rating == "poor":
            score = 0.85 if kill_moves else 0.7
            recs.append(EdgeguardRecommendation(
                option=EdgeguardOption.JUMP_OUT,
                risk=EdgeguardRisk.MODERATE,
                score=score,
                description=(
                    f"Jump offstage - {self.opponent.value} has limited options"
                ),
                coverage=["any recovery attempt"],
                weakness=["trading with up-B"],
                kill_moves_available=kill_moves,
                guaranteed_kills=guaranteed_kills,
            ))

        return recs

    def _get_safe_option(
        self,
        scenario: EdgeguardScenario,
        kill_moves: list[KillThreshold],
    ) -> EdgeguardRecommendation:
        """Get the safest edgeguard option."""
        return EdgeguardRecommendation(
            option=EdgeguardOption.WAIT_CENTER,
            risk=EdgeguardRisk.SAFE,
            score=0.5,
            description="Reset to center stage and wait for them to land",
            coverage=["high recovery", "any approach"],
            weakness=["free recovery to ledge/stage"],
            kill_moves_available=kill_moves,
        )

    def get_recovery_summary(self) -> dict:
        """Get summary of opponent's recovery capabilities."""
        opp = self.opponent_recovery
        return {
            "character": self.opponent.value,
            "rating": opp.recovery_rating,
            "up_b_distance": opp.up_b_distance,
            "up_b_has_hitbox": opp.up_b_has_hitbox,
            "sweetspot_only": opp.up_b_sweetspot_only,
            "side_b_useful": opp.side_b_useful,
            "special_properties": {
                "wall_jump": opp.can_wall_jump,
                "tether": opp.has_tether,
                "float": opp.has_float,
                "multi_jump": opp.multiple_jumps > 1,
            },
            "vulnerability_frames": {
                "startup": opp.up_b_startup_frames,
                "endlag": opp.up_b_endlag_frames,
            },
        }

    def analyze_edgeguard_result(
        self,
        opponent_start_percent: float,
        opponent_start_y: float,
        opponent_recovered: bool,
        player_went_offstage: bool,
        frames_offstage: int,
    ) -> dict:
        """Analyze the result of an edgeguard attempt.

        Returns insights about what happened and what could be improved.
        """
        analysis = {
            "opponent_percent": opponent_start_percent,
            "recovery_height": "high" if opponent_start_y > 20 else (
                "low" if opponent_start_y < -30 else "mid"
            ),
            "player_committed": player_went_offstage,
            "opponent_recovered": opponent_recovered,
            "duration_frames": frames_offstage,
        }

        # Evaluate the outcome
        if not opponent_recovered:
            analysis["result"] = "success"
            analysis["feedback"] = "Edgeguard successful!"
        elif not player_went_offstage:
            analysis["result"] = "passive"
            analysis["feedback"] = (
                "Opponent recovered for free. Consider going offstage "
                "to contest their recovery."
            )
        else:
            analysis["result"] = "failed"
            opp = self.opponent_recovery
            if opp.up_b_has_hitbox:
                analysis["feedback"] = (
                    f"Be careful of {self.opponent.value}'s up-B hitbox. "
                    "Try timing your edgeguard to catch their startup."
                )
            else:
                analysis["feedback"] = (
                    "Try to read their recovery option and position accordingly. "
                    "Cover ledge or go deeper depending on their height."
                )

        # Add suggestions based on recovery profile
        opp = self.opponent_recovery
        if opp.up_b_sweetspot_only:
            analysis["tip"] = (
                f"{self.opponent.value} must sweetspot ledge - "
                "holding ledge is very effective."
            )
        elif opp.recovery_rating == "poor":
            analysis["tip"] = (
                f"{self.opponent.value} has weak recovery - "
                "commit to edgeguards more often."
            )
        elif opp.recovery_rating == "excellent":
            analysis["tip"] = (
                f"{self.opponent.value} has excellent recovery - "
                "focus on stage control after they recover."
            )

        return analysis


def get_recovery_profile(character: Character) -> RecoveryProfile:
    """Get recovery profile for a character."""
    return CHARACTER_RECOVERY.get(character, DEFAULT_RECOVERY)


def create_edgeguard_advisor(
    player: Character,
    opponent: Character,
    stage: Stage,
    scouting_report: MatchupScoutingReport | None = None,
) -> EdgeguardAdvisor:
    """Create an edgeguard advisor for a matchup.

    Args:
        player: Player's character
        opponent: Opponent's character
        stage: Stage
        scouting_report: Optional scouting report

    Returns:
        Configured EdgeguardAdvisor
    """
    from mra.parsing.stages import STAGE_GEOMETRY
    from mra.parsing.types import Stage as ParseStage

    # Map calculator stage to parsing stage
    stage_mapping = {
        Stage.BATTLEFIELD: ParseStage.BATTLEFIELD,
        Stage.FINAL_DESTINATION: ParseStage.FINAL_DESTINATION,
        Stage.YOSHIS_STORY: ParseStage.YOSHIS_STORY,
        Stage.DREAMLAND: ParseStage.DREAM_LAND,
        Stage.FOUNTAIN_OF_DREAMS: ParseStage.FOUNTAIN_OF_DREAMS,
        Stage.POKEMON_STADIUM: ParseStage.POKEMON_STADIUM,
    }

    parse_stage = stage_mapping.get(stage)
    geometry = STAGE_GEOMETRY.get(parse_stage) if parse_stage else None

    return EdgeguardAdvisor(
        player=player,
        opponent=opponent,
        stage=stage,
        stage_geometry=geometry,
        scouting_report=scouting_report,
    )
