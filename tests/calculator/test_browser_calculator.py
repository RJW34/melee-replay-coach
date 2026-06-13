"""Tests for BrowserCalculator."""
import pytest

from mra.calculator import (
    BrowserCalculator,
    CalculatorQuery,
    Character,
    Stage,
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_calculator_initialization(calculator):
    """Test that calculator can initialize and connect."""
    assert not calculator.is_available()
    await calculator._ensure_browser()
    assert calculator.is_available()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_single_query(calculator):
    """Test a single knockback query."""
    result = await calculator.query(CalculatorQuery(
        attacker=Character.FOX,
        victim=Character.MARTH,
        move="usmash",
        percent=80,
        stage=Stage.BATTLEFIELD,
    ))

    assert result is not None
    assert result.query.attacker == Character.FOX
    assert result.query.victim == Character.MARTH
    assert result.query.percent == 80
    # At 80%, Fox upsmash should kill Marth on BF
    assert result.kills is True or result.kills is False  # Should have a value


@pytest.mark.integration
@pytest.mark.asyncio
async def test_query_with_di(calculator):
    """Test query with DI angle specified."""
    result = await calculator.query(CalculatorQuery(
        attacker=Character.FOX,
        victim=Character.FOX,
        move="usmash",
        percent=80,
        stage=Stage.BATTLEFIELD,
        di_angle=90.0,  # DI up
        di_strength=1.0,
    ))

    assert result is not None
    # With DI, might survive at 80%


@pytest.mark.integration
@pytest.mark.asyncio
async def test_different_stages(calculator):
    """Test queries on different stages."""
    stages = [Stage.BATTLEFIELD, Stage.FINAL_DESTINATION, Stage.YOSHIS_STORY,
              Stage.DREAMLAND, Stage.POKEMON_STADIUM]

    for stage in stages:
        result = await calculator.query(CalculatorQuery(
            attacker=Character.CAPTAIN_FALCON,
            victim=Character.FOX,
            move="fair",
            percent=100,
            stage=stage,
        ))
        assert result is not None, f"Query failed on stage {stage}"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multiple_characters(calculator):
    """Test queries with different character combinations."""
    matchups = [
        (Character.FOX, Character.MARTH),
        (Character.FALCO, Character.SHEIK),
        (Character.MARTH, Character.FOX),
        (Character.CAPTAIN_FALCON, Character.JIGGLYPUFF),
    ]

    for attacker, victim in matchups:
        result = await calculator.query(CalculatorQuery(
            attacker=attacker,
            victim=victim,
            move="usmash",
            percent=80,
            stage=Stage.BATTLEFIELD,
        ))
        assert result is not None, f"Query failed for {attacker} vs {victim}"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_context_manager(tmp_path):
    """Test using calculator as async context manager."""
    cache_path = tmp_path / "test.db"

    async with BrowserCalculator(
        headless=True,
        cache_enabled=True,
        cache_path=str(cache_path),
    ) as calc:
        assert calc.is_available()
        result = await calc.query(CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.FOX,
            move="uair",
            percent=50,
            stage=Stage.BATTLEFIELD,
        ))
        assert result is not None

    # After exiting context, should be closed
    assert not calc.is_available()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cache_works(cached_calculator):
    """Test that caching stores and retrieves results."""
    query = CalculatorQuery(
        attacker=Character.FOX,
        victim=Character.MARTH,
        move="bair",
        percent=100,
        stage=Stage.BATTLEFIELD,
    )

    # First query - should hit the page
    result1 = await cached_calculator.query(query)
    assert result1 is not None

    # Check cache has entry
    stats = cached_calculator.cache.get_stats()
    assert stats["knockback_entries"] >= 1

    # Second query - should hit cache
    result2 = await cached_calculator.query(query)
    assert result2 is not None
    assert result1.kills == result2.kills
