"""Tests for frame analysis utilities."""

import pytest

from mra.analysis.frame_utils import (
    AerialEvent,
    ComboSequence,
    FrameAnalyzer,
    FrameContext,
    LCancelResult,
    StateTransition,
    TechEvent,
    calculate_lcancel_rate,
)
from mra.parsing.action_states import ActionState
from mra.parsing.stages import BATTLEFIELD
from mra.parsing.types import (
    Character,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage,
)


def make_player_state(
    x: float = 0.0,
    y: float = 0.0,
    percent: float = 0.0,
    action_state: int = ActionState.WAIT,
    **kwargs,
) -> PlayerState:
    """Helper to create PlayerState with defaults."""
    return PlayerState(
        position_x=x,
        position_y=y,
        percent=percent,
        stock_count=kwargs.get("stock_count", 4),
        action_state=action_state,
        action_frame=kwargs.get("action_frame", 0.0),
        facing_direction=kwargs.get("facing_direction", 1),
        is_grounded=kwargs.get("is_grounded", True),
        controller=kwargs.get("controller", ControllerState()),
    )


def make_frame(
    frame: int,
    player_state: int = ActionState.WAIT,
    opponent_state: int = ActionState.WAIT,
    player_x: float = -20.0,
    opponent_x: float = 20.0,
) -> FrameData:
    """Helper to create FrameData with defaults."""
    return FrameData(
        frame=frame,
        player=make_player_state(x=player_x, action_state=player_state),
        opponent=make_player_state(x=opponent_x, action_state=opponent_state),
        stage=Stage.BATTLEFIELD,
    )


def make_game(frames: list[FrameData]) -> ParsedGame:
    """Helper to create ParsedGame with defaults."""
    return ParsedGame(
        metadata=GameMetadata(
            replay_path="test.slp",
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            player_port=1,
            opponent_port=2,
            duration_frames=len(frames),
        ),
        frames=frames,
    )


class TestStateTransition:
    """Tests for StateTransition dataclass."""

    def test_is_landing(self):
        """Test landing detection."""
        t = StateTransition(
            frame=100,
            from_state=ActionState.ATTACK_AIR_N,
            to_state=ActionState.LANDING_AIR_N,
            player="player",
        )
        assert t.is_landing is True

    def test_is_not_landing(self):
        """Test non-landing transition."""
        t = StateTransition(
            frame=100,
            from_state=ActionState.WAIT,
            to_state=ActionState.DASH,
            player="player",
        )
        assert t.is_landing is False

    def test_is_entering_hitstun(self):
        """Test hitstun entry detection."""
        t = StateTransition(
            frame=100,
            from_state=ActionState.WAIT,
            to_state=ActionState.DAMAGE_HI_1,
            player="player",
        )
        assert t.is_entering_hitstun is True

    def test_is_exiting_hitstun(self):
        """Test hitstun exit detection."""
        t = StateTransition(
            frame=100,
            from_state=ActionState.DAMAGE_FALL,
            to_state=ActionState.FALL,
            player="player",
        )
        assert t.is_exiting_hitstun is True


class TestAerialEvent:
    """Tests for AerialEvent dataclass."""

    def test_create_aerial_event(self):
        """Test creating an aerial event."""
        event = AerialEvent(
            aerial_state=ActionState.ATTACK_AIR_N,
            aerial_name="nair",
            start_frame=100,
            landing_frame=115,
            landing_lag_frames=7,
            was_lcanceled=True,
        )
        assert event.aerial_name == "nair"
        assert event.was_lcanceled is True


class TestLCancelResult:
    """Tests for LCancelResult dataclass."""

    def test_successful_lcancel(self):
        """Test successful L-cancel result."""
        result = LCancelResult(
            frame=100,
            aerial_name="nair",
            was_successful=True,
            expected_lag=7,
            actual_lag=7,
            extra_lag=0,
        )
        assert result.was_successful is True
        assert result.extra_lag == 0

    def test_missed_lcancel(self):
        """Test missed L-cancel result."""
        result = LCancelResult(
            frame=100,
            aerial_name="nair",
            was_successful=False,
            expected_lag=7,
            actual_lag=15,
            extra_lag=8,
        )
        assert result.was_successful is False
        assert result.extra_lag == 8


