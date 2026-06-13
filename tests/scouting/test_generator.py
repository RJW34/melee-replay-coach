"""Tests for ScoutingReportGenerator."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from mra.calculator.models import Character, Stage, KillPercentResult
from mra.scouting.generator import ScoutingReportGenerator, get_scouting_generator
from mra.scouting.cache import ScoutingCache
from mra.scouting.report import MatchupScoutingReport, KillThreshold


class MockCalculator:
    """Mock calculator for testing."""

    def __init__(self, available=True, kill_results=None):
        self._available = available
        self._kill_results = kill_results or {}

    def is_available(self):
        return self._available

    async def find_kill_percent(self, attacker, victim, move, stage):
        key = f"{attacker.value}_{victim.value}_{move}"
        if key in self._kill_results:
            return self._kill_results[key]
        # Default result
        return KillPercentResult(
            kill_percent_no_di=100,
            kill_percent_optimal_di=115,
            optimal_di_angle=90.0,
        )


@pytest.fixture
def mock_calculator():
    """Create a mock calculator."""
    return MockCalculator(available=True)


@pytest.fixture
def unavailable_calculator():
    """Create an unavailable calculator."""
    return MockCalculator(available=False)


@pytest.fixture
def cache(tmp_path):
    """Create a temporary cache for testing."""
    cache_path = tmp_path / "test_gen_cache.db"
    return ScoutingCache(str(cache_path))


class TestScoutingReportGenerator:
    """Tests for ScoutingReportGenerator class."""

    def test_init_with_defaults(self):
        """Test generator initializes with default calculator and cache."""
        gen = ScoutingReportGenerator()
        assert gen.calculator is not None
        assert gen.cache is not None

    def test_init_with_custom_calculator_and_cache(self, mock_calculator, cache):
        """Test generator accepts custom calculator and cache."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)
        assert gen.calculator is mock_calculator
        assert gen.cache is cache

    def test_get_kill_moves_known_character(self):
        """Test getting kill moves for a known character."""
        gen = ScoutingReportGenerator()
        moves = gen.get_kill_moves(Character.FOX)
        assert "usmash" in moves
        assert "uair" in moves
        assert "bair" in moves

    def test_get_kill_moves_unknown_character(self):
        """Test getting kill moves for an unknown character returns defaults."""
        gen = ScoutingReportGenerator()
        # Create a mock character not in the mapping
        moves = gen.get_kill_moves(Character.PEACH)  # Should have specific moves
        assert len(moves) > 0

    def test_max_kill_percent_threshold(self):
        """Test MAX_KILL_PERCENT is set appropriately."""
        assert ScoutingReportGenerator.MAX_KILL_PERCENT == 200


