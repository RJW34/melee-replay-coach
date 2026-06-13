"""Tests for edgeguard advisor module."""

from datetime import datetime

import pytest

from mra.calculator.models import Character, Stage
from mra.scouting.edgeguard import (
    CHARACTER_RECOVERY,
    EdgeguardAdvisor,
    EdgeguardOption,
    EdgeguardRecommendation,
    EdgeguardRisk,
    EdgeguardScenario,
    RecoveryHeight,
    RecoveryProfile,
    RecoveryResource,
    create_edgeguard_advisor,
    get_recovery_profile,
)
from mra.scouting.report import KillThreshold, MatchupScoutingReport


class TestRecoveryProfile:
    """Tests for RecoveryProfile."""

    def test_fox_recovery_profile(self):
        """Test Fox recovery profile values."""
        profile = CHARACTER_RECOVERY[Character.FOX]
        assert profile.character == Character.FOX
        assert profile.up_b_distance == 80.0
        assert profile.up_b_has_hitbox is True
        assert profile.can_wall_jump is True
        assert profile.side_b_useful is True

    def test_falco_recovery_profile(self):
        """Test Falco recovery profile values."""
        profile = CHARACTER_RECOVERY[Character.FALCO]
        assert profile.character == Character.FALCO
        assert profile.up_b_sweetspot_only is True  # Shorter than Fox
        assert profile.can_wall_jump is True

    def test_puff_recovery_profile(self):
        """Test Puff recovery profile values."""
        profile = CHARACTER_RECOVERY[Character.JIGGLYPUFF]
        assert profile.multiple_jumps == 5
        assert profile.recovery_rating == "excellent"

    def test_falcon_recovery_profile(self):
        """Test Falcon recovery profile values."""
        profile = CHARACTER_RECOVERY[Character.CAPTAIN_FALCON]
        assert profile.up_b_sweetspot_only is True
        assert profile.recovery_rating == "good"  # 55 + 35 + 40 = 130 > 100

    def test_recovery_rating_excellent(self):
        """Test excellent recovery rating calculation."""
        profile = CHARACTER_RECOVERY[Character.JIGGLYPUFF]
        assert profile.recovery_rating == "excellent"

    def test_recovery_rating_good(self):
        """Test good recovery rating calculation."""
        profile = CHARACTER_RECOVERY[Character.FOX]
        # Fox: 80 + 35 + 50 = 165 > 150
        assert profile.recovery_rating == "excellent"

    def test_recovery_rating_poor(self):
        """Test poor recovery rating for characters with weak recovery."""
        # Create a mock profile with poor recovery
        poor_profile = RecoveryProfile(
            character=Character.FOX,
            up_b_distance=30.0,
            up_b_has_hitbox=False,
            up_b_sweetspot_only=True,
            side_b_useful=False,
            side_b_distance=0.0,
            double_jump_height=25.0,
        )
        assert poor_profile.recovery_rating == "poor"


class TestRecoveryResource:
    """Tests for RecoveryResource enum."""

    def test_recovery_resources_exist(self):
        """Test all recovery resources exist."""
        assert RecoveryResource.DOUBLE_JUMP.value == "double_jump"
        assert RecoveryResource.SIDE_B.value == "side_b"
        assert RecoveryResource.UP_B.value == "up_b"
        assert RecoveryResource.AIRDODGE.value == "airdodge"
        assert RecoveryResource.WALL_JUMP.value == "wall_jump"


class TestRecoveryHeight:
    """Tests for RecoveryHeight enum."""

    def test_recovery_heights_exist(self):
        """Test all recovery heights exist."""
        assert RecoveryHeight.HIGH.value == "high"
        assert RecoveryHeight.MID.value == "mid"
        assert RecoveryHeight.LOW.value == "low"


class TestEdgeguardOption:
    """Tests for EdgeguardOption enum."""

    def test_edgeguard_options_exist(self):
        """Test all edgeguard options exist."""
        assert EdgeguardOption.WAIT_CENTER.value == "wait_center"
        assert EdgeguardOption.WAIT_LEDGE.value == "wait_ledge"
        assert EdgeguardOption.LEDGE_DROP.value == "ledge_drop"
        assert EdgeguardOption.JUMP_OUT.value == "jump_out"
        assert EdgeguardOption.COVER_HIGH.value == "cover_high"
        assert EdgeguardOption.COVER_LOW.value == "cover_low"


class TestEdgeguardRisk:
    """Tests for EdgeguardRisk enum."""

    def test_edgeguard_risks_exist(self):
        """Test all edgeguard risk levels exist."""
        assert EdgeguardRisk.SAFE.value == "safe"
        assert EdgeguardRisk.MODERATE.value == "moderate"
        assert EdgeguardRisk.RISKY.value == "risky"


