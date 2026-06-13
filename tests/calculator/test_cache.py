"""Tests for CalculatorCache."""
import pytest

from mra.calculator.cache import CalculatorCache


@pytest.fixture
def cache(tmp_path):
    """Create a temporary cache for testing."""
    cache_path = tmp_path / "test_cache.db"
    c = CalculatorCache(str(cache_path))
    yield c
    c.close()


def test_cache_initialization(tmp_path):
    """Test cache creates database and tables."""
    cache_path = tmp_path / "test.db"
    cache = CalculatorCache(str(cache_path))

    assert cache_path.exists()

    # Check tables exist
    tables = cache.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = [t[0] for t in tables]

    assert "knockback_cache" in table_names
    assert "kill_percent_cache" in table_names

    cache.close()


def test_knockback_cache_miss(cache):
    """Test cache returns None for missing entry."""
    result = cache.get_knockback(
        "fox", "marth", "usmash", 80, "bf", None, 1.0
    )
    assert result is None


def test_knockback_cache_hit(cache):
    """Test cache stores and retrieves knockback data."""
    test_result = {
        "kills": True,
        "kill_direction": "top",
        "knockback_units": 150.5,
        "launch_angle": 85.0,
        "hitstun_frames": 30,
        "damage": 18.0,
    }

    # Store
    cache.set_knockback(
        "fox", "marth", "usmash", 80, "bf", None, 1.0, test_result
    )

    # Retrieve
    result = cache.get_knockback(
        "fox", "marth", "usmash", 80, "bf", None, 1.0
    )

    assert result is not None
    assert result["kills"] == True
    assert result["kill_direction"] == "top"
    assert result["knockback_units"] == 150.5


def test_knockback_cache_different_params(cache):
    """Test cache distinguishes different query parameters."""
    result1 = {"kills": True}
    result2 = {"kills": False}

    # Store at different percents
    cache.set_knockback("fox", "marth", "usmash", 80, "bf", None, 1.0, result1)
    cache.set_knockback("fox", "marth", "usmash", 50, "bf", None, 1.0, result2)

    # Retrieve should get correct one
    r1 = cache.get_knockback("fox", "marth", "usmash", 80, "bf", None, 1.0)
    r2 = cache.get_knockback("fox", "marth", "usmash", 50, "bf", None, 1.0)

    assert r1["kills"] == True
    assert r2["kills"] == False


def test_kill_percent_cache(cache):
    """Test kill percent caching."""
    # Store
    cache.set_kill_percent(
        "fox", "marth", "usmash", "bf",
        kill_no_di=70,
        kill_optimal_di=85,
        optimal_di_angle=90.0,
    )

    # Retrieve
    result = cache.get_kill_percent("fox", "marth", "usmash", "bf")

    assert result is not None
    assert result["kill_percent_no_di"] == 70
    assert result["kill_percent_optimal_di"] == 85
    assert result["optimal_di_angle"] == 90.0


def test_kill_percent_cache_miss(cache):
    """Test cache returns None for missing kill percent."""
    result = cache.get_kill_percent("fox", "marth", "usmash", "fd")
    assert result is None


def test_cache_clear(cache):
    """Test clearing all cache data."""
    # Add some data
    cache.set_knockback("fox", "fox", "bair", 100, "bf", None, 1.0, {"kills": True})
    cache.set_kill_percent("fox", "fox", "bair", "bf", 80, 95, 45.0)

    # Verify data exists
    stats = cache.get_stats()
    assert stats["knockback_entries"] > 0
    assert stats["kill_percent_entries"] > 0

    # Clear
    cache.clear()

    # Verify empty
    stats = cache.get_stats()
    assert stats["knockback_entries"] == 0
    assert stats["kill_percent_entries"] == 0


def test_cache_stats(cache):
    """Test cache statistics."""
    stats = cache.get_stats()
    assert "knockback_entries" in stats
    assert "kill_percent_entries" in stats
    assert stats["knockback_entries"] == 0
    assert stats["kill_percent_entries"] == 0


def test_cache_overwrite(cache):
    """Test that cache overwrites existing entries."""
    # Initial value
    cache.set_knockback("fox", "fox", "bair", 100, "bf", None, 1.0, {"kills": False})

    # Overwrite
    cache.set_knockback("fox", "fox", "bair", 100, "bf", None, 1.0, {"kills": True})

    # Should get new value
    result = cache.get_knockback("fox", "fox", "bair", 100, "bf", None, 1.0)
    assert result["kills"] == True

    # Should still be only one entry
    stats = cache.get_stats()
    assert stats["knockback_entries"] == 1


def test_cache_di_angle_handling(cache):
    """Test that DI angle is properly handled in cache keys."""
    # Different DI angles should be cached separately
    cache.set_knockback("fox", "fox", "bair", 100, "bf", 0.0, 1.0, {"kills": True})
    cache.set_knockback("fox", "fox", "bair", 100, "bf", 90.0, 1.0, {"kills": False})
    cache.set_knockback("fox", "fox", "bair", 100, "bf", None, 1.0, {"kills": True})

    r1 = cache.get_knockback("fox", "fox", "bair", 100, "bf", 0.0, 1.0)
    r2 = cache.get_knockback("fox", "fox", "bair", 100, "bf", 90.0, 1.0)
    r3 = cache.get_knockback("fox", "fox", "bair", 100, "bf", None, 1.0)

    assert r1["kills"] == True
    assert r2["kills"] == False
    assert r3["kills"] == True
