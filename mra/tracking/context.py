"""Situational context extraction from frame data.

Extracts the game context at each decision point for pattern detection:
- Stock/percent differential
- Stage position
- Advantage state
- Recent history (what just happened)
"""

import logging
from typing import Optional

from mra.parsing.action_states import (
    ACTIONABLE_STATES,
    HITSTUN_STATES,
    SHIELD_STATES,
    DOWN_STATES,
    LEDGE_STATES,
)
from mra.parsing.types import Character, FrameData, Stage
from mra.tracking.models import (
    AdvantageState,
    Distance,
    GamePhase,
    PercentState,
    Platform,
    PressureContext,
    SituationalContext,
    StageRegion,
)

logger = logging.getLogger(__name__)

# Stage dimensions for position categorization
# Format: (left_ledge, left_region, center, right_region, right_ledge)
STAGE_REGIONS = {
    Stage.BATTLEFIELD: (-68, -30, 0, 30, 68),
    Stage.FINAL_DESTINATION: (-85, -40, 0, 40, 85),
    Stage.YOSHIS_STORY: (-56, -25, 0, 25, 56),
    Stage.FOUNTAIN_OF_DREAMS: (-63, -28, 0, 28, 63),
    Stage.DREAM_LAND: (-77, -35, 0, 35, 77),
    Stage.POKEMON_STADIUM: (-88, -40, 0, 40, 88),
}

# Platform heights by stage
PLATFORM_HEIGHTS = {
    Stage.BATTLEFIELD: {"side": 27.2, "top": 54.4},
    Stage.YOSHIS_STORY: {"side": 23.45},  # No top plat
    Stage.FOUNTAIN_OF_DREAMS: {"side": 16.0, "top": 42.0},  # Varies
    Stage.DREAM_LAND: {"side": 30.2, "top": 51.4},
    Stage.POKEMON_STADIUM: {},  # Transformations vary
    Stage.FINAL_DESTINATION: {},  # No platforms
}