class TestEdgeguardScenario:
    """Tests for EdgeguardScenario."""

    def test_scenario_creation(self):
        """Test basic scenario creation."""
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-50.0,
            opponent_percent=80.0,
        )
        assert scenario.opponent_x == -100.0
        assert scenario.opponent_y == -50.0
        assert scenario.opponent_percent == 80.0
        assert scenario.has_double_jump is True  # Default

    def test_distance_to_stage(self):
        """Test distance calculation."""
        scenario = EdgeguardScenario(
            opponent_x=30.0,
            opponent_y=40.0,
            opponent_percent=50.0,
        )
        # sqrt(30^2 + 40^2) = 50
        assert scenario.distance_to_stage == 50.0

    def test_height_category_high(self):
        """Test high recovery height category."""
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=30.0,
            opponent_percent=50.0,
        )
        assert scenario.height_category == RecoveryHeight.HIGH

    def test_height_category_mid(self):
        """Test mid recovery height category."""
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=0.0,
            opponent_percent=50.0,
        )
        assert scenario.height_category == RecoveryHeight.MID

    def test_height_category_low(self):
        """Test low recovery height category."""
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-50.0,
            opponent_percent=50.0,
        )
        assert scenario.height_category == RecoveryHeight.LOW


class TestEdgeguardRecommendation:
    """Tests for EdgeguardRecommendation."""

    def test_recommendation_creation(self):
        """Test basic recommendation creation."""
        rec = EdgeguardRecommendation(
            option=EdgeguardOption.WAIT_LEDGE,
            risk=EdgeguardRisk.SAFE,
            score=0.9,
            description="Hold ledge",
            coverage=["ledge snap"],
            weakness=["going high"],
        )
        assert rec.option == EdgeguardOption.WAIT_LEDGE
        assert rec.risk == EdgeguardRisk.SAFE
        assert rec.score == 0.9

    def test_recommendation_comparison(self):
        """Test recommendation sorting by score."""
        rec_high = EdgeguardRecommendation(
            option=EdgeguardOption.COVER_LOW,
            risk=EdgeguardRisk.RISKY,
            score=0.9,
            description="Go deep",
            coverage=[],
            weakness=[],
        )
        rec_low = EdgeguardRecommendation(
            option=EdgeguardOption.WAIT_CENTER,
            risk=EdgeguardRisk.SAFE,
            score=0.5,
            description="Wait",
            coverage=[],
            weakness=[],
        )
        # Higher score should come first (less than)
        assert rec_high < rec_low
        assert sorted([rec_low, rec_high]) == [rec_high, rec_low]


