"""Tests for ScoutingCache."""

from datetime import datetime

import pytest

from mra.calculator.models import Character, Stage
from mra.scouting.cache import ScoutingCache
from mra.scouting.report import KillThreshold, MatchupScoutingReport


@pytest.fixture
def cache(tmp_path):
    """Create a temporary cache for testing."""
    cache_path = tmp_path / "test_scouting_cache.db"
    c = ScoutingCache(str(cache_path))
    yield c
    c.close()


@pytest.fixture
def sample_report():
    """Create a sample report for testing."""
    return MatchupScoutingReport(
        player=Character.FOX,
        opponent=Character.MARTH,
        stage=Stage.BATTLEFIELD,
        generated_at=datetime(2024, 1, 15, 10, 30),
        calculator_verified=True,
        kill_moves=[
            KillThreshold("usmash", 70, 85, 90.0),
            KillThreshold("uair", 100, 115, 85.0),
        ],
        opponent_kill_moves=[
            KillThreshold("fsmash", 75, 90, 270.0),
        ],
    )


class TestScoutingCacheInitialization:
    """Tests for cache initialization."""

    def test_creates_database_file(self, tmp_path):
        """Test cache creates database file."""
        cache_path = tmp_path / "test.db"
        cache = ScoutingCache(str(cache_path))

        assert cache_path.exists()
        cache.close()

    def test_creates_table(self, tmp_path):
        """Test cache creates scouting_reports table."""
        cache_path = tmp_path / "test.db"
        cache = ScoutingCache(str(cache_path))

        # Query for table
        import sqlite3

        with sqlite3.connect(str(cache_path)) as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='scouting_reports'"
            )
            assert cursor.fetchone() is not None

        cache.close()


class TestScoutingCacheOperations:
    """Tests for cache get/set operations."""

    def test_get_returns_none_for_missing(self, cache):
        """Test get returns None when report not cached."""
        result = cache.get(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        assert result is None

    def test_set_and_get(self, cache, sample_report):
        """Test storing and retrieving a report."""
        cache.set(sample_report)
        result = cache.get(
            Character.FOX, Character.MARTH, Stage.BATTLEFIELD
        )

        assert result is not None
        assert result.player == Character.FOX
        assert result.opponent == Character.MARTH
        assert result.stage == Stage.BATTLEFIELD
        assert len(result.kill_moves) == 2

    def test_different_matchups_stored_separately(self, cache, sample_report):
        """Test different matchups are stored separately."""
        # Store Fox vs Marth
        cache.set(sample_report)

        # Store Fox vs Falco
        report2 = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[KillThreshold("usmash", 65, 80, 90.0)],
        )
        cache.set(report2)

        # Retrieve should return correct reports
        r1 = cache.get(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        r2 = cache.get(Character.FOX, Character.FALCO, Stage.BATTLEFIELD)

        assert r1.opponent == Character.MARTH
        assert r2.opponent == Character.FALCO
        assert len(r1.kill_moves) == 2
        assert len(r2.kill_moves) == 1

    def test_different_stages_stored_separately(self, cache, sample_report):
        """Test same matchup on different stages stored separately."""
        cache.set(sample_report)  # Battlefield

        report_fd = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.FINAL_DESTINATION,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[KillThreshold("usmash", 68, 82, 90.0)],
        )
        cache.set(report_fd)

        r_bf = cache.get(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        r_fd = cache.get(Character.FOX, Character.MARTH, Stage.FINAL_DESTINATION)

        assert r_bf.stage == Stage.BATTLEFIELD
        assert r_fd.stage == Stage.FINAL_DESTINATION
        assert r_bf.kill_moves[0].kill_percent_no_di == 70
        assert r_fd.kill_moves[0].kill_percent_no_di == 68

    def test_overwrites_existing(self, cache, sample_report):
        """Test that setting overwrites existing report."""
        cache.set(sample_report)

        # Update with new data
        updated_report = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[KillThreshold("usmash", 72, 87, 90.0)],  # Different values
        )
        cache.set(updated_report)

        result = cache.get(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        assert len(result.kill_moves) == 1
        assert result.kill_moves[0].kill_percent_no_di == 72


class TestScoutingCacheExists:
    """Tests for exists method."""

    def test_exists_returns_false_for_missing(self, cache):
        """Test exists returns False for missing report."""
        assert cache.exists(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is False

    def test_exists_returns_true_after_set(self, cache, sample_report):
        """Test exists returns True after storing report."""
        cache.set(sample_report)
        assert cache.exists(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is True


class TestScoutingCacheDelete:
    """Tests for delete method."""

    def test_delete_removes_report(self, cache, sample_report):
        """Test delete removes a report."""
        cache.set(sample_report)
        assert cache.exists(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is True

        deleted = cache.delete(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        assert deleted is True
        assert cache.exists(Character.FOX, Character.MARTH, Stage.BATTLEFIELD) is False

    def test_delete_returns_false_for_missing(self, cache):
        """Test delete returns False when report not found."""
        deleted = cache.delete(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
        assert deleted is False


class TestScoutingCacheListAndStats:
    """Tests for list and statistics methods."""

    def test_list_cached_empty(self, cache):
        """Test listing empty cache."""
        result = cache.list_cached()
        assert result == []

    def test_list_cached_returns_all(self, cache, sample_report):
        """Test listing all cached reports."""
        cache.set(sample_report)

        report2 = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
        )
        cache.set(report2)

        result = cache.list_cached()
        assert len(result) == 2

    def test_count_empty(self, cache):
        """Test count on empty cache."""
        assert cache.count() == 0

    def test_count_after_adds(self, cache, sample_report):
        """Test count after adding reports."""
        cache.set(sample_report)
        assert cache.count() == 1

        report2 = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
        )
        cache.set(report2)
        assert cache.count() == 2


class TestScoutingCacheClear:
    """Tests for clear method."""

    def test_clear_removes_all(self, cache, sample_report):
        """Test clear removes all reports."""
        cache.set(sample_report)

        report2 = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
        )
        cache.set(report2)

        assert cache.count() == 2
        deleted_count = cache.clear()
        assert deleted_count == 2
        assert cache.count() == 0


class TestScoutingCacheStats:
    """Tests for get_stats method."""

    def test_stats_empty(self, cache):
        """Test stats on empty cache."""
        stats = cache.get_stats()
        assert stats["total_reports"] == 0
        assert stats["unique_players"] == 0
        assert stats["unique_matchups"] == 0
        assert stats["oldest_report"] is None
        assert stats["newest_report"] is None

    def test_stats_with_data(self, cache, sample_report):
        """Test stats with cached data."""
        cache.set(sample_report)

        report2 = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
        )
        cache.set(report2)

        stats = cache.get_stats()
        assert stats["total_reports"] == 2
        assert stats["unique_players"] >= 1
        assert stats["unique_matchups"] == 2
        assert stats["oldest_report"] is not None
        assert stats["newest_report"] is not None
