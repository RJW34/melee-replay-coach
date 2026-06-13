"""Tests for milestone tracking module."""

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from mra.calculator.models import Character, Stage
from mra.scouting.milestones import (
    MilestoneEvent,
    MilestoneTracker,
    MilestoneTrackerState,
    MilestoneType,
    create_milestone_tracker,
)
from mra.scouting.report import KillThreshold, MatchupScoutingReport


@pytest.fixture
def sample_report():
    """Create a sample scouting report for testing."""
    return MatchupScoutingReport(
        player=Character.FOX,
        opponent=Character.MARTH,
        stage=Stage.BATTLEFIELD,
        generated_at=datetime.now(),
        calculator_verified=True,
        kill_moves=[
            KillThreshold("usmash", 70, 85, 90.0),
            KillThreshold("uair", 100, 115, 85.0),
        ],
        opponent_kill_moves=[
            KillThreshold("fsmash", 75, 90, 270.0),
            KillThreshold("dair", 100, 115, 0.0),
        ],
    )


class TestMilestoneTrackerState:
    """Tests for MilestoneTrackerState."""

    def test_initial_state(self):
        """Test initial state is empty."""
        state = MilestoneTrackerState()
        assert len(state.kill_options_triggered) == 0
        assert len(state.guaranteed_kills_triggered) == 0
        assert state.danger_zone_entered is False
        assert state.critical_zone_entered is False

    def test_reset(self):
        """Test reset clears all state."""
        state = MilestoneTrackerState()
        state.kill_options_triggered.add("usmash")
        state.danger_zone_entered = True

        state.reset()

        assert len(state.kill_options_triggered) == 0
        assert state.danger_zone_entered is False


class TestMilestoneEvent:
    """Tests for MilestoneEvent."""

    def test_creation(self):
        """Test basic event creation."""
        event = MilestoneEvent(
            type=MilestoneType.KILL_OPTION_AVAILABLE,
            frame=1000,
            percent=70.0,
            description="usmash now kills",
            move="usmash",
        )
        assert event.type == MilestoneType.KILL_OPTION_AVAILABLE
        assert event.frame == 1000
        assert event.percent == 70.0
        assert event.move == "usmash"
        assert event.is_offensive is True

    def test_to_timestamp(self):
        """Test timestamp conversion."""
        event = MilestoneEvent(
            type=MilestoneType.KILL_OPTION_AVAILABLE,
            frame=3600,  # 1 minute
            percent=70.0,
            description="test",
        )
        timestamp = event.to_timestamp()
        assert timestamp == "1:00.00"


