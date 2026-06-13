"""Tests for analysis engine."""

import pytest

from mra.analysis.engine import (
    AnalysisEngine,
    AnalysisResult,
    AnalysisStats,
    GameSummary,
    LCancelStats,
    PunishStats,
    TechStats,
    analyze_game,
)
from mra.analysis.situations import Situation
from mra.parsing.action_states import ActionState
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
    action_state: int = ActionState.WAIT,
    percent: float = 0.0,
    stock_count: int = 4,
    **kwargs,
) -> PlayerState:
    """Helper to create PlayerState."""
    return PlayerState(
        position_x=x,
        position_y=y,
        percent=percent,
        stock_count=stock_count,
        action_state=action_state,
        action_frame=kwargs.get("action_frame", 0.0),
        facing_direction=kwargs.get("facing_direction", 1),
        is_grounded=kwargs.get("is_grounded", True),
        controller=ControllerState(),
    )


def make_frame(
    frame: int,
    player_state: int = ActionState.WAIT,
    opponent_state: int = ActionState.WAIT,
    player_percent: float = 0.0,
    opponent_percent: float = 0.0,
    player_stocks: int = 4,
    opponent_stocks: int = 4,
) -> FrameData:
    """Helper to create FrameData."""
    return FrameData(
        frame=frame,
        player=make_player_state(
            action_state=player_state,
            percent=player_percent,
            stock_count=player_stocks,
        ),
        opponent=make_player_state(
            x=20.0,
            action_state=opponent_state,
            percent=opponent_percent,
            stock_count=opponent_stocks,
        ),
        stage=Stage.BATTLEFIELD,
    )


def make_game(frames: list[FrameData]) -> ParsedGame:
    """Helper to create ParsedGame."""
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


class TestGameSummary:
    """Tests for GameSummary dataclass."""

    def test_create_summary(self):
        """Test creating game summary."""
        summary = GameSummary(
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            duration_frames=7200,
            duration_seconds=120.0,
            player_won=True,
            player_stocks_remaining=2,
            opponent_stocks_remaining=0,
        )
        assert summary.player_won is True
        assert summary.duration_seconds == 120.0


class TestAnalysisStats:
    """Tests for AnalysisStats dataclass."""

    def test_default_stats(self):
        """Test default stats values."""
        stats = AnalysisStats()
        assert stats.lcancel.rate == 0.0
        assert stats.tech.rate == 0.0
        assert stats.punish.total_openings == 0


class TestAnalysisResult:
    """Tests for AnalysisResult dataclass."""

    def test_get_mistakes_by_type(self):
        """Test filtering mistakes by type."""
        from mra.analysis.mistakes import MistakeEvent, MistakeType

        result = AnalysisResult(
            summary=GameSummary(
                player_character=Character.FOX,
                opponent_character=Character.MARTH,
                stage=Stage.BATTLEFIELD,
                duration_frames=100,
                duration_seconds=1.67,
                player_won=True,
                player_stocks_remaining=4,
                opponent_stocks_remaining=3,
            ),
            stats=AnalysisStats(),
            situations=[],
            situation_transitions=[],
            mistakes=[
                MistakeEvent(MistakeType.MISSED_LCANCEL, 10, 0.2, "Test 1"),
                MistakeEvent(MistakeType.MISSED_TECH, 20, 0.4, "Test 2"),
                MistakeEvent(MistakeType.MISSED_LCANCEL, 30, 0.2, "Test 3"),
            ],
            combos=[],
            combo_defense=[],
            aerials=[],
        )

        lcancel_mistakes = result.get_mistakes_by_type(MistakeType.MISSED_LCANCEL)
        assert len(lcancel_mistakes) == 2

        tech_mistakes = result.get_mistakes_by_type(MistakeType.MISSED_TECH)
        assert len(tech_mistakes) == 1

    def test_get_mistakes_by_severity(self):
        """Test filtering mistakes by severity."""
        from mra.analysis.mistakes import MistakeEvent, MistakeType

        result = AnalysisResult(
            summary=GameSummary(
                player_character=Character.FOX,
                opponent_character=Character.MARTH,
                stage=Stage.BATTLEFIELD,
                duration_frames=100,
                duration_seconds=1.67,
                player_won=True,
                player_stocks_remaining=4,
                opponent_stocks_remaining=3,
            ),
            stats=AnalysisStats(),
            situations=[],
            situation_transitions=[],
            mistakes=[
                MistakeEvent(MistakeType.MISSED_LCANCEL, 10, 0.2, "Low"),
                MistakeEvent(MistakeType.MISSED_TECH, 20, 0.5, "Medium"),
                MistakeEvent(MistakeType.NO_DI, 30, 0.8, "High"),
            ],
            combos=[],
            combo_defense=[],
            aerials=[],
        )

        high_severity = result.get_mistakes_by_severity(0.5)
        assert len(high_severity) == 2


class TestAnalysisEngine:
    """Tests for AnalysisEngine."""

    def test_analyze_simple_game(self):
        """Test analyzing a simple game."""
        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)

        engine = AnalysisEngine()
        result = engine.analyze(game)

        assert result is not None
        assert result.summary.player_character == Character.FOX
        assert result.summary.opponent_character == Character.MARTH
        assert len(result.situations) == 100

    def test_analyze_with_situations(self):
        """Test situation classification in analysis."""
        # Need at least 60 frames for analysis
        frames = [make_frame(i) for i in range(60)]
        # Add some hitstun frames in the middle
        frames[30] = make_frame(30, opponent_state=ActionState.DAMAGE_HI_1)
        frames[31] = make_frame(31, opponent_state=ActionState.DAMAGE_HI_2)
        game = make_game(frames)

        engine = AnalysisEngine()
        result = engine.analyze(game)

        # Should detect advantage situation
        advantage_frames = [
            s for s in result.situations
            if s.situation == Situation.ADVANTAGE_COMBO
        ]
        assert len(advantage_frames) >= 1

    def test_analyze_determines_winner(self):
        """Test winner determination."""
        # Need at least 60 frames for analysis
        frames = [make_frame(i, player_stocks=4, opponent_stocks=4) for i in range(60)]
        # Lose stocks at specific frames
        for i in range(30, 60):
            frames[i] = make_frame(i, player_stocks=2, opponent_stocks=4)
        game = make_game(frames)

        engine = AnalysisEngine()
        result = engine.analyze(game)

        # Player has fewer stocks, so opponent won
        assert result.summary.player_won is False
        assert result.summary.player_stocks_remaining == 2
        assert result.summary.opponent_stocks_remaining == 4


class TestAnalyzeGameFunction:
    """Tests for analyze_game convenience function."""

    def test_convenience_function(self):
        """Test the convenience function works."""
        # Need at least 60 frames for analysis
        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)

        result = analyze_game(game)

        assert result is not None
        assert isinstance(result, AnalysisResult)
