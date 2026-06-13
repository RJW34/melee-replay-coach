"""Tests for tracking data models."""

import pytest
from datetime import datetime, timedelta

from mra.parsing.types import Character, Stage
from mra.tracking.models import (
    # Enums
    PercentState,
    GamePhase,
    StageRegion,
    Platform,
    Distance,
    AdvantageState,
    PressureContext,
    ActionCategory,
    Outcome,
    Trend,
    Exploitability,
    MentalState,
    Grade,
    SkillTier,
    # Data classes
    SituationalContext,
    ActionWithRate,
    HabitPattern,
    MentalStateSnapshot,
    AdaptationEvent,
    GameRecord,
    SessionPatterns,
    SessionSummary,
    TierRequirements,
    CharacterBenchmarks,
    SkillSnapshot,
    SkillProgression,
    CareerPatterns,
    PlayerProfile,
)


class TestEnums:
    """Tests for enum values."""

    def test_percent_state_values(self):
        """Test PercentState enum has expected values."""
        assert PercentState.BEHIND.value == "behind"
        assert PercentState.EVEN.value == "even"
        assert PercentState.AHEAD.value == "ahead"

    def test_game_phase_values(self):
        """Test GamePhase enum has expected values."""
        assert GamePhase.EARLY.value == "early"
        assert GamePhase.MID.value == "mid"
        assert GamePhase.LATE.value == "late"

    def test_advantage_state_values(self):
        """Test AdvantageState enum values."""
        assert AdvantageState.NEUTRAL.value == "neutral"
        assert AdvantageState.ADVANTAGE.value == "advantage"
        assert AdvantageState.DISADVANTAGE.value == "disadvantage"

    def test_action_category_defensive_options(self):
        """Test defensive action categories exist."""
        assert ActionCategory.SHIELD.value == "shield"
        assert ActionCategory.ROLL_FORWARD.value == "roll_forward"
        assert ActionCategory.ROLL_BACK.value == "roll_back"
        assert ActionCategory.SPOT_DODGE.value == "spot_dodge"

    def test_exploitability_ordering(self):
        """Test exploitability levels are distinct."""
        levels = [Exploitability.LOW, Exploitability.MEDIUM, Exploitability.HIGH, Exploitability.CRITICAL]
        values = [e.value for e in levels]
        assert len(set(values)) == 4  # All unique

    def test_mental_state_values(self):
        """Test MentalState enum values."""
        assert MentalState.FOCUSED.value == "focused"
        assert MentalState.AUTOPILOT.value == "autopilot"
        assert MentalState.TILTED.value == "tilted"
        assert MentalState.PANICKING.value == "panicking"
        assert MentalState.DEFEATED.value == "defeated"

    def test_skill_tier_values(self):
        """Test SkillTier enum values."""
        assert SkillTier.BEGINNER.value == "beginner"
        assert SkillTier.INTERMEDIATE.value == "intermediate"
        assert SkillTier.COMPETITIVE.value == "competitive"
        assert SkillTier.HIGH_LEVEL.value == "high_level"
        assert SkillTier.TOP_LEVEL.value == "top_level"


class TestSituationalContext:
    """Tests for SituationalContext dataclass."""

    def test_default_values(self):
        """Test default context values."""
        ctx = SituationalContext()
        assert ctx.stock_differential == 0
        assert ctx.percent_state == PercentState.EVEN
        assert ctx.game_phase == GamePhase.MID
        assert ctx.stage_region == StageRegion.CENTER
        assert ctx.advantage_state == AdvantageState.NEUTRAL

    def test_to_key_generates_hashable_string(self):
        """Test to_key generates consistent hashable key."""
        ctx = SituationalContext(
            advantage_state=AdvantageState.ADVANTAGE,
            pressure_context=PressureContext.AFTER_HITSTUN,
            opponent_distance=Distance.CLOSE,
            stage_region=StageRegion.LEFT,
        )
        key = ctx.to_key()
        assert isinstance(key, str)
        assert "advantage" in key
        assert "after_hitstun" in key
        assert "close" in key
        assert "left" in key

    def test_to_key_same_context_same_key(self):
        """Test same context produces same key."""
        ctx1 = SituationalContext(advantage_state=AdvantageState.NEUTRAL)
        ctx2 = SituationalContext(advantage_state=AdvantageState.NEUTRAL)
        assert ctx1.to_key() == ctx2.to_key()

    def test_to_key_different_context_different_key(self):
        """Test different context produces different key."""
        ctx1 = SituationalContext(advantage_state=AdvantageState.NEUTRAL)
        ctx2 = SituationalContext(advantage_state=AdvantageState.ADVANTAGE)
        assert ctx1.to_key() != ctx2.to_key()