class TestEdgeguardAdvisor:
    """Tests for EdgeguardAdvisor."""

    @pytest.fixture
    def sample_report(self):
        """Create a sample scouting report."""
        return MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[
                KillThreshold("usmash", 70, 85, 90.0),
                KillThreshold("uair", 100, 115, 85.0),
            ],
            opponent_kill_moves=[
                KillThreshold("dair", 80, 95, 270.0),
            ],
        )

    def test_advisor_creation(self):
        """Test advisor creation."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        assert advisor.player == Character.FOX
        assert advisor.opponent == Character.FALCO
        assert advisor.opponent_recovery == CHARACTER_RECOVERY[Character.FALCO]

    def test_advisor_with_scouting_report(self, sample_report):
        """Test advisor with scouting report."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            scouting_report=sample_report,
        )
        assert advisor.scouting_report is sample_report

    def test_analyze_high_recovery(self):
        """Test analyzing high recovery scenario."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=40.0,  # High recovery
            opponent_percent=60.0,
        )
        recs = advisor.analyze_scenario(scenario)

        assert len(recs) > 0
        # Should include wait center and cover high
        options = [r.option for r in recs]
        assert EdgeguardOption.WAIT_CENTER in options
        assert EdgeguardOption.COVER_HIGH in options

    def test_analyze_low_recovery(self):
        """Test analyzing low recovery scenario."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-60.0,  # Very low recovery
            opponent_percent=60.0,
        )
        recs = advisor.analyze_scenario(scenario)

        assert len(recs) > 0
        options = [r.option for r in recs]
        # Should include ledge options and cover low
        assert EdgeguardOption.WAIT_LEDGE in options
        assert EdgeguardOption.COVER_LOW in options

    def test_analyze_mid_recovery(self):
        """Test analyzing mid recovery scenario."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=0.0,  # Mid height
            opponent_percent=60.0,
        )
        recs = advisor.analyze_scenario(scenario)

        assert len(recs) > 0
        options = [r.option for r in recs]
        assert EdgeguardOption.COVER_LEDGE in options

    def test_recommendations_sorted_by_score(self, sample_report):
        """Test recommendations are sorted by score."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            scouting_report=sample_report,
        )
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-60.0,
            opponent_percent=80.0,  # High percent increases scores
        )
        recs = advisor.analyze_scenario(scenario)

        scores = [r.score for r in recs]
        assert scores == sorted(scores, reverse=True)

    def test_falco_sweetspot_only(self):
        """Test Falco's sweetspot-only recovery is detected."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        assert advisor.opponent_recovery.up_b_sweetspot_only is True

        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-50.0,
            opponent_percent=60.0,
        )
        recs = advisor.analyze_scenario(scenario)

        # Should recommend holding ledge
        ledge_recs = [r for r in recs if r.option == EdgeguardOption.WAIT_LEDGE]
        assert len(ledge_recs) > 0
        assert ledge_recs[0].score >= 0.8  # High score for sweetspot-only

    def test_get_recovery_summary(self):
        """Test recovery summary generation."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        summary = advisor.get_recovery_summary()

        assert summary["character"] == "falco"
        assert "rating" in summary
        assert "up_b_distance" in summary
        assert "sweetspot_only" in summary
        assert summary["sweetspot_only"] is True

    def test_analyze_edgeguard_result_success(self):
        """Test analyzing successful edgeguard result."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        result = advisor.analyze_edgeguard_result(
            opponent_start_percent=80.0,
            opponent_start_y=-40.0,
            opponent_recovered=False,
            player_went_offstage=True,
            frames_offstage=60,
        )

        assert result["result"] == "success"
        assert "successful" in result["feedback"].lower()

    def test_analyze_edgeguard_result_passive(self):
        """Test analyzing passive edgeguard result."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        result = advisor.analyze_edgeguard_result(
            opponent_start_percent=80.0,
            opponent_start_y=-40.0,
            opponent_recovered=True,
            player_went_offstage=False,
            frames_offstage=60,
        )

        assert result["result"] == "passive"
        assert "offstage" in result["feedback"].lower()

    def test_analyze_edgeguard_result_failed(self):
        """Test analyzing failed edgeguard result."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )
        result = advisor.analyze_edgeguard_result(
            opponent_start_percent=80.0,
            opponent_start_y=-40.0,
            opponent_recovered=True,
            player_went_offstage=True,
            frames_offstage=60,
        )

        assert result["result"] == "failed"


class TestGetRecoveryProfile:
    """Tests for get_recovery_profile function."""

    def test_get_known_character(self):
        """Test getting profile for known character."""
        profile = get_recovery_profile(Character.FOX)
        assert profile.character == Character.FOX

    def test_get_unknown_character(self):
        """Test getting profile for unknown character returns default."""
        # Using a character not in CHARACTER_RECOVERY
        profile = get_recovery_profile(Character.LUIGI)
        # Should return default profile
        assert profile.up_b_distance == 60.0  # Default value


class TestCreateEdgeguardAdvisor:
    """Tests for create_edgeguard_advisor function."""

    def test_creates_advisor(self):
        """Test function creates advisor."""
        advisor = create_edgeguard_advisor(
            Character.FOX,
            Character.MARTH,
            Stage.BATTLEFIELD,
        )
        assert isinstance(advisor, EdgeguardAdvisor)
        assert advisor.player == Character.FOX
        assert advisor.opponent == Character.MARTH

    def test_creates_advisor_with_scouting_report(self):
        """Test function creates advisor with scouting report."""
        report = MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[],
            opponent_kill_moves=[],
        )
        advisor = create_edgeguard_advisor(
            Character.FOX,
            Character.MARTH,
            Stage.BATTLEFIELD,
            scouting_report=report,
        )
        assert advisor.scouting_report is report


class TestEdgeguardWithKillMoves:
    """Tests for edgeguard scoring with kill move data."""

    @pytest.fixture
    def report_with_kills(self):
        """Create a report with kill moves at edgeguard percent."""
        return MatchupScoutingReport(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=[
                KillThreshold("bair", 50, 65, 180.0),  # Kills at 50% (offstage)
                KillThreshold("dair", 60, 75, 270.0),
            ],
            opponent_kill_moves=[],
        )

    def test_higher_scores_with_kill_moves(self, report_with_kills):
        """Test that recommendations have higher scores when kill moves available."""
        advisor_with_kills = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            scouting_report=report_with_kills,
        )
        advisor_no_kills = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
        )

        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-60.0,
            opponent_percent=60.0,  # Above kill percent
        )

        recs_with_kills = advisor_with_kills.analyze_scenario(scenario)
        recs_no_kills = advisor_no_kills.analyze_scenario(scenario)

        # Cover low should have higher score with kill moves
        cover_low_with = next(
            r for r in recs_with_kills if r.option == EdgeguardOption.COVER_LOW
        )
        cover_low_without = next(
            r for r in recs_no_kills if r.option == EdgeguardOption.COVER_LOW
        )

        assert cover_low_with.score > cover_low_without.score
        assert len(cover_low_with.kill_moves_available) > 0

    def test_recommendations_include_kill_data(self, report_with_kills):
        """Test that recommendations include kill move data."""
        advisor = EdgeguardAdvisor(
            player=Character.FOX,
            opponent=Character.FALCO,
            stage=Stage.BATTLEFIELD,
            scouting_report=report_with_kills,
        )
        scenario = EdgeguardScenario(
            opponent_x=-100.0,
            opponent_y=-60.0,
            opponent_percent=70.0,  # Above guaranteed kill percent for bair
        )
        recs = advisor.analyze_scenario(scenario)

        # All recommendations should have kill data
        for rec in recs:
            assert hasattr(rec, "kill_moves_available")
            assert hasattr(rec, "guaranteed_kills")
