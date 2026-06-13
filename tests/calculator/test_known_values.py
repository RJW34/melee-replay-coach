"""Validation tests against known kill percents.

These tests verify the calculator produces results within expected ranges
based on community-documented kill percents.
"""
import pytest

from mra.calculator import (
    BrowserCalculator,
    CalculatorQuery,
    Character,
    Stage,
)


# Known kill percent ranges (with tolerance)
# Format: (attacker, victim, move, stage, expected_min, expected_max)
KNOWN_KILL_PERCENTS = [
    # Fox up-smash
    (Character.FOX, Character.MARTH, "usmash", Stage.BATTLEFIELD, 65, 80),
    (Character.FOX, Character.FOX, "usmash", Stage.BATTLEFIELD, 70, 85),
    (Character.FOX, Character.JIGGLYPUFF, "usmash", Stage.BATTLEFIELD, 50, 65),

    # Marth forward smash (tipper)
    (Character.MARTH, Character.FOX, "fsmash", Stage.FINAL_DESTINATION, 70, 90),

    # Falcon knee
    (Character.CAPTAIN_FALCON, Character.FOX, "fair", Stage.FINAL_DESTINATION, 75, 95),
]


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "attacker,victim,move,stage,expected_min,expected_max",
    KNOWN_KILL_PERCENTS,
    ids=[f"{a.value}_vs_{v.value}_{m}_{s.value}" for a, v, m, s, _, _ in KNOWN_KILL_PERCENTS],
)
async def test_known_kill_percent(
    attacker, victim, move, stage, expected_min, expected_max
):
    """Test that kill percent is within expected range."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        result = await calc.find_kill_percent(
            attacker=attacker,
            victim=victim,
            move=move,
            stage=stage,
        )

        assert result is not None, f"Failed to find kill percent for {attacker} {move}"
        assert result.kill_percent_no_di is not None

        # Allow ±10% tolerance from expected range
        tolerance = 10
        assert (expected_min - tolerance) <= result.kill_percent_no_di <= (expected_max + tolerance), (
            f"Kill percent {result.kill_percent_no_di}% outside expected range "
            f"[{expected_min}, {expected_max}] for {attacker} {move} vs {victim} on {stage}"
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_fox_upsmash_kills_marth():
    """Specific test for Fox up-smash vs Marth - well documented scenario."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        result = await calc.find_kill_percent(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="usmash",
            stage=Stage.BATTLEFIELD,
        )

        assert result is not None
        # Fox upsmash should kill Marth around 68-75% on BF
        assert 60 <= result.kill_percent_no_di <= 85, (
            f"Fox upsmash kill percent {result.kill_percent_no_di}% "
            "is outside expected range [60, 85]"
        )

        # With optimal DI, should survive longer
        if result.kill_percent_optimal_di is not None:
            assert result.kill_percent_optimal_di >= result.kill_percent_no_di


@pytest.mark.integration
@pytest.mark.asyncio
async def test_optimal_di_increases_survival():
    """Test that optimal DI always increases survival percent."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        result = await calc.find_kill_percent(
            attacker=Character.FOX,
            victim=Character.FOX,
            move="usmash",
            stage=Stage.BATTLEFIELD,
        )

        assert result is not None
        if result.kill_percent_optimal_di is not None:
            assert result.kill_percent_optimal_di >= result.kill_percent_no_di, (
                "Optimal DI should increase survival percent"
            )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_stage_affects_kill_percent():
    """Test that different stages produce different kill percents."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        kill_percents = {}

        for stage in [Stage.BATTLEFIELD, Stage.FINAL_DESTINATION,
                      Stage.YOSHIS_STORY, Stage.DREAMLAND]:
            result = await calc.find_kill_percent(
                attacker=Character.CAPTAIN_FALCON,
                victim=Character.FOX,
                move="fair",
                stage=stage,
            )

            if result:
                kill_percents[stage] = result.kill_percent_no_di

        # Should have results for all stages
        assert len(kill_percents) >= 3, "Should get results for most stages"

        # Different stages should have different kill percents
        # (Yoshi's Story has lower ceiling, Dreamland has higher)
        unique_percents = set(kill_percents.values())
        assert len(unique_percents) >= 2, (
            "Different stages should have different kill percents"
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_kill_moves():
    """Test getting list of kill moves at a given percent."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        # At 150%, Fox should have several kill moves
        kill_moves = await calc.get_kill_moves(
            attacker=Character.FOX,
            victim=Character.FOX,
            percent=150,
            stage=Stage.BATTLEFIELD,
        )

        assert len(kill_moves) > 0, "Fox should have kill moves at 150%"

        # Up-smash should definitely kill at 150%
        has_usmash = any("smash" in m.lower() or "usmash" in m for m in kill_moves)
        assert has_usmash, "Up-smash should be a kill move at 150%"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_compare_di():
    """Test DI comparison functionality."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="usmash",
            percent=80,
            stage=Stage.BATTLEFIELD,
        )

        comparison = await calc.compare_di(query, actual_di_angle=45.0)

        assert comparison is not None
        assert comparison.di_grade in ["A", "B", "C", "D", "F"]
        assert 0 <= comparison.optimal_di_angle <= 360
