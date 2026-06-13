"""Tests for calculator data models."""
import pytest
from pydantic import ValidationError
from mra.calculator.models import (
    CalculatorQuery,
    Character,
    Stage,
    grade_di,
)


class TestCalculatorQuery:
    """Test CalculatorQuery validation."""

    def test_valid_query(self):
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=80,
        )
        assert query.stage == Stage.BATTLEFIELD  # default
        assert query.di_angle is None
        assert query.crouch_cancel is False

    def test_percent_bounds(self):
        # Valid at 0
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=0,
        )
        assert q.percent == 0

        # Valid at 999
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=999,
        )
        assert q.percent == 999

        # Invalid below 0
        with pytest.raises(ValidationError):
            CalculatorQuery(
                attacker=Character.FOX,
                victim=Character.MARTH,
                move="jab",
                percent=-1,
            )

    def test_di_angle_bounds(self):
        # Valid at 0
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=50,
            di_angle=0,
        )
        assert q.di_angle == 0

        # Valid at 360
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=50,
            di_angle=360,
        )
        assert q.di_angle == 360

    def test_di_strength_bounds(self):
        # Valid at 0
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=50,
            di_strength=0.0,
        )
        assert q.di_strength == 0.0

        # Valid at 1
        q = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="jab",
            percent=50,
            di_strength=1.0,
        )
        assert q.di_strength == 1.0


class TestGradeDI:
    """Test DI grading function."""

    def test_perfect_di(self):
        grade, _ = grade_di(actual_angle=90, optimal_angle=90, survival_diff=0)
        assert grade == "A"

    def test_good_di(self):
        grade, _ = grade_di(actual_angle=75, optimal_angle=90, survival_diff=8)
        assert grade == "B"

    def test_acceptable_di(self):
        grade, _ = grade_di(actual_angle=50, optimal_angle=90, survival_diff=15)
        assert grade == "C"

    def test_poor_di(self):
        grade, _ = grade_di(actual_angle=20, optimal_angle=90, survival_diff=25)
        assert grade == "D"

    def test_opposite_di(self):
        grade, _ = grade_di(actual_angle=270, optimal_angle=90, survival_diff=50)
        assert grade == "F"

    def test_angle_wraparound(self):
        # 350 is only 20 degrees from 10 (not 340)
        grade, _ = grade_di(actual_angle=350, optimal_angle=10, survival_diff=3)
        assert grade in ("A", "B")

    def test_returns_explanation(self):
        _, explanation = grade_di(actual_angle=90, optimal_angle=90, survival_diff=0)
        assert isinstance(explanation, str)
        assert len(explanation) > 0


class TestCharacterEnum:
    """Test Character enum values."""

    def test_common_characters(self):
        assert Character.FOX == "fox"
        assert Character.FALCO == "falco"
        assert Character.MARTH == "marth"
        assert Character.JIGGLYPUFF == "puff"
        assert Character.CAPTAIN_FALCON == "falcon"

    def test_all_characters_have_values(self):
        for char in Character:
            assert char.value is not None
            assert isinstance(char.value, str)


class TestStageEnum:
    """Test Stage enum values."""

    def test_tournament_stages(self):
        assert Stage.BATTLEFIELD == "bf"
        assert Stage.FINAL_DESTINATION == "fd"
        assert Stage.YOSHIS_STORY == "ys"
        assert Stage.DREAMLAND == "dl"
        assert Stage.POKEMON_STADIUM == "ps"
        assert Stage.FOUNTAIN_OF_DREAMS == "fod"
