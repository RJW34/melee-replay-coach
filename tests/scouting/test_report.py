"""Tests for scouting report data structures."""

from datetime import datetime

import pytest

from mra.calculator.models import Character, Stage
from mra.scouting.report import (
    KillThreshold,
    CCWindow,
    KillConfirmRoute,
    MatchupScoutingReport,
)


class TestKillThreshold:
    """Tests for KillThreshold dataclass."""

    def test_creation(self):
        """Test basic KillThreshold creation."""
        kt = KillThreshold(
            move="usmash",
            kill_percent_no_di=70,
            kill_percent_optimal_di=85,
            optimal_di_angle=90.0,
        )
        assert kt.move == "usmash"
        assert kt.kill_percent_no_di == 70
        assert kt.kill_percent_optimal_di == 85
        assert kt.optimal_di_angle == 90.0
        assert kt.position == "center"  # default

    def test_di_effectiveness(self):
        """Test DI effectiveness calculation."""
        kt = KillThreshold(
            move="usmash",
            kill_percent_no_di=70,
            kill_percent_optimal_di=85,
            optimal_di_angle=90.0,
        )
        assert kt.di_effectiveness == 15

    def test_kills_at_no_di(self):
        """Test kills_at without DI."""
        kt = KillThreshold(
            move="usmash",
            kill_percent_no_di=70,
            kill_percent_optimal_di=85,
            optimal_di_angle=90.0,
        )
        assert kt.kills_at(70) is True
        assert kt.kills_at(69) is False
        assert kt.kills_at(100) is True

    def test_kills_at_with_di(self):
        """Test kills_at with optimal DI."""
        kt = KillThreshold(
            move="usmash",
            kill_percent_no_di=70,
            kill_percent_optimal_di=85,
            optimal_di_angle=90.0,
        )
        assert kt.kills_at(85, has_optimal_di=True) is True
        assert kt.kills_at(84, has_optimal_di=True) is False
        assert kt.kills_at(70, has_optimal_di=True) is False

    def test_serialization(self):
        """Test to_dict and from_dict."""
        kt = KillThreshold(
            move="usmash",
            kill_percent_no_di=70,
            kill_percent_optimal_di=85,
            optimal_di_angle=90.0,
            position="ledge",
        )
        data = kt.to_dict()
        restored = KillThreshold.from_dict(data)

        assert restored.move == kt.move
        assert restored.kill_percent_no_di == kt.kill_percent_no_di
        assert restored.kill_percent_optimal_di == kt.kill_percent_optimal_di
        assert restored.optimal_di_angle == kt.optimal_di_angle
        assert restored.position == kt.position


class TestCCWindow:
    """Tests for CCWindow dataclass."""

    def test_creation(self):
        """Test basic CCWindow creation."""
        cc = CCWindow(
            move="ftilt",
            max_percent=30,
            recommended_punish="dsmash",
            punish_damage=15.0,
        )
        assert cc.move == "ftilt"
        assert cc.max_percent == 30

    def test_is_effective_at(self):
        """Test CC effectiveness check."""
        cc = CCWindow(move="ftilt", max_percent=30)
        assert cc.is_effective_at(20) is True
        assert cc.is_effective_at(30) is True
        assert cc.is_effective_at(31) is False

    def test_serialization(self):
        """Test to_dict and from_dict."""
        cc = CCWindow(
            move="ftilt",
            max_percent=30,
            recommended_punish="dsmash",
            punish_damage=15.0,
        )
        data = cc.to_dict()
        restored = CCWindow.from_dict(data)

        assert restored.move == cc.move
        assert restored.max_percent == cc.max_percent
        assert restored.recommended_punish == cc.recommended_punish


