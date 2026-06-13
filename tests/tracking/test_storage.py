"""Tests for tracking storage layer."""

import pytest
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from mra.parsing.types import Character, Stage
from mra.tracking.models import (
    ActionCategory,
    AdvantageState,
    Distance,
    Exploitability,
    GameRecord,
    Grade,
    HabitPattern,
    MentalState,
    MentalStateSnapshot,
    AdaptationEvent,
    Outcome,
    PlayerProfile,
    PressureContext,
    SessionPatterns,
    SessionSummary,
    SituationalContext,
    SkillSnapshot,
    SkillTier,
    StageRegion,
    Trend,
)
from mra.tracking.storage import TrackingStorage, _serialize_value, _serialize_dataclass


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_player_data.db"
        storage = TrackingStorage(db_path=db_path)
        yield storage


@pytest.fixture
def sample_profile():
    """Create a sample player profile for testing."""
    return PlayerProfile(
        tag="TestPlayer",
        connect_codes=["TEST#123", "TEST#456"],
        main_character=Character.FOX,
        secondary_characters=[Character.FALCO, Character.MARTH],
        total_games_analyzed=50,
    )


@pytest.fixture
def sample_session():
    """Create a sample session for testing."""
    return SessionSummary(
        date=datetime.now(),
        games=[
            GameRecord(
                replay_path="/path/to/game1.slp",
                player_character=Character.FOX,
                opponent_character=Character.MARTH,
                stage=Stage.BATTLEFIELD,
                won=True,
                player_stocks_remaining=2,
                opponent_stocks_remaining=0,
                duration_seconds=180.0,
                lcancel_rate=0.85,
                tech_rate=0.75,
                avg_punish_damage=28.5,
            ),
            GameRecord(
                replay_path="/path/to/game2.slp",
                player_character=Character.FOX,
                opponent_character=Character.MARTH,
                stage=Stage.FINAL_DESTINATION,
                won=False,
                player_stocks_remaining=0,
                opponent_stocks_remaining=1,
                duration_seconds=240.0,
                lcancel_rate=0.78,
            ),
        ],
        total_games=2,
        wins=1,
        losses=1,
        session_patterns=SessionPatterns(
            habit_frequencies={"pattern1": 0.5, "pattern2": 0.3},
            new_patterns=["pattern3"],
            exploited_patterns=["pattern1"],
        ),
        mental_state_timeline=[
            MentalStateSnapshot(
                game_number=1,
                inferred_state=MentalState.FOCUSED,
                confidence=0.8,
            ),
            MentalStateSnapshot(
                game_number=2,
                inferred_state=MentalState.TILTED,
                confidence=0.6,
            ),
        ],
        adaptation_events=[
            AdaptationEvent(
                opponent_pattern="ledge roll",
                times_opponent_used=5,
                times_you_got_hit=3,
                adapted=True,
                games_to_adapt=1,
                adaptation_grade=Grade.B,
            ),
        ],
        adaptation_score=0.7,
        opponents_played=["Opponent1"],
        matchups_played={"MARTH": 2},
        session_duration_minutes=45,
    )


class TestSerializationHelpers:
    """Tests for serialization helper functions."""

    def test_serialize_value_none(self):
        """Test serializing None."""
        assert _serialize_value(None) is None

    def test_serialize_value_enum(self):
        """Test serializing enum."""
        assert _serialize_value(MentalState.FOCUSED) == "focused"

    def test_serialize_value_datetime(self):
        """Test serializing datetime."""
        dt = datetime(2024, 1, 15, 10, 30, 0)
        result = _serialize_value(dt)
        assert "2024-01-15" in result

    def test_serialize_value_primitives(self):
        """Test serializing primitive types."""
        assert _serialize_value(42) == 42
        assert _serialize_value(3.14) == 3.14
        assert _serialize_value("hello") == "hello"
        assert _serialize_value(True) == True

    def test_serialize_value_list(self):
        """Test serializing lists."""
        result = _serialize_value([MentalState.FOCUSED, MentalState.TILTED])
        assert result == ["focused", "tilted"]

    def test_serialize_value_dict(self):
        """Test serializing dicts."""
        result = _serialize_value({"key": MentalState.FOCUSED})
        assert result == {"key": "focused"}

    def test_serialize_dataclass(self):
        """Test serializing dataclass."""
        ctx = SituationalContext(
            advantage_state=AdvantageState.ADVANTAGE,
            opponent_distance=Distance.CLOSE,
        )
        result = _serialize_dataclass(ctx)
        assert result["advantage_state"] == "advantage"
        assert result["opponent_distance"] == "close"