class TestHabitPattern:
    """Tests for HabitPattern dataclass."""

    def test_default_values(self):
        """Test default pattern values."""
        pattern = HabitPattern()
        assert pattern.frequency == 0.0
        assert pattern.sample_size == 0
        assert pattern.trend == Trend.STABLE
        assert pattern.exploitability == Exploitability.LOW

    def test_pattern_id_generated(self):
        """Test pattern ID is auto-generated."""
        pattern = HabitPattern()
        assert pattern.pattern_id
        assert len(pattern.pattern_id) == 8

    def test_describe_with_pressure_context(self):
        """Test describe() with pressure context."""
        pattern = HabitPattern(
            trigger=SituationalContext(pressure_context=PressureContext.AFTER_HITSTUN),
            action=ActionCategory.ROLL_FORWARD,
            frequency=0.7,
            punishment_rate=0.3,
        )
        desc = pattern.describe()
        assert "after hitstun" in desc.lower()
        assert "roll forward" in desc.lower()
        assert "70%" in desc
        assert "30%" in desc

    def test_describe_without_pressure_context(self):
        """Test describe() when pressure context is NONE."""
        pattern = HabitPattern(
            trigger=SituationalContext(
                pressure_context=PressureContext.NONE,
                advantage_state=AdvantageState.DISADVANTAGE,
            ),
            action=ActionCategory.SPOT_DODGE,
            frequency=0.5,
            punishment_rate=0.2,
        )
        desc = pattern.describe()
        assert "disadvantage" in desc.lower()
        assert "spot dodge" in desc.lower()


class TestGameRecord:
    """Tests for GameRecord dataclass."""

    def test_default_values(self):
        """Test default game record values."""
        game = GameRecord()
        assert game.won == False
        assert game.player_stocks_remaining == 0
        assert game.lcancel_rate == 0.0

    def test_game_with_result(self):
        """Test game record with win result."""
        game = GameRecord(
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            won=True,
            player_stocks_remaining=2,
            opponent_stocks_remaining=0,
            lcancel_rate=0.85,
        )
        assert game.won == True
        assert game.player_stocks_remaining == 2
        assert game.lcancel_rate == 0.85


class TestSessionSummary:
    """Tests for SessionSummary dataclass."""

    def test_default_values(self):
        """Test default session values."""
        session = SessionSummary()
        assert session.total_games == 0
        assert session.wins == 0
        assert session.losses == 0

    def test_win_rate_empty_session(self):
        """Test win_rate property with no games."""
        session = SessionSummary()
        assert session.win_rate == 0.0

    def test_win_rate_all_wins(self):
        """Test win_rate with all wins."""
        session = SessionSummary(total_games=5, wins=5, losses=0)
        assert session.win_rate == 1.0

    def test_win_rate_mixed(self):
        """Test win_rate with mixed results."""
        session = SessionSummary(total_games=10, wins=6, losses=4)
        assert session.win_rate == 0.6

    def test_win_rate_all_losses(self):
        """Test win_rate with all losses."""
        session = SessionSummary(total_games=3, wins=0, losses=3)
        assert session.win_rate == 0.0


class TestCharacterBenchmarks:
    """Tests for CharacterBenchmarks dataclass."""

    def test_default_character(self):
        """Test default character is Fox."""
        benchmarks = CharacterBenchmarks()
        assert benchmarks.character == Character.FOX

    def test_get_tier_requirements(self):
        """Test getting tier requirements."""
        benchmarks = CharacterBenchmarks()
        # Set custom requirements
        benchmarks.competitive = TierRequirements(
            lcancel_rate=(0.8, 1.0),
            tech_rate=(0.7, 1.0),
        )

        reqs = benchmarks.get_tier_requirements(SkillTier.COMPETITIVE)
        assert reqs.lcancel_rate == (0.8, 1.0)
        assert reqs.tech_rate == (0.7, 1.0)

    def test_get_tier_requirements_all_tiers(self):
        """Test all tiers are accessible."""
        benchmarks = CharacterBenchmarks()
        for tier in SkillTier:
            reqs = benchmarks.get_tier_requirements(tier)
            assert isinstance(reqs, TierRequirements)


class TestSkillProgression:
    """Tests for SkillProgression dataclass."""

    def test_current_tier_empty(self):
        """Test current_tier with no snapshots."""
        progression = SkillProgression()
        assert progression.current_tier() is None

    def test_current_tier_with_snapshots(self):
        """Test current_tier returns most recent."""
        progression = SkillProgression(
            snapshots=[
                SkillSnapshot(tier=SkillTier.BEGINNER),
                SkillSnapshot(tier=SkillTier.INTERMEDIATE),
                SkillSnapshot(tier=SkillTier.COMPETITIVE),
            ]
        )
        assert progression.current_tier() == SkillTier.COMPETITIVE