class TestKillConfirmRoute:
    """Tests for KillConfirmRoute dataclass."""

    def test_creation(self):
        """Test basic KillConfirmRoute creation."""
        kc = KillConfirmRoute(
            starter="uthrow",
            sequence=["uair"],
            min_percent=60,
            max_percent=90,
            kill_percent=75,
        )
        assert kc.starter == "uthrow"
        assert kc.sequence == ["uair"]
        assert kc.min_percent == 60
        assert kc.max_percent == 90
        assert kc.kill_percent == 75

    def test_works_at(self):
        """Test confirm validity at percent."""
        kc = KillConfirmRoute(
            starter="uthrow",
            sequence=["uair"],
            min_percent=60,
            max_percent=90,
            kill_percent=75,
        )
        assert kc.works_at(60) is True
        assert kc.works_at(75) is True
        assert kc.works_at(90) is True
        assert kc.works_at(59) is False
        assert kc.works_at(91) is False

    def test_kills_at(self):
        """Test confirm kills at percent."""
        kc = KillConfirmRoute(
            starter="uthrow",
            sequence=["uair"],
            min_percent=60,
            max_percent=90,
            kill_percent=75,
        )
        assert kc.kills_at(75) is True
        assert kc.kills_at(90) is True
        assert kc.kills_at(74) is False  # works but doesn't kill
        assert kc.kills_at(100) is False  # doesn't work at this percent

    def test_serialization(self):
        """Test to_dict and from_dict."""
        kc = KillConfirmRoute(
            starter="uthrow",
            sequence=["uair", "uair"],
            min_percent=60,
            max_percent=90,
            kill_percent=75,
            position_requirement="near_platform",
        )
        data = kc.to_dict()
        restored = KillConfirmRoute.from_dict(data)

        assert restored.starter == kc.starter
        assert restored.sequence == kc.sequence
        assert restored.min_percent == kc.min_percent
        assert restored.max_percent == kc.max_percent


class TestMatchupScoutingReport:
    """Tests for MatchupScoutingReport dataclass."""

    @pytest.fixture
    def sample_report(self):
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
                KillThreshold("bair", 120, 135, 45.0),
            ],
            opponent_kill_moves=[
                KillThreshold("fsmash", 75, 90, 270.0),
                KillThreshold("dair", 80, 95, 0.0),
            ],
        )

    def test_danger_percent(self, sample_report):
        """Test danger percent calculation."""
        assert sample_report.danger_percent == 75  # lowest opponent kill

    def test_critical_percent(self, sample_report):
        """Test critical percent calculation."""
        assert sample_report.critical_percent == 90  # lowest opponent optimal DI kill

    def test_your_earliest_kill(self, sample_report):
        """Test earliest kill calculation."""
        assert sample_report.your_earliest_kill == 70  # usmash no DI

    def test_your_guaranteed_kill(self, sample_report):
        """Test guaranteed kill calculation."""
        assert sample_report.your_guaranteed_kill == 85  # usmash with optimal DI

    def test_empty_report_thresholds(self):
        """Test threshold calculations on empty report."""
        empty = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
        )
        assert empty.danger_percent == 999
        assert empty.critical_percent == 999
        assert empty.your_earliest_kill == 999
        assert empty.your_guaranteed_kill == 999

    def test_get_kill_options_at_percent(self, sample_report):
        """Test getting kill options at a specific percent."""
        options = sample_report.get_kill_options_at_percent(110)
        assert len(options) == 2  # usmash and uair
        assert any(k.move == "usmash" for k in options)
        assert any(k.move == "uair" for k in options)

    def test_get_guaranteed_kill_options(self, sample_report):
        """Test getting guaranteed kill options."""
        options = sample_report.get_guaranteed_kill_options(100)
        assert len(options) == 1  # only usmash
        assert options[0].move == "usmash"

    def test_get_threats_at_percent(self, sample_report):
        """Test getting opponent threats."""
        threats = sample_report.get_threats_at_percent(80)
        assert len(threats) == 2  # both fsmash and dair

    def test_serialization(self, sample_report):
        """Test to_dict and from_dict."""
        data = sample_report.to_dict()
        restored = MatchupScoutingReport.from_dict(data)

        assert restored.player == sample_report.player
        assert restored.opponent == sample_report.opponent
        assert restored.stage == sample_report.stage
        assert len(restored.kill_moves) == len(sample_report.kill_moves)
        assert len(restored.opponent_kill_moves) == len(sample_report.opponent_kill_moves)

    def test_to_markdown(self, sample_report):
        """Test markdown generation."""
        md = sample_report.to_markdown()
        assert "FOX vs MARTH" in md
        assert "BF" in md  # Stage uses enum value
        assert "usmash" in md
        assert "70%" in md
        assert "Your Kill Options" in md
        assert "Their Kill Options" in md
        assert "Key Thresholds" in md

    def test_to_summary(self, sample_report):
        """Test summary generation."""
        summary = sample_report.to_summary()
        assert "FOX vs MARTH" in summary
        assert "usmash" in summary
        assert "fsmash" in summary
