"""Tests for calculator interface and stub implementation."""
import pytest
from mra.calculator import (
    get_calculator,
    CalculatorInterface,
    StubCalculator,
    CalculatorQuery,
    Character,
    Stage,
)


class TestStubCalculator:
    """Test that StubCalculator behaves correctly."""

    def test_is_not_available(self):
        calc = StubCalculator()
        assert calc.is_available() is False

    @pytest.mark.asyncio
    async def test_query_returns_none(self):
        calc = StubCalculator()
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=80,
        )
        result = await calc.query(query)
        assert result is None

    @pytest.mark.asyncio
    async def test_find_kill_percent_returns_none(self):
        calc = StubCalculator()
        result = await calc.find_kill_percent(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            stage=Stage.BATTLEFIELD,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_get_optimal_di_returns_none(self):
        calc = StubCalculator()
        result = await calc.get_optimal_di(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=80,
            stage=Stage.BATTLEFIELD,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_compare_di_returns_none(self):
        calc = StubCalculator()
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=80,
        )
        result = await calc.compare_di(query, 90.0)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_kill_moves_returns_empty(self):
        calc = StubCalculator()
        result = await calc.get_kill_moves(
            attacker=Character.FOX,
            victim=Character.MARTH,
            percent=100,
            stage=Stage.BATTLEFIELD,
        )
        assert result == []


class TestGetCalculator:
    """Test global calculator accessor."""

    def test_returns_stub_by_default(self):
        calc = get_calculator()
        assert isinstance(calc, CalculatorInterface)
        assert isinstance(calc, StubCalculator)
        assert calc.is_available() is False
