"""Tests for replay parsing."""

import tempfile
import os
from pathlib import Path

import pytest

from mra.parsing import parse_replay
from mra.parsing.slippi import HAS_PEPPI
from mra.parsing.types import Character, Stage


class TestParseReplay:
    """Tests for parse_replay function."""

    def test_file_not_found(self):
        """Test parsing non-existent file raises error."""
        with pytest.raises(FileNotFoundError):
            parse_replay(Path("/nonexistent/game.slp"))

    def test_invalid_extension(self):
        """Test parsing non-.slp file raises error."""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"not a replay")
            f.flush()
            with pytest.raises(ValueError, match="Expected .slp file"):
                parse_replay(Path(f.name))

    @pytest.mark.skipif(HAS_PEPPI, reason="Requires mock parser (peppi-py not installed)")
    def test_mock_parser(self):
        """Test mock parser generates valid data."""
        # Create a dummy .slp file
        with tempfile.NamedTemporaryFile(suffix=".slp", delete=False) as f:
            f.write(b"dummy content")
            f.flush()

            game = parse_replay(Path(f.name))

            # Verify structure
            assert game.metadata is not None
            assert game.metadata.player_character == Character.FOX
            assert game.metadata.opponent_character == Character.MARTH
            assert game.metadata.stage == Stage.BATTLEFIELD
            assert len(game.frames) > 0

            # Verify frames have valid data
            first_frame = game.frames[0]
            assert first_frame.player is not None
            assert first_frame.opponent is not None
            assert first_frame.stage == Stage.BATTLEFIELD

    @pytest.mark.skipif(HAS_PEPPI, reason="Requires mock parser (peppi-py not installed)")
    def test_game_duration(self):
        """Test game duration calculation."""
        with tempfile.NamedTemporaryFile(suffix=".slp", delete=False) as f:
            f.write(b"dummy content")
            f.flush()

            game = parse_replay(Path(f.name))
            assert game.duration_seconds > 0
            assert game.duration_seconds == game.metadata.duration_frames / 60.0


# Real replay tests - only run if we have peppi-py and real replays
REAL_REPLAY_DIR_ENV = os.environ.get("MRC_TEST_REPLAY_DIR")
REAL_REPLAY_DIR = Path(REAL_REPLAY_DIR_ENV) if REAL_REPLAY_DIR_ENV else None


@pytest.mark.skipif(
    not HAS_PEPPI or REAL_REPLAY_DIR is None or not REAL_REPLAY_DIR.exists(),
    reason="Requires peppi-py and MRC_TEST_REPLAY_DIR pointing at real replay files",
)
class TestRealReplayParsing:
    """Integration tests with real replay files."""

    def get_first_replay(self) -> Path:
        """Get the first replay file from the real replay directory."""
        assert REAL_REPLAY_DIR is not None
        files = sorted(REAL_REPLAY_DIR.glob("*.slp"))
        if not files:
            pytest.skip("No replay files found")
        return files[0]

    def test_parse_real_replay(self):
        """Test parsing a real replay file."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        # Verify basic structure
        assert game.metadata is not None
        assert game.metadata.replay_path == str(replay_path)
        assert len(game.frames) > 0

    def test_real_replay_has_valid_characters(self):
        """Test real replay has valid character data."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        # Character should be a valid enum member
        assert isinstance(game.metadata.player_character, Character)
        assert isinstance(game.metadata.opponent_character, Character)

    def test_real_replay_has_valid_stage(self):
        """Test real replay has valid stage data."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        assert isinstance(game.metadata.stage, Stage)

    def test_real_replay_frame_data(self):
        """Test real replay frame data is properly parsed."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        # Check first frame
        first_frame = game.frames[0]
        assert first_frame.frame == -123  # Countdown start

        # Check player state has valid data
        assert first_frame.player.stock_count == 4
        assert 0.0 <= first_frame.player.percent < 1000.0  # Reasonable percent range

        # Check positions are reasonable
        assert -500.0 < first_frame.player.position_x < 500.0
        assert -500.0 < first_frame.player.position_y < 500.0

    def test_real_replay_controller_state(self):
        """Test controller state is properly parsed."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        # Check controller state bounds
        for frame in game.frames[:100]:  # Check first 100 frames
            ctrl = frame.player.controller
            assert -1.0 <= ctrl.stick_x <= 1.0
            assert -1.0 <= ctrl.stick_y <= 1.0
            assert -1.0 <= ctrl.cstick_x <= 1.0
            assert -1.0 <= ctrl.cstick_y <= 1.0

    def test_real_replay_duration(self):
        """Test game duration calculation for real replay."""
        replay_path = self.get_first_replay()
        game = parse_replay(replay_path)

        assert game.duration_seconds > 0
        # Most games are between 30s and 8 minutes
        assert 30 < game.duration_seconds < 480