class TestScoutingReportGeneratorGenerate:
    """Tests for generate method."""

    @pytest.mark.asyncio
    async def test_generate_returns_report(self, mock_calculator, cache):
        """Test generate returns a MatchupScoutingReport."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        report = await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert isinstance(report, MatchupScoutingReport)
        assert report.player == Character.FOX
        assert report.opponent == Character.MARTH
        assert report.stage == Stage.BATTLEFIELD
        assert report.calculator_verified is True

    @pytest.mark.asyncio
    async def test_generate_unavailable_calculator(self, unavailable_calculator, cache):
        """Test generate with unavailable calculator returns empty report."""
        gen = ScoutingReportGenerator(calculator=unavailable_calculator, cache=cache)

        report = await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert report.calculator_verified is False
        assert len(report.kill_moves) == 0
        assert len(report.opponent_kill_moves) == 0

    @pytest.mark.asyncio
    async def test_generate_uses_cache(self, mock_calculator, cache):
        """Test generate caches the result."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        # Generate report
        await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        # Check cache was updated
        assert cache.exists(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)

    @pytest.mark.asyncio
    async def test_generate_returns_cached(self, mock_calculator, cache):
        """Test generate returns cached report if available."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        # Pre-populate cache
        cached_report = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime(2024, 1, 1),
            calculator_verified=True,
            kill_moves=[KillThreshold("cached_move", 50, 60, 90.0)],
        )
        cache.set(cached_report)

        # Generate should return cached version
        report = await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert len(report.kill_moves) == 1
        assert report.kill_moves[0].move == "cached_move"

    @pytest.mark.asyncio
    async def test_generate_force_refresh(self, mock_calculator, cache):
        """Test generate with force_refresh ignores cache."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        # Pre-populate cache
        cached_report = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime(2024, 1, 1),
            calculator_verified=True,
            kill_moves=[KillThreshold("cached_move", 50, 60, 90.0)],
        )
        cache.set(cached_report)

        # Generate with force_refresh should regenerate
        report = await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            force_refresh=True,
        )

        # Should have new data, not the cached "cached_move"
        assert not any(k.move == "cached_move" for k in report.kill_moves)

    @pytest.mark.asyncio
    async def test_generate_with_progress_callback(self, mock_calculator, cache):
        """Test generate calls progress callback."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        progress_calls = []

        def callback(current, total, desc):
            progress_calls.append((current, total, desc))

        await gen.generate(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            progress_callback=callback,
        )

        assert len(progress_calls) > 0
        # Should have calls for each move checked
        assert any("Your" in desc for _, _, desc in progress_calls)
        assert any("Their" in desc for _, _, desc in progress_calls)


class TestScoutingReportGeneratorSync:
    """Tests for synchronous wrappers."""

    def test_generate_sync(self, mock_calculator, cache):
        """Test generate_sync works."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        report = gen.generate_sync(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert isinstance(report, MatchupScoutingReport)
        assert report.player == Character.FOX

    def test_get_or_generate_sync(self, mock_calculator, cache):
        """Test get_or_generate_sync works."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        report = gen.get_or_generate_sync(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert isinstance(report, MatchupScoutingReport)

    def test_get_or_generate_sync_returns_cached(self, mock_calculator, cache):
        """Test get_or_generate_sync returns cached if available."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        # Pre-populate cache
        cached_report = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime(2024, 1, 1),
            calculator_verified=True,
            kill_moves=[KillThreshold("cached_move", 50, 60, 90.0)],
        )
        cache.set(cached_report)

        report = gen.get_or_generate_sync(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert report.kill_moves[0].move == "cached_move"


class TestScoutingReportGeneratorIsCached:
    """Tests for is_cached method."""

    def test_is_cached_false(self, mock_calculator, cache):
        """Test is_cached returns False when not cached."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)
        assert gen.is_cached(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is False

    def test_is_cached_true(self, mock_calculator, cache):
        """Test is_cached returns True after generating."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        gen.generate_sync(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
        )

        assert gen.is_cached(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is True


class TestScoutingReportGeneratorBatch:
    """Tests for batch generation."""

    @pytest.mark.asyncio
    async def test_generate_batch(self, mock_calculator, cache):
        """Test generating multiple reports."""
        gen = ScoutingReportGenerator(calculator=mock_calculator, cache=cache)

        matchups = [
            (Character.FOX, Character.MARTH, Stage.BATTLEFIELD),
            (Character.FOX, Character.FALCO, Stage.BATTLEFIELD),
            (Character.MARTH, Character.FOX, Stage.FINAL_DESTINATION),
        ]

        reports = await gen.generate_batch(matchups)

        assert len(reports) == 3
        assert all(isinstance(r, MatchupScoutingReport) for r in reports)
        assert reports[0].opponent == Character.MARTH
        assert reports[1].opponent == Character.FALCO
        assert reports[2].player == Character.MARTH


class TestModuleFunctions:
    """Tests for module-level convenience functions."""

    def test_get_scouting_generator_singleton(self):
        """Test get_scouting_generator returns same instance."""
        gen1 = get_scouting_generator()
        gen2 = get_scouting_generator()
        assert gen1 is gen2

    def test_get_scouting_generator_type(self):
        """Test get_scouting_generator returns correct type."""
        gen = get_scouting_generator()
        assert isinstance(gen, ScoutingReportGenerator)
