"""Situation classifier for labeling game states.

The situation classifier assigns a situation label to each frame based on
the game state. Situations are defined in the knowledge base taxonomy and
include states like:
- neutral: Neither player has clear advantage
- advantage_combo: Player has opponent in combo
- advantage_edgeguard: Opponent is offstage
- disadvantage_hitstun: Player is in hitstun
- etc.

The classifier evaluates rules in priority order (higher priority first)
and returns the first matching situation.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional

from mra.analysis.frame_utils import FrameContext
from mra.parsing.action_states import (
    LEDGE_STATES,
    is_in_hitstun,
)
from mra.parsing.stages import StageGeometry
from mra.parsing.types import FrameData, ParsedGame


class Situation(str, Enum):
    """Game situation types."""

    NEUTRAL = "neutral"
    ADVANTAGE_COMBO = "advantage_combo"
    ADVANTAGE_EDGEGUARD = "advantage_edgeguard"
    ADVANTAGE_LEDGETRAP = "advantage_ledgetrap"
    ADVANTAGE_TECH_CHASE = "advantage_tech_chase"
    DISADVANTAGE_HITSTUN = "disadvantage_hitstun"
    DISADVANTAGE_OFFSTAGE = "disadvantage_offstage"
    DISADVANTAGE_LEDGE = "disadvantage_ledge"
    DISADVANTAGE_TECH = "disadvantage_tech"
    UNKNOWN = "unknown"


@dataclass
class SituationRule:
    """A rule for detecting a specific situation."""

    situation: Situation
    priority: int
    description: str
    check: Callable[[FrameContext], bool]


@dataclass
class SituationFrame:
    """Situation classification for a single frame."""

    frame: int
    situation: Situation
    player_percent: float
    opponent_percent: float
    player_stocks: int
    opponent_stocks: int


@dataclass
class SituationTransition:
    """A transition between situations."""

    frame: int
    from_situation: Situation
    to_situation: Situation


class SituationClassifier:
    """Classifies game frames into situations.

    The classifier uses a priority-ordered list of rules. Each rule is
    evaluated in order, and the first matching rule determines the situation.
    """

    def __init__(self, stage_geometry: Optional[StageGeometry] = None):
        """Initialize classifier with optional stage geometry.

        If no stage geometry is provided, uses default approximations.
        """
        self.stage_geometry = stage_geometry
        self.rules = self._build_rules()

    def _build_rules(self) -> list[SituationRule]:
        """Build the situation detection rules in priority order."""
        rules = [
            # Disadvantage states (check first - player's state is more important)
            SituationRule(
                situation=Situation.DISADVANTAGE_HITSTUN,
                priority=20,
                description="Player is in hitstun/combo",
                check=self._check_player_hitstun,
            ),
            SituationRule(
                situation=Situation.DISADVANTAGE_OFFSTAGE,
                priority=18,
                description="Player is offstage",
                check=self._check_player_offstage,
            ),
            SituationRule(
                situation=Situation.DISADVANTAGE_LEDGE,
                priority=15,
                description="Player is on ledge",
                check=self._check_player_on_ledge,
            ),
            SituationRule(
                situation=Situation.DISADVANTAGE_TECH,
                priority=12,
                description="Player missed tech / is in knockdown",
                check=self._check_player_knockdown,
            ),

            # Advantage states
            SituationRule(
                situation=Situation.ADVANTAGE_COMBO,
                priority=20,
                description="Opponent is in hitstun (combo)",
                check=self._check_opponent_hitstun,
            ),
            SituationRule(
                situation=Situation.ADVANTAGE_EDGEGUARD,
                priority=18,
                description="Opponent is offstage",
                check=self._check_opponent_offstage,
            ),
            SituationRule(
                situation=Situation.ADVANTAGE_LEDGETRAP,
                priority=15,
                description="Opponent is on ledge",
                check=self._check_opponent_on_ledge,
            ),
            SituationRule(
                situation=Situation.ADVANTAGE_TECH_CHASE,
                priority=12,
                description="Opponent missed tech / is in knockdown",
                check=self._check_opponent_knockdown,
            ),

            # Neutral (lowest priority - fallback)
            SituationRule(
                situation=Situation.NEUTRAL,
                priority=0,
                description="Neither player has clear advantage",
                check=lambda ctx: True,  # Always matches as fallback
            ),
        ]

        # Sort by priority (highest first)
        return sorted(rules, key=lambda r: r.priority, reverse=True)

    def _check_player_hitstun(self, ctx: FrameContext) -> bool:
        """Check if player is in hitstun."""
        return is_in_hitstun(ctx.player.action_state)

    def _check_player_offstage(self, ctx: FrameContext) -> bool:
        """Check if player is offstage and opponent is onstage."""
        player_offstage = ctx.player_offstage if self.stage_geometry else ctx.player.is_offstage
        opponent_offstage = ctx.opponent_offstage if self.stage_geometry else ctx.opponent.is_offstage
        return player_offstage and not opponent_offstage

    def _check_player_on_ledge(self, ctx: FrameContext) -> bool:
        """Check if player is hanging on ledge."""
        return ctx.player.action_state in LEDGE_STATES

    def _check_player_knockdown(self, ctx: FrameContext) -> bool:
        """Check if player is in knockdown state (missed tech / lying down)."""
        from mra.parsing.action_states import LYING_DOWN_STATES
        return ctx.player.action_state in LYING_DOWN_STATES

    def _check_opponent_hitstun(self, ctx: FrameContext) -> bool:
        """Check if opponent is in hitstun."""
        return is_in_hitstun(ctx.opponent.action_state)

    def _check_opponent_offstage(self, ctx: FrameContext) -> bool:
        """Check if opponent is offstage and player is onstage."""
        player_offstage = ctx.player_offstage if self.stage_geometry else ctx.player.is_offstage
        opponent_offstage = ctx.opponent_offstage if self.stage_geometry else ctx.opponent.is_offstage
        return opponent_offstage and not player_offstage

    def _check_opponent_on_ledge(self, ctx: FrameContext) -> bool:
        """Check if opponent is hanging on ledge."""
        return ctx.opponent.action_state in LEDGE_STATES

    def _check_opponent_knockdown(self, ctx: FrameContext) -> bool:
        """Check if opponent is in knockdown state."""
        from mra.parsing.action_states import LYING_DOWN_STATES
        return ctx.opponent.action_state in LYING_DOWN_STATES

    def classify_frame(self, ctx: FrameContext) -> Situation:
        """Classify a single frame into a situation.

        Args:
            ctx: Frame context with current and previous frame data

        Returns:
            The detected situation
        """
        for rule in self.rules:
            if rule.check(ctx):
                return rule.situation

        return Situation.NEUTRAL

    def classify_game(self, game: ParsedGame) -> list[SituationFrame]:
        """Classify all frames in a game.

        Args:
            game: Parsed game data

        Returns:
            List of situation classifications for each frame
        """
        from mra.parsing.stages import STAGE_GEOMETRY

        # Get stage geometry if not set
        if self.stage_geometry is None:
            self.stage_geometry = STAGE_GEOMETRY.get(game.metadata.stage)

        results: list[SituationFrame] = []
        prev_frame: Optional[FrameData] = None

        for frame in game.frames:
            ctx = FrameContext(
                current=frame,
                previous=prev_frame,
                stage_geometry=self.stage_geometry,
            )

            situation = self.classify_frame(ctx)

            results.append(SituationFrame(
                frame=frame.frame,
                situation=situation,
                player_percent=frame.player.percent,
                opponent_percent=frame.opponent.percent,
                player_stocks=frame.player.stock_count,
                opponent_stocks=frame.opponent.stock_count,
            ))

            prev_frame = frame

        return results

    def get_transitions(
        self,
        situation_frames: list[SituationFrame],
    ) -> list[SituationTransition]:
        """Get all situation transitions from classified frames.

        Args:
            situation_frames: Classified frames from classify_game

        Returns:
            List of transitions between situations
        """
        transitions: list[SituationTransition] = []

        for i in range(1, len(situation_frames)):
            prev = situation_frames[i - 1]
            curr = situation_frames[i]

            if prev.situation != curr.situation:
                transitions.append(SituationTransition(
                    frame=curr.frame,
                    from_situation=prev.situation,
                    to_situation=curr.situation,
                ))

        return transitions

    def get_situation_summary(
        self,
        situation_frames: list[SituationFrame],
    ) -> dict[Situation, int]:
        """Get count of frames spent in each situation.

        Args:
            situation_frames: Classified frames from classify_game

        Returns:
            Dict mapping situation to frame count
        """
        summary: dict[Situation, int] = {}

        for sf in situation_frames:
            summary[sf.situation] = summary.get(sf.situation, 0) + 1

        return summary

    def get_situation_percentages(
        self,
        situation_frames: list[SituationFrame],
    ) -> dict[Situation, float]:
        """Get percentage of time spent in each situation.

        Args:
            situation_frames: Classified frames from classify_game

        Returns:
            Dict mapping situation to percentage (0-100)
        """
        summary = self.get_situation_summary(situation_frames)
        total = len(situation_frames)

        if total == 0:
            return {}

        return {
            situation: (count / total) * 100
            for situation, count in summary.items()
        }


def classify_game_situations(game: ParsedGame) -> list[SituationFrame]:
    """Convenience function to classify all frames in a game.

    Args:
        game: Parsed game data

    Returns:
        List of situation classifications
    """
    classifier = SituationClassifier()
    return classifier.classify_game(game)
