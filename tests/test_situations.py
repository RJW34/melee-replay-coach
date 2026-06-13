"""Tests for situation classifier."""

import pytest

from mra.analysis.frame_utils import FrameContext
from mra.analysis.situations import (
    Situation,
    SituationClassifier,
    SituationFrame,
    SituationTransition,
    classify_game_situations,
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
    action_state: int = ActionState.WAIT,
    **kwargs,
) -> PlayerState:
    """Helper to create PlayerState with defaults."""
    return PlayerState(
        position_x=x,
        position_y=y,
        percent=kwargs.get("percent", 0.0),
        stock_count=kwargs.get("stock_count", 4),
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
    player_x: float = -20.0,
    opponent_x: float = 20.0,
    player_y: float = 0.0,
    opponent_y: float = 0.0,
) -> FrameData:
    """Helper to create FrameData with defaults."""
    return FrameData(
        frame=frame,
        player=make_player_state(x=player_x, y=player_y, action_state=player_state),
        opponent=make_player_state(x=opponent_x, y=opponent_y, action_state=opponent_state),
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


class TestSituationClassifier:
    """Tests for SituationClassifier."""

    def test_neutral_default(self):
        """Test neutral is default situation."""
        classifier = SituationClassifier(BATTLEFIELD)
        frame = make_frame(0)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.NEUTRAL

    def test_player_hitstun(self):
        """Test detecting player in hitstun."""
        classifier = SituationClassifier(BATTLEFIELD)
        frame = make_frame(0, player_state=ActionState.DAMAGE_HI_1)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.DISADVANTAGE_HITSTUN

    def test_opponent_hitstun(self):
        """Test detecting opponent in hitstun."""
        classifier = SituationClassifier(BATTLEFIELD)
        frame = make_frame(0, opponent_state=ActionState.DAMAGE_HI_1)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.ADVANTAGE_COMBO

    def test_player_offstage(self):
        """Test detecting player offstage."""
        classifier = SituationClassifier(BATTLEFIELD)
        # Player far off stage
        frame = make_frame(0, player_x=-100.0, opponent_x=0.0)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.DISADVANTAGE_OFFSTAGE

    def test_opponent_offstage(self):
        """Test detecting opponent offstage."""
        classifier = SituationClassifier(BATTLEFIELD)
        # Opponent far off stage
        frame = make_frame(0, player_x=0.0, opponent_x=100.0)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.ADVANTAGE_EDGEGUARD

    def test_player_on_ledge(self):
        """Test detecting player on ledge."""
        classifier = SituationClassifier(BATTLEFIELD)
        frame = make_frame(0, player_state=ActionState.CLIFF_WAIT)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.DISADVANTAGE_LEDGE

    def test_opponent_on_ledge(self):
        """Test detecting opponent on ledge."""
        classifier = SituationClassifier(BATTLEFIELD)
        frame = make_frame(0, opponent_state=ActionState.CLIFF_WAIT)
        ctx = FrameContext(current=frame, previous=None, stage_geometry=BATTLEFIELD)

        situation = classifier.classify_frame(ctx)
        assert situation == Situation.ADVANTAGE_LEDGETRAP

    def test_classify_game(self):
        """Test classifying entire game."""
        frames = [
            make_frame(0),  # Neutral
            make_frame(1, opponent_state=ActionState.DAMAGE_HI_1),  # Advantage
            make_frame(2, opponent_state=ActionState.DAMAGE_HI_2),  # Advantage
            make_frame(3),  # Back to neutral
        ]
        game = make_game(frames)

        classifier = SituationClassifier(BATTLEFIELD)
        results = classifier.classify_game(game)

        assert len(results) == 4
        assert results[0].situation == Situation.NEUTRAL
        assert results[1].situation == Situation.ADVANTAGE_COMBO
        assert results[2].situation == Situation.ADVANTAGE_COMBO
        assert results[3].situation == Situation.NEUTRAL

    def test_get_transitions(self):
        """Test getting situation transitions."""
        frames = [
            make_frame(0),
            make_frame(1, opponent_state=ActionState.DAMAGE_HI_1),
            make_frame(2),
        ]
        game = make_game(frames)

        classifier = SituationClassifier(BATTLEFIELD)
        situations = classifier.classify_game(game)
        transitions = classifier.get_transitions(situations)

        assert len(transitions) == 2
        assert transitions[0].from_situation == Situation.NEUTRAL
        assert transitions[0].to_situation == Situation.ADVANTAGE_COMBO
        assert transitions[1].from_situation == Situation.ADVANTAGE_COMBO
        assert transitions[1].to_situation == Situation.NEUTRAL

    def test_get_situation_summary(self):
        """Test getting situation frame counts."""
        frames = [
            make_frame(0),
            make_frame(1),
            make_frame(2, opponent_state=ActionState.DAMAGE_HI_1),
        ]
        game = make_game(frames)

        classifier = SituationClassifier(BATTLEFIELD)
        situations = classifier.classify_game(game)
        summary = classifier.get_situation_summary(situations)

        assert summary[Situation.NEUTRAL] == 2
        assert summary[Situation.ADVANTAGE_COMBO] == 1


class TestClassifyGameSituations:
    """Tests for classify_game_situations convenience function."""

    def test_convenience_function(self):
        """Test convenience function works."""
        frames = [make_frame(0), make_frame(1)]
        game = make_game(frames)

        results = classify_game_situations(game)
        assert len(results) == 2
