"""Tests for calculator interface and stub implementation."""
import pytest
from mra.calculator import (
    CalculatorInterface,
    CalculatorQuery,
    Character,
    NativeCalculator,
    Stage,
    StubCalculator,
    create_calculator_backend,
    get_calculator,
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


class TestCalculatorFactory:
    """Test explicit calculator backend selection."""

    def test_create_stub_backend(self):
        calc = create_calculator_backend("stub")

        assert isinstance(calc, StubCalculator)
        assert calc.can_be_used() is False

    def test_create_native_backend(self):
        calc = create_calculator_backend("native")

        assert isinstance(calc, NativeCalculator)
        assert calc.can_be_used() is True

    def test_create_native_backend_with_pal_flag(self):
        calc = create_calculator_backend("native", pal_version=True)

        assert isinstance(calc, NativeCalculator)
        assert calc.can_be_used() is True

    def test_unknown_backend_raises(self):
        with pytest.raises(ValueError, match="Unsupported calculator backend"):
            create_calculator_backend("ikneedata-local-copy")