class ContextExtractor:
    """Extracts situational context from frame data."""

    def __init__(self):
        """Initialize context extractor."""
        self._last_context: Optional[SituationalContext] = None
        self._pressure_history: list[PressureContext] = []
        self._frame_history: list[FrameData] = []
        self._max_history = 120  # 2 seconds of history

    def reset(self) -> None:
        """Reset state for a new game."""
        self._last_context = None
        self._pressure_history = []
        self._frame_history = []

    def extract(
        self,
        frame: FrameData,
        stage: Stage,
    ) -> SituationalContext:
        """Extract situational context from a frame.

        Args:
            frame: Current frame data
            stage: Current stage

        Returns:
            SituationalContext for this frame
        """
        player = frame.player
        opponent = frame.opponent

        # Stock differential
        stock_diff = player.stocks - opponent.stocks

        # Percent state
        percent_diff = player.percent - opponent.percent
        if percent_diff > 20:
            percent_state = PercentState.BEHIND
        elif percent_diff < -20:
            percent_state = PercentState.AHEAD
        else:
            percent_state = PercentState.EVEN

        # Game phase
        player.stocks + opponent.stocks
        game_phase = self._determine_game_phase(
            player.stocks, opponent.stocks, frame.frame_number
        )

        # Stage region
        stage_region = self._determine_stage_region(player.position_x, stage)

        # Platform position
        platform = self._determine_platform(player.position_y, stage)

        # Distance to opponent
        distance = self._calculate_distance(
            player.position_x, player.position_y,
            opponent.position_x, opponent.position_y,
        )

        # Advantage state
        advantage = self._determine_advantage(
            player.action_state, opponent.action_state,
            player.position_x, opponent.position_x, stage
        )

        # Pressure context (what just happened)
        pressure = self._determine_pressure_context(frame)

        context = SituationalContext(
            stock_differential=stock_diff,
            percent_state=percent_state,
            game_phase=game_phase,
            stage_region=stage_region,
            platform=platform,
            opponent_distance=distance,
            advantage_state=advantage,
            pressure_context=pressure,
            opponent_character=Character(opponent.character_id) if hasattr(opponent, 'character_id') else None,
        )

        # Track history
        self._frame_history.append(frame)
        if len(self._frame_history) > self._max_history:
            self._frame_history.pop(0)

        self._last_context = context
        return context

    def _determine_game_phase(
        self,
        player_stocks: int,
        opponent_stocks: int,
        frame: int,
    ) -> GamePhase:
        """Determine the current game phase."""
        total_stocks = player_stocks + opponent_stocks

        # Early game: all stocks, or first 30 seconds
        if total_stocks >= 7 or frame < 1800:  # 30 sec at 60fps
            return GamePhase.EARLY

        # Late game: last stock or low stocks
        if player_stocks == 1 or opponent_stocks == 1:
            return GamePhase.LATE

        return GamePhase.MID

    def _determine_stage_region(
        self,
        x_pos: float,
        stage: Stage,
    ) -> StageRegion:
        """Determine horizontal stage region."""
        regions = STAGE_REGIONS.get(stage, (-70, -30, 0, 30, 70))
        left_ledge, left, center, right, right_ledge = regions

        if x_pos <= left_ledge:
            return StageRegion.LEFT_LEDGE
        elif x_pos < left:
            return StageRegion.LEFT
        elif x_pos <= right:
            return StageRegion.CENTER
        elif x_pos < right_ledge:
            return StageRegion.RIGHT
        else:
            return StageRegion.RIGHT_LEDGE

    def _determine_platform(
        self,
        y_pos: float,
        stage: Stage,
    ) -> Platform:
        """Determine vertical platform position."""
        # Check if offstage (below main stage or far to side)
        if y_pos < -10:
            return Platform.OFFSTAGE

        heights = PLATFORM_HEIGHTS.get(stage, {})

        # Check for top platform
        top_height = heights.get("top", 999)
        if y_pos >= top_height - 5:
            return Platform.TOP_PLAT

        # Check for side platforms
        side_height = heights.get("side", 999)
        if y_pos >= side_height - 5 and y_pos < top_height - 5:
            return Platform.SIDE_PLAT

        return Platform.GROUND

    def _calculate_distance(
        self,
        p1_x: float, p1_y: float,
        p2_x: float, p2_y: float,
    ) -> Distance:
        """Calculate distance category between two positions."""
        dx = abs(p1_x - p2_x)
        dy = abs(p1_y - p2_y)

        # Simple euclidean approximation
        dist = (dx ** 2 + dy ** 2) ** 0.5

        if dist <= 15:  # Grab range
            return Distance.CLOSE
        elif dist <= 45:  # Dash dance / poke range
            return Distance.MID
        else:
            return Distance.FAR

    def _determine_advantage(
        self,
        player_state: int,
        opponent_state: int,
        player_x: float,
        opponent_x: float,
        stage: Stage,
    ) -> AdvantageState:
        """Determine current advantage state."""
        # Check if player is in disadvantage
        if player_state in HITSTUN_STATES:
            return AdvantageState.DISADVANTAGE
        if player_state in DOWN_STATES:
            return AdvantageState.DISADVANTAGE

        # Check if player has advantage
        if opponent_state in HITSTUN_STATES:
            return AdvantageState.ADVANTAGE
        if opponent_state in DOWN_STATES:
            return AdvantageState.ADVANTAGE
        if opponent_state in LEDGE_STATES:
            return AdvantageState.ADVANTAGE

        # Check offstage situations
        stage_width = STAGE_REGIONS.get(stage, (-70, -30, 0, 30, 70))[-1]
        opponent_offstage = abs(opponent_x) > stage_width * 1.1

        if opponent_offstage:
            return AdvantageState.ADVANTAGE

        player_offstage = abs(player_x) > stage_width * 1.1
        if player_offstage:
            return AdvantageState.DISADVANTAGE

        return AdvantageState.NEUTRAL

    def _determine_pressure_context(
        self,
        frame: FrameData,
    ) -> PressureContext:
        """Determine what just happened before this moment."""
        if not self._frame_history:
            return PressureContext.NONE

        player = frame.player

        # Look back to find recent events
        for prev_frame in reversed(self._frame_history[-30:]):  # Last 0.5 sec
            prev_player = prev_frame.player

            # After hitstun
            if prev_player.action_state in HITSTUN_STATES:
                if player.action_state in ACTIONABLE_STATES:
                    return PressureContext.AFTER_HITSTUN

            # After knockdown
            if prev_player.action_state in DOWN_STATES:
                if player.action_state in ACTIONABLE_STATES:
                    return PressureContext.AFTER_KNOCKDOWN

            # After shieldstun
            if prev_player.action_state in SHIELD_STATES:
                if player.action_state in ACTIONABLE_STATES:
                    return PressureContext.AFTER_SHIELD_PRESSURE

            # After ledge
            if prev_player.action_state in LEDGE_STATES:
                if player.action_state in ACTIONABLE_STATES:
                    return PressureContext.AFTER_LEDGE

        # Check for stock changes (would need to compare previous stocks)
        if len(self._frame_history) >= 2:
            prev = self._frame_history[-2]
            if prev.player.stocks > frame.player.stocks:
                return PressureContext.AFTER_LOST_STOCK
            if prev.opponent.stocks > frame.opponent.stocks:
                return PressureContext.AFTER_TOOK_STOCK

        return PressureContext.NONE

    def get_decision_points(
        self,
        frames: list[FrameData],
        stage: Stage,
    ) -> list[tuple[int, SituationalContext]]:
        """Extract decision points from a sequence of frames.

        A decision point is when the player transitions from
        a non-actionable state to an actionable state.

        Args:
            frames: List of frame data
            stage: Current stage

        Returns:
            List of (frame_number, context) tuples for decision points
        """
        self.reset()
        decision_points: list[tuple[int, SituationalContext]] = []

        prev_actionable = False

        for frame in frames:
            player_state = frame.player.action_state

            is_actionable = player_state in ACTIONABLE_STATES

            # Transition to actionable = decision point
            if is_actionable and not prev_actionable:
                context = self.extract(frame, stage)
                decision_points.append((frame.frame_number, context))
            else:
                # Still track context for history
                self.extract(frame, stage)

            prev_actionable = is_actionable

        logger.debug(f"Found {len(decision_points)} decision points in {len(frames)} frames")
        return decision_points


# Module-level convenience
_default_extractor: Optional[ContextExtractor] = None


def get_extractor() -> ContextExtractor:
    """Get the default context extractor."""
    global _default_extractor
    if _default_extractor is None:
        _default_extractor = ContextExtractor()
    return _default_extractor


def extract_context(frame: FrameData, stage: Stage) -> SituationalContext:
    """Extract context from a frame using the default extractor."""
    return get_extractor().extract(frame, stage)