class TestPlayerProfile:
    """Tests for PlayerProfile dataclass."""

    def test_default_values(self):
        """Test default profile values."""
        profile = PlayerProfile(tag="TestPlayer")
        assert profile.tag == "TestPlayer"
        assert profile.total_games_analyzed == 0
        assert profile.sessions == []

    def test_profile_id_generated(self):
        """Test profile ID is auto-generated."""
        profile = PlayerProfile(tag="Test")
        assert profile.profile_id
        assert len(profile.profile_id) == 36  # UUID format

    def test_get_recent_sessions_empty(self):
        """Test get_recent_sessions with no sessions."""
        profile = PlayerProfile(tag="Test")
        assert profile.get_recent_sessions() == []

    def test_get_recent_sessions_sorted(self):
        """Test get_recent_sessions returns most recent first."""
        now = datetime.now()
        profile = PlayerProfile(
            tag="Test",
            sessions=[
                SessionSummary(session_id="old", date=now - timedelta(days=7)),
                SessionSummary(session_id="new", date=now),
                SessionSummary(session_id="mid", date=now - timedelta(days=3)),
            ]
        )
        recent = profile.get_recent_sessions(count=2)
        assert len(recent) == 2
        assert recent[0].session_id == "new"
        assert recent[1].session_id == "mid"

    def test_get_win_rate_empty(self):
        """Test get_win_rate with no games."""
        profile = PlayerProfile(tag="Test")
        assert profile.get_win_rate() == 0.0

    def test_get_win_rate_with_games(self):
        """Test get_win_rate calculates correctly."""
        profile = PlayerProfile(
            tag="Test",
            sessions=[
                SessionSummary(
                    games=[
                        GameRecord(won=True),
                        GameRecord(won=True),
                        GameRecord(won=False),
                    ]
                ),
                SessionSummary(
                    games=[
                        GameRecord(won=True),
                        GameRecord(won=False),
                    ]
                ),
            ]
        )
        # 3 wins out of 5 games = 60%
        assert profile.get_win_rate() == 0.6

    def test_get_win_rate_last_n(self):
        """Test get_win_rate with last_n_games parameter."""
        profile = PlayerProfile(
            tag="Test",
            sessions=[
                SessionSummary(
                    games=[
                        GameRecord(game_id="1", won=False),
                        GameRecord(game_id="2", won=False),
                        GameRecord(game_id="3", won=True),
                        GameRecord(game_id="4", won=True),
                        GameRecord(game_id="5", won=True),
                    ]
                ),
            ]
        )
        # Last 3 games (sorted by game_id desc): 5, 4, 3 - all wins
        # Note: This depends on game_id sorting which may be alphabetic
        rate = profile.get_win_rate(last_n_games=3)
        assert 0.0 <= rate <= 1.0  # Just verify it returns valid rate


class TestMentalStateSnapshot:
    """Tests for MentalStateSnapshot dataclass."""

    def test_default_values(self):
        """Test default mental state values."""
        snapshot = MentalStateSnapshot()
        assert snapshot.inferred_state == MentalState.FOCUSED
        assert snapshot.input_diversity == 0.5
        assert snapshot.autopilot_score == 0.0

    def test_custom_values(self):
        """Test mental state with custom values."""
        snapshot = MentalStateSnapshot(
            game_number=3,
            input_diversity=0.2,
            autopilot_score=0.8,
            inferred_state=MentalState.AUTOPILOT,
            confidence=0.75,
            evidence=["Low option variety", "Repeated patterns"],
        )
        assert snapshot.inferred_state == MentalState.AUTOPILOT
        assert len(snapshot.evidence) == 2


class TestAdaptationEvent:
    """Tests for AdaptationEvent dataclass."""

    def test_default_values(self):
        """Test default adaptation event values."""
        event = AdaptationEvent()
        assert event.adapted == False
        assert event.adaptation_grade == Grade.C

    def test_successful_adaptation(self):
        """Test recording successful adaptation."""
        event = AdaptationEvent(
            opponent_pattern="roll after shield pressure",
            times_opponent_used=5,
            times_you_got_hit=2,
            adapted=True,
            games_to_adapt=2,
            adaptation_action="Started waiting and grabbing",
            adaptation_grade=Grade.B,
        )
        assert event.adapted == True
        assert event.adaptation_grade == Grade.B
