"""Tests for parsing types."""

import pytest

from mra.parsing.types import (
    Character,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage,
)


class TestControllerState:
    """Tests for ControllerState model."""

    def test_default_values(self):
        """Test default controller state."""
        state = ControllerState()
        assert state.stick_x == 0.0
        assert state.stick_y == 0.0
        assert state.button_a is False

    def test_stick_bounds(self):
        """Test stick values are bounded."""
        state = ControllerState(stick_x=0.5, stick_y=-0.5)
        assert state.stick_x == 0.5
        assert state.stick_y == -0.5

    def test_invalid_stick_value(self):
        """Test that invalid stick values raise error."""
        with pytest.raises(ValueError):
            ControllerState(stick_x=2.0)


class TestPlayerState:
    """Tests for PlayerState model."""

    def test_create_player_state(self):
        """Test creating a valid player state."""
        state = PlayerState(
            position_x=0.0,
            position_y=10.0,
            percent=50.0,
            stock_count=3,
            action_state=14,
            action_frame=5.0,
            facing_direction=1,
        )
        assert state.percent == 50.0
        assert state.stock_count == 3

    def test_is_offstage(self):
        """Test offstage detection."""
        # On stage
        state = PlayerState(
            position_x=0.0,
            position_y=10.0,
            percent=0.0,
            stock_count=4,
            action_state=14,
            action_frame=0.0,
            facing_direction=1,
        )
        assert state.is_offstage is False

        # Offstage (far right)
        state2 = PlayerState(
            position_x=100.0,
            position_y=10.0,
            percent=0.0,
            stock_count=4,
            action_state=14,
            action_frame=0.0,
            facing_direction=1,
        )
        assert state2.is_offstage is True

        # Offstage (below stage)
        state3 = PlayerState(
            position_x=0.0,
            position_y=-50.0,
            percent=0.0,
            stock_count=4,
            action_state=14,
            action_frame=0.0,
            facing_direction=1,
        )
        assert state3.is_offstage is True


class TestFrameData:
    """Tests for FrameData model."""

    def test_create_frame(self):
        """Test creating frame data."""
        player = PlayerState(
            position_x=0.0,
            position_y=0.0,
            percent=0.0,
            stock_count=4,
            action_state=14,
            action_frame=0.0,
            facing_direction=1,
        )
        opponent = PlayerState(
            position_x=20.0,
            position_y=0.0,
            percent=30.0,
            stock_count=4,
            action_state=14,
            action_frame=0.0,
            facing_direction=-1,
        )
        frame = FrameData(
            frame=100,
            player=player,
            opponent=opponent,
            stage=Stage.BATTLEFIELD,
        )
        assert frame.frame == 100
        assert frame.stage == Stage.BATTLEFIELD


class TestParsedGame:
    """Tests for ParsedGame model."""

    def test_to_timestamp(self):
        """Test frame to timestamp conversion."""
        player = PlayerState(
            position_x=0.0, position_y=0.0, percent=0.0, stock_count=4,
            action_state=14, action_frame=0.0, facing_direction=1,
        )
        metadata = GameMetadata(
            replay_path="test.slp",
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            player_port=1,
            opponent_port=2,
            duration_frames=3600,
        )
        game = ParsedGame(
            metadata=metadata,
            frames=[FrameData(frame=0, player=player, opponent=player, stage=Stage.BATTLEFIELD)],
        )

        assert game.to_timestamp(0) == "0:00.00"
        assert game.to_timestamp(60) == "0:01.00"
        assert game.to_timestamp(3600) == "1:00.00"
        assert game.to_timestamp(-1) == "countdown"

    def test_duration_seconds(self):
        """Test duration calculation."""
        player = PlayerState(
            position_x=0.0, position_y=0.0, percent=0.0, stock_count=4,
            action_state=14, action_frame=0.0, facing_direction=1,
        )
        metadata = GameMetadata(
            replay_path="test.slp",
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            player_port=1,
            opponent_port=2,
            duration_frames=3600,
        )
        game = ParsedGame(metadata=metadata, frames=[])

        assert game.duration_seconds == 60.0


class TestEnums:
    """Tests for enums."""

    def test_character_values(self):
        """Test character enum values."""
        assert Character.FOX == 2
        assert Character.MARTH == 9
        assert Character.FALCO == 20

    def test_stage_values(self):
        """Test stage enum values."""
        assert Stage.BATTLEFIELD == 31
        assert Stage.FINAL_DESTINATION == 32
        assert Stage.YOSHIS_STORY == 8