class TestMilestoneTracker:
    """Tests for MilestoneTracker."""

    def test_init_without_report(self):
        """Test tracker initializes without report."""
        tracker = MilestoneTracker()
        assert tracker.scouting_report is None
        assert len(tracker.events) == 0

    def test_init_with_report(self, sample_report):
        """Test tracker initializes with report."""
        tracker = MilestoneTracker(scouting_report=sample_report)
        assert tracker.scouting_report is sample_report

    def test_reset(self, sample_report):
        """Test reset clears events and state."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Simulate some processing
        tracker.process_frame(0, 0.0, 80.0, 4, 4)  # Opponent at kill %

        assert len(tracker.events) > 0

        tracker.reset()

        assert len(tracker.events) == 0

    def test_process_frame_no_report(self):
        """Test process_frame returns empty without report."""
        tracker = MilestoneTracker()
        events = tracker.process_frame(0, 0.0, 0.0, 4, 4)
        assert events == []

    def test_offensive_milestone_kill_option(self, sample_report):
        """Test detecting when kill option becomes available."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Opponent starts at 0%
        events = tracker.process_frame(0, 0.0, 0.0, 4, 4)
        assert len(events) == 0

        # Opponent reaches 70% (usmash kills)
        events = tracker.process_frame(100, 0.0, 70.0, 4, 4)

        assert len(events) == 1
        assert events[0].type == MilestoneType.KILL_OPTION_AVAILABLE
        assert events[0].move == "usmash"
        assert events[0].is_offensive is True

    def test_offensive_milestone_guaranteed_kill(self, sample_report):
        """Test detecting when guaranteed kill becomes available."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Start below kill percent
        tracker.process_frame(0, 0.0, 0.0, 4, 4)

        # Opponent reaches 85% (usmash guaranteed)
        events = tracker.process_frame(100, 0.0, 85.0, 4, 4)

        # Should have both kill option and guaranteed kill
        guaranteed = [e for e in events if e.type == MilestoneType.GUARANTEED_KILL_AVAILABLE]
        assert len(guaranteed) == 1
        assert guaranteed[0].move == "usmash"

    def test_defensive_milestone_danger_zone(self, sample_report):
        """Test detecting when player enters danger zone."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Player starts at 0%
        tracker.process_frame(0, 0.0, 0.0, 4, 4)

        # Player reaches 75% (opponent's fsmash kills)
        events = tracker.process_frame(100, 75.0, 0.0, 4, 4)

        danger_events = [e for e in events if e.type == MilestoneType.ENTERED_DANGER_ZONE]
        assert len(danger_events) == 1
        assert danger_events[0].is_offensive is False

    def test_defensive_milestone_critical_zone(self, sample_report):
        """Test detecting when player enters critical zone."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Player starts at 0%
        tracker.process_frame(0, 0.0, 0.0, 4, 4)

        # Player reaches 90% (opponent's fsmash kills even with DI)
        events = tracker.process_frame(100, 90.0, 0.0, 4, 4)

        critical_events = [e for e in events if e.type == MilestoneType.ENTERED_CRITICAL_ZONE]
        assert len(critical_events) == 1

    def test_stock_reset_clears_state(self, sample_report):
        """Test that losing a stock resets milestone state."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Player enters danger zone
        tracker.process_frame(0, 0.0, 0.0, 4, 4)
        tracker.process_frame(100, 75.0, 0.0, 4, 4)

        assert tracker._player_state.danger_zone_entered is True

        # Player loses a stock (percent resets)
        tracker.process_frame(200, 0.0, 0.0, 3, 4)

        # State should be reset
        assert tracker._player_state.danger_zone_entered is False

    def test_milestone_not_triggered_twice(self, sample_report):
        """Test that same milestone isn't triggered twice per stock."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Opponent reaches kill percent
        tracker.process_frame(0, 0.0, 0.0, 4, 4)
        events1 = tracker.process_frame(100, 0.0, 70.0, 4, 4)

        # Opponent takes more damage (still above threshold)
        events2 = tracker.process_frame(200, 0.0, 80.0, 4, 4)

        # First crossing should trigger, second should not
        kill_events1 = [e for e in events1 if e.move == "usmash"]
        kill_events2 = [e for e in events2 if e.move == "usmash"]

        assert len(kill_events1) == 1
        assert len(kill_events2) == 0

    def test_get_active_kill_options(self, sample_report):
        """Test getting active kill options at percent."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # At 0%, no kills
        options = tracker.get_active_kill_options(0.0)
        assert len(options) == 0

        # At 70%, usmash kills
        options = tracker.get_active_kill_options(70.0)
        assert len(options) == 1
        assert options[0].move == "usmash"

        # At 100%, both kill
        options = tracker.get_active_kill_options(100.0)
        assert len(options) == 2

    def test_get_guaranteed_kills(self, sample_report):
        """Test getting guaranteed kills at percent."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # At 70%, no guaranteed
        options = tracker.get_guaranteed_kills(70.0)
        assert len(options) == 0

        # At 85%, usmash guaranteed
        options = tracker.get_guaranteed_kills(85.0)
        assert len(options) == 1
        assert options[0].move == "usmash"

    def test_get_current_threats(self, sample_report):
        """Test getting current threats at percent."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # At 0%, no threats
        threats = tracker.get_current_threats(0.0)
        assert len(threats) == 0

        # At 75%, fsmash threatens
        threats = tracker.get_current_threats(75.0)
        assert len(threats) == 1
        assert threats[0].move == "fsmash"

        # At 100%, both threaten
        threats = tracker.get_current_threats(100.0)
        assert len(threats) == 2

    def test_is_in_danger_zone(self, sample_report):
        """Test danger zone detection."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        assert tracker.is_in_danger_zone(0.0) is False
        assert tracker.is_in_danger_zone(74.0) is False
        assert tracker.is_in_danger_zone(75.0) is True
        assert tracker.is_in_danger_zone(100.0) is True

    def test_is_in_critical_zone(self, sample_report):
        """Test critical zone detection."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        assert tracker.is_in_critical_zone(0.0) is False
        assert tracker.is_in_critical_zone(89.0) is False
        assert tracker.is_in_critical_zone(90.0) is True
        assert tracker.is_in_critical_zone(120.0) is True

    def test_get_summary(self, sample_report):
        """Test summary generation."""
        tracker = MilestoneTracker(scouting_report=sample_report)

        # Simulate a game with various milestones
        tracker.process_frame(0, 0.0, 0.0, 4, 4)
        tracker.process_frame(100, 0.0, 70.0, 4, 4)  # Kill option
        tracker.process_frame(200, 75.0, 70.0, 4, 4)  # Danger zone

        summary = tracker.get_summary()

        assert summary["total_milestones"] > 0
        assert summary["kill_options_unlocked"] >= 1
        assert summary["danger_zone_entries"] >= 1


class TestCreateMilestoneTracker:
    """Tests for create_milestone_tracker function."""

    def test_creates_tracker(self, tmp_path):
        """Test function creates a tracker."""
        # This test requires a mock or actual cache
        # For now, test that function returns tracker type
        tracker = create_milestone_tracker(
            Character.FOX,
            Character.MARTH,
            Stage.BATTLEFIELD,
        )
        assert isinstance(tracker, MilestoneTracker)