class TestTrackingStorageInit:
    """Tests for TrackingStorage initialization."""

    def test_creates_db_file(self, temp_db):
        """Test that database file is created."""
        assert temp_db.db_path.exists()

    def test_creates_tables(self, temp_db):
        """Test that all tables are created."""
        with temp_db._connection() as conn:
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            table_names = {t[0] for t in tables}

            assert "players" in table_names
            assert "sessions" in table_names
            assert "games" in table_names
            assert "habit_patterns" in table_names
            assert "skill_snapshots" in table_names
            assert "connect_codes" in table_names


class TestProfileOperations:
    """Tests for player profile CRUD operations."""

    def test_save_and_load_profile(self, temp_db, sample_profile):
        """Test saving and loading a profile."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile(sample_profile.profile_id)

        assert loaded is not None
        assert loaded.tag == "TestPlayer"
        assert loaded.main_character == Character.FOX
        assert len(loaded.secondary_characters) == 2
        assert loaded.total_games_analyzed == 50

    def test_save_profile_updates_existing(self, temp_db, sample_profile):
        """Test that saving updates existing profile."""
        temp_db.save_profile(sample_profile)

        # Update and save again
        sample_profile.total_games_analyzed = 100
        temp_db.save_profile(sample_profile)

        loaded = temp_db.load_profile(sample_profile.profile_id)
        assert loaded.total_games_analyzed == 100

    def test_load_nonexistent_profile(self, temp_db):
        """Test loading nonexistent profile returns None."""
        result = temp_db.load_profile("nonexistent-id")
        assert result is None

    def test_load_profile_by_tag(self, temp_db, sample_profile):
        """Test loading profile by tag name."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile_by_tag("TestPlayer")

        assert loaded is not None
        assert loaded.profile_id == sample_profile.profile_id

    def test_load_profile_by_tag_case_insensitive(self, temp_db, sample_profile):
        """Test tag lookup is case insensitive."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile_by_tag("testplayer")

        assert loaded is not None

    def test_load_profile_by_connect_code(self, temp_db, sample_profile):
        """Test loading profile by connect code."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile_by_connect_code("TEST#123")

        assert loaded is not None
        assert loaded.profile_id == sample_profile.profile_id

    def test_load_profile_by_connect_code_case_insensitive(self, temp_db, sample_profile):
        """Test connect code lookup is case insensitive."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile_by_connect_code("test#123")

        assert loaded is not None

    def test_list_profiles_empty(self, temp_db):
        """Test listing profiles when empty."""
        profiles = temp_db.list_profiles()
        assert profiles == []

    def test_list_profiles(self, temp_db):
        """Test listing all profiles."""
        profile1 = PlayerProfile(tag="Player1")
        profile2 = PlayerProfile(tag="Player2")

        temp_db.save_profile(profile1)
        temp_db.save_profile(profile2)

        profiles = temp_db.list_profiles()
        assert len(profiles) == 2
        tags = {p.tag for p in profiles}
        assert "Player1" in tags
        assert "Player2" in tags

    def test_delete_profile(self, temp_db, sample_profile):
        """Test deleting a profile."""
        temp_db.save_profile(sample_profile)
        assert temp_db.load_profile(sample_profile.profile_id) is not None

        result = temp_db.delete_profile(sample_profile.profile_id)
        assert result == True
        assert temp_db.load_profile(sample_profile.profile_id) is None

    def test_delete_nonexistent_profile(self, temp_db):
        """Test deleting nonexistent profile returns False."""
        result = temp_db.delete_profile("nonexistent-id")
        assert result == False

    def test_connect_codes_saved(self, temp_db, sample_profile):
        """Test that connect codes are properly saved and loaded."""
        temp_db.save_profile(sample_profile)
        loaded = temp_db.load_profile(sample_profile.profile_id)

        assert "TEST#123" in loaded.connect_codes
        assert "TEST#456" in loaded.connect_codes


class TestSessionOperations:
    """Tests for session CRUD operations."""

    def test_save_and_load_session(self, temp_db, sample_profile, sample_session):
        """Test saving and loading a session."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        sessions = temp_db.load_sessions(sample_profile.profile_id)
        assert len(sessions) == 1

        loaded = sessions[0]
        assert loaded.session_id == sample_session.session_id
        assert loaded.total_games == 2
        assert loaded.wins == 1
        assert loaded.losses == 1

    def test_session_games_loaded(self, temp_db, sample_profile, sample_session):
        """Test that session games are properly loaded."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        sessions = temp_db.load_sessions(sample_profile.profile_id)
        loaded = sessions[0]

        assert len(loaded.games) == 2

        # Find the winning game (order is by game_id, not insertion)
        won_games = [g for g in loaded.games if g.won]
        lost_games = [g for g in loaded.games if not g.won]

        assert len(won_games) == 1
        assert len(lost_games) == 1
        assert won_games[0].player_character == Character.FOX
        assert won_games[0].lcancel_rate == 0.85

    def test_load_sessions_with_limit(self, temp_db, sample_profile):
        """Test loading sessions with limit."""
        temp_db.save_profile(sample_profile)

        # Save 3 sessions
        for i in range(3):
            session = SessionSummary(
                date=datetime.now() - timedelta(days=i),
                total_games=1,
            )
            temp_db.save_session(sample_profile.profile_id, session)

        sessions = temp_db.load_sessions(sample_profile.profile_id, limit=2)
        assert len(sessions) == 2

    def test_load_sessions_since_date(self, temp_db, sample_profile):
        """Test loading sessions since a date."""
        temp_db.save_profile(sample_profile)

        now = datetime.now()
        old_session = SessionSummary(date=now - timedelta(days=10))
        new_session = SessionSummary(date=now - timedelta(days=1))

        temp_db.save_session(sample_profile.profile_id, old_session)
        temp_db.save_session(sample_profile.profile_id, new_session)

        sessions = temp_db.load_sessions(
            sample_profile.profile_id,
            since=now - timedelta(days=5)
        )
        assert len(sessions) == 1
        assert sessions[0].session_id == new_session.session_id

    def test_mental_timeline_persisted(self, temp_db, sample_profile, sample_session):
        """Test that mental state timeline is persisted."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        sessions = temp_db.load_sessions(sample_profile.profile_id)
        loaded = sessions[0]

        assert len(loaded.mental_state_timeline) == 2
        assert loaded.mental_state_timeline[0].inferred_state == MentalState.FOCUSED
        assert loaded.mental_state_timeline[1].inferred_state == MentalState.TILTED

    def test_adaptation_events_persisted(self, temp_db, sample_profile, sample_session):
        """Test that adaptation events are persisted."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        sessions = temp_db.load_sessions(sample_profile.profile_id)
        loaded = sessions[0]

        assert len(loaded.adaptation_events) == 1
        assert loaded.adaptation_events[0].opponent_pattern == "ledge roll"
        assert loaded.adaptation_events[0].adapted == True
        assert loaded.adaptation_events[0].adaptation_grade == Grade.B


class TestPatternOperations:
    """Tests for habit pattern CRUD operations."""

    def test_save_and_load_pattern(self, temp_db, sample_profile):
        """Test saving and loading a habit pattern."""
        temp_db.save_profile(sample_profile)

        pattern = HabitPattern(
            trigger=SituationalContext(
                advantage_state=AdvantageState.DISADVANTAGE,
                pressure_context=PressureContext.AFTER_HITSTUN,
            ),
            action=ActionCategory.ROLL_FORWARD,
            frequency=0.65,
            sample_size=20,
            punishment_rate=0.4,
            success_rate=0.3,
            outcomes={Outcome.ESCAPED: 6, Outcome.PUNISHED: 8, Outcome.NEUTRAL: 6},
            trend=Trend.INCREASING,
            exploitability=Exploitability.HIGH,
            exploitability_reason="Too predictable after hitstun",
        )
        temp_db.save_pattern(sample_profile.profile_id, pattern)

        patterns = temp_db.load_patterns(sample_profile.profile_id)
        assert len(patterns) == 1

        loaded = patterns[0]
        assert loaded.pattern_id == pattern.pattern_id
        assert loaded.action == ActionCategory.ROLL_FORWARD
        assert loaded.frequency == 0.65
        assert loaded.exploitability == Exploitability.HIGH

    def test_load_patterns_by_exploitability(self, temp_db, sample_profile):
        """Test loading patterns filtered by exploitability."""
        temp_db.save_profile(sample_profile)

        # Save patterns with different exploitability
        low_pattern = HabitPattern(
            action=ActionCategory.SHIELD,
            exploitability=Exploitability.LOW,
        )
        high_pattern = HabitPattern(
            action=ActionCategory.ROLL_FORWARD,
            exploitability=Exploitability.HIGH,
        )

        temp_db.save_pattern(sample_profile.profile_id, low_pattern)
        temp_db.save_pattern(sample_profile.profile_id, high_pattern)

        # Load only high exploitability
        patterns = temp_db.load_patterns(
            sample_profile.profile_id,
            exploitability_min="high"
        )
        assert len(patterns) == 1
        assert patterns[0].exploitability == Exploitability.HIGH


class TestSkillSnapshotOperations:
    """Tests for skill snapshot CRUD operations."""

    def test_save_and_load_snapshot(self, temp_db, sample_profile):
        """Test saving and loading a skill snapshot."""
        temp_db.save_profile(sample_profile)

        snapshot = SkillSnapshot(
            character=Character.FOX,
            tier=SkillTier.COMPETITIVE,
            lcancel_rate=0.85,
            tech_rate=0.75,
            avg_punish_damage=28.0,
            openings_per_kill=4.5,
            neutral_win_rate=0.55,
            adaptation_score=0.7,
            tier_blockers=["Neutral game", "Edgeguards"],
            games_analyzed=100,
        )
        temp_db.save_skill_snapshot(sample_profile.profile_id, snapshot)

        snapshots = temp_db.load_skill_snapshots(sample_profile.profile_id)
        assert len(snapshots) == 1

        loaded = snapshots[0]
        assert loaded.snapshot_id == snapshot.snapshot_id
        assert loaded.tier == SkillTier.COMPETITIVE
        assert loaded.lcancel_rate == 0.85
        assert "Neutral game" in loaded.tier_blockers

    def test_load_snapshots_with_limit(self, temp_db, sample_profile):
        """Test loading snapshots with limit."""
        temp_db.save_profile(sample_profile)

        # Save 3 snapshots
        for i in range(3):
            snapshot = SkillSnapshot(
                date=datetime.now() - timedelta(days=i),
                tier=SkillTier.INTERMEDIATE,
            )
            temp_db.save_skill_snapshot(sample_profile.profile_id, snapshot)

        snapshots = temp_db.load_skill_snapshots(sample_profile.profile_id, limit=2)
        assert len(snapshots) == 2

    def test_snapshots_ordered_by_date_desc(self, temp_db, sample_profile):
        """Test snapshots are returned newest first."""
        temp_db.save_profile(sample_profile)

        old = SkillSnapshot(date=datetime.now() - timedelta(days=10), tier=SkillTier.BEGINNER)
        new = SkillSnapshot(date=datetime.now(), tier=SkillTier.COMPETITIVE)

        temp_db.save_skill_snapshot(sample_profile.profile_id, old)
        temp_db.save_skill_snapshot(sample_profile.profile_id, new)

        snapshots = temp_db.load_skill_snapshots(sample_profile.profile_id)
        assert snapshots[0].tier == SkillTier.COMPETITIVE
        assert snapshots[1].tier == SkillTier.BEGINNER


class TestProfileWithFullData:
    """Integration tests for profile with all associated data."""

    def test_profile_loads_with_sessions(self, temp_db, sample_profile, sample_session):
        """Test that loading profile includes sessions."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        loaded = temp_db.load_profile(sample_profile.profile_id)
        assert len(loaded.sessions) == 1
        assert loaded.sessions[0].session_id == sample_session.session_id

    def test_delete_profile_cascades(self, temp_db, sample_profile, sample_session):
        """Test deleting profile removes all associated data."""
        temp_db.save_profile(sample_profile)
        temp_db.save_session(sample_profile.profile_id, sample_session)

        pattern = HabitPattern(action=ActionCategory.ROLL_FORWARD)
        temp_db.save_pattern(sample_profile.profile_id, pattern)

        snapshot = SkillSnapshot(tier=SkillTier.INTERMEDIATE)
        temp_db.save_skill_snapshot(sample_profile.profile_id, snapshot)

        # Delete profile
        temp_db.delete_profile(sample_profile.profile_id)

        # Verify all associated data is gone
        with temp_db._connection() as conn:
            sessions = conn.execute(
                "SELECT COUNT(*) FROM sessions WHERE profile_id = ?",
                (sample_profile.profile_id,)
            ).fetchone()[0]
            assert sessions == 0

            patterns = conn.execute(
                "SELECT COUNT(*) FROM habit_patterns WHERE profile_id = ?",
                (sample_profile.profile_id,)
            ).fetchone()[0]
            assert patterns == 0

            snapshots = conn.execute(
                "SELECT COUNT(*) FROM skill_snapshots WHERE profile_id = ?",
                (sample_profile.profile_id,)
            ).fetchone()[0]
            assert snapshots == 0
