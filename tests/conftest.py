"""Pytest fixtures for integration tests."""

from pathlib import Path

import pytest

from mra.parsing import parse_replay
from mra.parsing.slippi import HAS_PEPPI


# Path to test replay file in project root
TEST_REPLAY_PATH = Path(__file__).parent.parent / "test_replay.slp"


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "replay: marks tests that require a real replay file"
    )


@pytest.fixture(scope="session")
def test_replay_path() -> Path:
    """Get path to test replay file."""
    if not TEST_REPLAY_PATH.exists():
        pytest.skip(f"Test replay not found: {TEST_REPLAY_PATH}")
    return TEST_REPLAY_PATH


@pytest.fixture(scope="session")
def parsed_game(test_replay_path):
    """Parse test replay file once per session.

    This fixture is session-scoped for performance - parsing is expensive.
    """
    if not HAS_PEPPI:
        pytest.skip("peppi-py not installed")
    return parse_replay(test_replay_path)