class TestCalculateLCancelRate:
    """Tests for L-cancel rate calculation."""

    def test_perfect_lcancel_rate(self):
        """Test 100% L-cancel rate."""
        results = [
            LCancelResult(100, "nair", True, 7, 7, 0),
            LCancelResult(200, "fair", True, 9, 9, 0),
            LCancelResult(300, "bair", True, 7, 7, 0),
        ]
        assert calculate_lcancel_rate(results) == 100.0

    def test_zero_lcancel_rate(self):
        """Test 0% L-cancel rate."""
        results = [
            LCancelResult(100, "nair", False, 7, 15, 8),
            LCancelResult(200, "fair", False, 9, 18, 9),
        ]
        assert calculate_lcancel_rate(results) == 0.0

    def test_partial_lcancel_rate(self):
        """Test 50% L-cancel rate."""
        results = [
            LCancelResult(100, "nair", True, 7, 7, 0),
            LCancelResult(200, "fair", False, 9, 18, 9),
        ]
        assert calculate_lcancel_rate(results) == 50.0

    def test_empty_results(self):
        """Test empty results returns 0."""
        assert calculate_lcancel_rate([]) == 0.0


class TestFrameContext:
    """Tests for FrameContext."""

    def test_player_distance(self):
        """Test player distance calculation."""
        frame = make_frame(0, player_x=-20.0, opponent_x=20.0)
        ctx = FrameContext(
            current=frame,
            previous=None,
            stage_geometry=BATTLEFIELD,
        )
        assert ctx.player_distance == 40.0

    def test_player_offstage(self):
        """Test offstage detection."""
        frame = make_frame(0, player_x=-100.0)
        ctx = FrameContext(
            current=frame,
            previous=None,
            stage_geometry=BATTLEFIELD,
        )
        assert ctx.player_offstage is True

    def test_player_onstage(self):
        """Test onstage detection."""
        frame = make_frame(0, player_x=0.0)
        ctx = FrameContext(
            current=frame,
            previous=None,
            stage_geometry=BATTLEFIELD,
        )
        assert ctx.player_offstage is False

    def test_state_changed(self):
        """Test state change detection."""
        prev = make_frame(0, player_state=ActionState.WAIT)
        curr = make_frame(1, player_state=ActionState.DASH)
        ctx = FrameContext(
            current=curr,
            previous=prev,
            stage_geometry=BATTLEFIELD,
        )
        assert ctx.player_state_changed() is True

    def test_state_not_changed(self):
        """Test no state change detection."""
        prev = make_frame(0, player_state=ActionState.WAIT)
        curr = make_frame(1, player_state=ActionState.WAIT)
        ctx = FrameContext(
            current=curr,
            previous=prev,
            stage_geometry=BATTLEFIELD,
        )
        assert ctx.player_state_changed() is False


class TestFrameAnalyzer:
    """Tests for FrameAnalyzer."""

    def test_detect_state_transition(self):
        """Test state transition detection."""
        frames = [
            make_frame(0, player_state=ActionState.WAIT),
            make_frame(1, player_state=ActionState.DASH),
            make_frame(2, player_state=ActionState.DASH),
        ]
        game = make_game(frames)

        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        player_transitions = [t for t in analyzer.transitions if t.player == "player"]
        assert len(player_transitions) == 1
        assert player_transitions[0].from_state == ActionState.WAIT
        assert player_transitions[0].to_state == ActionState.DASH

    def test_get_transitions_between(self):
        """Test filtered transition lookup."""
        frames = [
            make_frame(0, player_state=ActionState.WAIT),
            make_frame(1, player_state=ActionState.DAMAGE_HI_1),
            make_frame(2, player_state=ActionState.DAMAGE_HI_1),
        ]
        game = make_game(frames)

        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        from mra.parsing.action_states import ACTIONABLE_STATES, HITSTUN_STATES
        transitions = analyzer.get_transitions_between(
            ACTIONABLE_STATES, HITSTUN_STATES, "player"
        )
        assert len(transitions) == 1

    def test_iterate_frames(self):
        """Test frame iteration."""
        frames = [make_frame(i) for i in range(5)]
        game = make_game(frames)

        analyzer = FrameAnalyzer(game)
        frame_count = sum(1 for _ in analyzer.iterate_frames())
        assert frame_count == 5
