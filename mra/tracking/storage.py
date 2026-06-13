"""SQLite storage layer for player profiles and session data.

Handles persistence of:
- Player profiles
- Session summaries
- Game records
- Habit patterns
- Skill snapshots
"""

import json
import logging
import sqlite3
from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Iterator, Optional

from mra.tracking.models import (
    CareerPatterns,
    GameRecord,
    HabitPattern,
    PlayerProfile,
    SessionPatterns,
    SessionSummary,
    SkillProgression,
    SkillSnapshot,
    SituationalContext,
)
from mra.parsing.types import Character

logger = logging.getLogger(__name__)


def _serialize_dataclass(obj: Any) -> dict:
    """Convert a dataclass to a JSON-serializable dict, handling enums."""
    if not is_dataclass(obj):
        raise TypeError(f"Expected dataclass, got {type(obj)}")

    result = {}
    for field in fields(obj):
        value = getattr(obj, field.name)
        result[field.name] = _serialize_value(value)
    return result


def _serialize_value(value: Any) -> Any:
    """Recursively serialize a value to JSON-compatible types."""
    if value is None:
        return None
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if is_dataclass(value):
        return _serialize_dataclass(value)
    if isinstance(value, dict):
        return {_serialize_value(k): _serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_value(v) for v in value]
    if isinstance(value, (int, float, str, bool)):
        return value
    # Fallback: try to convert to string
    return str(value)

# Default database location
DEFAULT_DB_PATH = Path.home() / ".mra" / "player_data.db"


class TrackingStorage:
    """SQLite-backed storage for player tracking data."""

    def __init__(self, db_path: Optional[Path] = None):
        """Initialize storage.

        Args:
            db_path: Path to SQLite database. Defaults to ~/.mra/player_data.db
        """
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._connection() as conn:
            conn.executescript("""
                -- Player profiles
                CREATE TABLE IF NOT EXISTS players (
                    profile_id TEXT PRIMARY KEY,
                    tag TEXT NOT NULL,
                    main_character INTEGER,
                    secondary_characters TEXT,  -- JSON array
                    total_games_analyzed INTEGER DEFAULT 0,
                    career_patterns_json TEXT,
                    skill_progression_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                -- Connect codes for auto-detection
                CREATE TABLE IF NOT EXISTS connect_codes (
                    code TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    FOREIGN KEY (profile_id) REFERENCES players(profile_id)
                );

                -- Sessions
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    date TIMESTAMP,
                    total_games INTEGER,
                    wins INTEGER,
                    losses INTEGER,
                    session_patterns_json TEXT,
                    mental_timeline_json TEXT,
                    adaptation_events_json TEXT,
                    adaptation_score REAL,
                    opponents_json TEXT,
                    matchups_json TEXT,
                    duration_minutes INTEGER,
                    FOREIGN KEY (profile_id) REFERENCES players(profile_id)
                );

                -- Individual games
                CREATE TABLE IF NOT EXISTS games (
                    game_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    replay_path TEXT,
                    player_character INTEGER,
                    opponent_character INTEGER,
                    stage INTEGER,
                    won INTEGER,
                    player_stocks INTEGER,
                    opponent_stocks INTEGER,
                    duration_seconds REAL,
                    lcancel_rate REAL,
                    tech_rate REAL,
                    avg_punish_damage REAL,
                    patterns_json TEXT,
                    mental_state TEXT,
                    analysis_id TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                );

                -- Habit patterns (separate for efficient querying)
                CREATE TABLE IF NOT EXISTS habit_patterns (
                    pattern_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    trigger_json TEXT,
                    action TEXT,
                    frequency REAL,
                    sample_size INTEGER,
                    punishment_rate REAL,
                    success_rate REAL,
                    outcomes_json TEXT,
                    trend TEXT,
                    trend_confidence REAL,
                    exploitability TEXT,
                    exploitability_reason TEXT,
                    alternatives_json TEXT,
                    first_observed TIMESTAMP,
                    last_observed TIMESTAMP,
                    FOREIGN KEY (profile_id) REFERENCES players(profile_id)
                );

                -- Skill snapshots for progression tracking
                CREATE TABLE IF NOT EXISTS skill_snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    date TIMESTAMP,
                    character INTEGER,
                    tier TEXT,
                    lcancel_rate REAL,
                    tech_rate REAL,
                    avg_punish_damage REAL,
                    openings_per_kill REAL,
                    neutral_win_rate REAL,
                    adaptation_score REAL,
                    character_metrics_json TEXT,
                    tier_blockers_json TEXT,
                    games_analyzed INTEGER,
                    FOREIGN KEY (profile_id) REFERENCES players(profile_id)
                );

                -- Indexes for common queries
                CREATE INDEX IF NOT EXISTS idx_sessions_profile ON sessions(profile_id);
                CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(date);
                CREATE INDEX IF NOT EXISTS idx_games_session ON games(session_id);
                CREATE INDEX IF NOT EXISTS idx_patterns_profile ON habit_patterns(profile_id);
                CREATE INDEX IF NOT EXISTS idx_snapshots_profile ON skill_snapshots(profile_id);
                CREATE INDEX IF NOT EXISTS idx_snapshots_date ON skill_snapshots(date);
            """)

    # =========================================================================
    # Player Profile Operations
    # =========================================================================

    def save_profile(self, profile: PlayerProfile) -> None:
        """Save or update a player profile."""
        with self._connection() as conn:
            # Save main profile
            conn.execute("""
                INSERT OR REPLACE INTO players (
                    profile_id, tag, main_character, secondary_characters,
                    total_games_analyzed, career_patterns_json, skill_progression_json,
                    created_at, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                profile.profile_id,
                profile.tag,
                profile.main_character.value if profile.main_character else None,
                json.dumps([c.value for c in profile.secondary_characters]),
                profile.total_games_analyzed,
                self._serialize_career_patterns(profile.career_patterns),
                self._serialize_skill_progression(profile.skill_progression),
                profile.created_at.isoformat(),
                datetime.now().isoformat(),
            ))

            # Update connect codes
            conn.execute("DELETE FROM connect_codes WHERE profile_id = ?", (profile.profile_id,))
            for code in profile.connect_codes:
                conn.execute(
                    "INSERT OR IGNORE INTO connect_codes (code, profile_id) VALUES (?, ?)",
                    (code, profile.profile_id)
                )

        logger.info(f"Saved profile for {profile.tag} ({profile.profile_id[:8]})")

    def load_profile(self, profile_id: str) -> Optional[PlayerProfile]:
        """Load a player profile by ID."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM players WHERE profile_id = ?",
                (profile_id,)
            ).fetchone()

            if not row:
                return None

            return self._row_to_profile(conn, row)

    def load_profile_by_tag(self, tag: str) -> Optional[PlayerProfile]:
        """Load a player profile by tag name."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM players WHERE tag = ? COLLATE NOCASE",
                (tag,)
            ).fetchone()

            if not row:
                return None

            return self._row_to_profile(conn, row)

    def load_profile_by_connect_code(self, code: str) -> Optional[PlayerProfile]:
        """Load a player profile by Slippi connect code."""
        with self._connection() as conn:
            row = conn.execute("""
                SELECT p.* FROM players p
                JOIN connect_codes cc ON p.profile_id = cc.profile_id
                WHERE cc.code = ? COLLATE NOCASE
            """, (code,)).fetchone()

            if not row:
                return None

            return self._row_to_profile(conn, row)

    def list_profiles(self) -> list[PlayerProfile]:
        """List all player profiles."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM players ORDER BY last_updated DESC"
            ).fetchall()

            return [self._row_to_profile(conn, row) for row in rows]

    def delete_profile(self, profile_id: str) -> bool:
        """Delete a player profile and all associated data."""
        with self._connection() as conn:
            # Check exists
            exists = conn.execute(
                "SELECT 1 FROM players WHERE profile_id = ?",
                (profile_id,)
            ).fetchone()

            if not exists:
                return False

            # Delete in order due to foreign keys
            conn.execute("DELETE FROM skill_snapshots WHERE profile_id = ?", (profile_id,))
            conn.execute("DELETE FROM habit_patterns WHERE profile_id = ?", (profile_id,))

            # Get session IDs for game deletion
            session_ids = [
                row[0] for row in
                conn.execute("SELECT session_id FROM sessions WHERE profile_id = ?", (profile_id,))
            ]
            for sid in session_ids:
                conn.execute("DELETE FROM games WHERE session_id = ?", (sid,))

            conn.execute("DELETE FROM sessions WHERE profile_id = ?", (profile_id,))
            conn.execute("DELETE FROM connect_codes WHERE profile_id = ?", (profile_id,))
            conn.execute("DELETE FROM players WHERE profile_id = ?", (profile_id,))

        logger.info(f"Deleted profile {profile_id[:8]}")
        return True

    def _row_to_profile(self, conn: sqlite3.Connection, row: sqlite3.Row) -> PlayerProfile:
        """Convert a database row to PlayerProfile."""
        # Load connect codes
        codes = [
            r[0] for r in
            conn.execute("SELECT code FROM connect_codes WHERE profile_id = ?", (row["profile_id"],))
        ]

        # Load sessions (just summaries, not full games)
        sessions = self.load_sessions(row["profile_id"])

        return PlayerProfile(
            profile_id=row["profile_id"],
            tag=row["tag"],
            connect_codes=codes,
            main_character=Character(row["main_character"]) if row["main_character"] else None,
            secondary_characters=[
                Character(c) for c in json.loads(row["secondary_characters"] or "[]")
            ],
            total_games_analyzed=row["total_games_analyzed"] or 0,
            sessions=sessions,
            career_patterns=self._deserialize_career_patterns(row["career_patterns_json"]),
            skill_progression=self._deserialize_skill_progression(row["skill_progression_json"]),
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now(),
            last_updated=datetime.fromisoformat(row["last_updated"]) if row["last_updated"] else datetime.now(),
        )

    # =========================================================================
    # Session Operations
    # =========================================================================

    def save_session(self, profile_id: str, session: SessionSummary) -> None:
        """Save a session and its games."""
        with self._connection() as conn:
            # Save session
            conn.execute("""
                INSERT OR REPLACE INTO sessions (
                    session_id, profile_id, date, total_games, wins, losses,
                    session_patterns_json, mental_timeline_json, adaptation_events_json,
                    adaptation_score, opponents_json, matchups_json, duration_minutes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session.session_id,
                profile_id,
                session.date.isoformat(),
                session.total_games,
                session.wins,
                session.losses,
                self._serialize_session_patterns(session.session_patterns),
                json.dumps([_serialize_dataclass(m) for m in session.mental_state_timeline]),
                json.dumps([_serialize_dataclass(a) for a in session.adaptation_events]),
                session.adaptation_score,
                json.dumps(session.opponents_played),
                json.dumps(session.matchups_played),
                session.session_duration_minutes,
            ))

            # Save games
            for game in session.games:
                self._save_game(conn, session.session_id, game)

        logger.info(f"Saved session {session.session_id[:8]} with {len(session.games)} games")

    def load_sessions(
        self,
        profile_id: str,
        limit: Optional[int] = None,
        since: Optional[datetime] = None
    ) -> list[SessionSummary]:
        """Load sessions for a profile."""
        with self._connection() as conn:
            query = "SELECT * FROM sessions WHERE profile_id = ?"
            params: list = [profile_id]

            if since:
                query += " AND date >= ?"
                params.append(since.isoformat())

            query += " ORDER BY date DESC"

            if limit:
                query += " LIMIT ?"
                params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [self._row_to_session(conn, row) for row in rows]

    def _save_game(self, conn: sqlite3.Connection, session_id: str, game: GameRecord) -> None:
        """Save a single game record."""
        conn.execute("""
            INSERT OR REPLACE INTO games (
                game_id, session_id, replay_path, player_character, opponent_character,
                stage, won, player_stocks, opponent_stocks, duration_seconds,
                lcancel_rate, tech_rate, avg_punish_damage, patterns_json,
                mental_state, analysis_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            game.game_id,
            session_id,
            game.replay_path,
            game.player_character.value if game.player_character else None,
            game.opponent_character.value if game.opponent_character else None,
            game.stage.value if game.stage else None,
            1 if game.won else 0,
            game.player_stocks_remaining,
            game.opponent_stocks_remaining,
            game.duration_seconds,
            game.lcancel_rate,
            game.tech_rate,
            game.avg_punish_damage,
            json.dumps(game.patterns_observed),
            game.mental_state_avg.value if game.mental_state_avg else None,
            game.analysis_id,
        ))

    def _row_to_session(self, conn: sqlite3.Connection, row: sqlite3.Row) -> SessionSummary:
        """Convert a database row to SessionSummary."""
        from mra.tracking.models import MentalStateSnapshot, AdaptationEvent, MentalState

        # Load games for this session
        game_rows = conn.execute(
            "SELECT * FROM games WHERE session_id = ? ORDER BY game_id",
            (row["session_id"],)
        ).fetchall()

        games = [self._row_to_game(r) for r in game_rows]

        # Deserialize mental timeline
        mental_timeline = []
        if row["mental_timeline_json"]:
            for m in json.loads(row["mental_timeline_json"]):
                snapshot = MentalStateSnapshot(
                    timestamp_frame=m.get("timestamp_frame", 0),
                    game_number=m.get("game_number", 0),
                    input_diversity=m.get("input_diversity", 0.5),
                    tech_skill_level=m.get("tech_skill_level", 1.0),
                    aggression_index=m.get("aggression_index", 0.5),
                    defensive_index=m.get("defensive_index", 0.5),
                    autopilot_score=m.get("autopilot_score", 0.0),
                    inferred_state=MentalState(m.get("inferred_state", "focused")),
                    confidence=m.get("confidence", 0.0),
                    evidence=m.get("evidence", []),
                )
                mental_timeline.append(snapshot)

        # Deserialize adaptation events
        adaptation_events = []
        if row["adaptation_events_json"]:
            for a in json.loads(row["adaptation_events_json"]):
                from mra.tracking.models import Grade
                event = AdaptationEvent(
                    event_id=a.get("event_id", ""),
                    opponent_pattern=a.get("opponent_pattern", ""),
                    first_occurrence_frame=a.get("first_occurrence_frame", 0),
                    times_opponent_used=a.get("times_opponent_used", 0),
                    times_you_got_hit=a.get("times_you_got_hit", 0),
                    adapted=a.get("adapted", False),
                    frames_to_adapt=a.get("frames_to_adapt"),
                    games_to_adapt=a.get("games_to_adapt"),
                    adaptation_action=a.get("adaptation_action"),
                    adaptation_grade=Grade(a.get("adaptation_grade", "C")),
                    explanation=a.get("explanation", ""),
                )
                adaptation_events.append(event)

        return SessionSummary(
            session_id=row["session_id"],
            date=datetime.fromisoformat(row["date"]) if row["date"] else datetime.now(),
            games=games,
            total_games=row["total_games"] or 0,
            wins=row["wins"] or 0,
            losses=row["losses"] or 0,
            session_patterns=self._deserialize_session_patterns(row["session_patterns_json"]),
            mental_state_timeline=mental_timeline,
            adaptation_events=adaptation_events,
            adaptation_score=row["adaptation_score"] or 0.0,
            opponents_played=json.loads(row["opponents_json"] or "[]"),
            matchups_played=json.loads(row["matchups_json"] or "{}"),
            session_duration_minutes=row["duration_minutes"] or 0,
        )

    def _row_to_game(self, row: sqlite3.Row) -> GameRecord:
        """Convert a database row to GameRecord."""
        from mra.parsing.types import Stage
        from mra.tracking.models import MentalState

        return GameRecord(
            game_id=row["game_id"],
            replay_path=row["replay_path"] or "",
            player_character=Character(row["player_character"]) if row["player_character"] else None,
            opponent_character=Character(row["opponent_character"]) if row["opponent_character"] else None,
            stage=Stage(row["stage"]) if row["stage"] else None,
            won=bool(row["won"]),
            player_stocks_remaining=row["player_stocks"] or 0,
            opponent_stocks_remaining=row["opponent_stocks"] or 0,
            duration_seconds=row["duration_seconds"] or 0.0,
            lcancel_rate=row["lcancel_rate"] or 0.0,
            tech_rate=row["tech_rate"] or 0.0,
            avg_punish_damage=row["avg_punish_damage"] or 0.0,
            patterns_observed=json.loads(row["patterns_json"] or "[]"),
            mental_state_avg=MentalState(row["mental_state"]) if row["mental_state"] else MentalState.FOCUSED,
            analysis_id=row["analysis_id"],
        )

    # =========================================================================
    # Pattern Operations
    # =========================================================================

    def save_pattern(self, profile_id: str, pattern: HabitPattern) -> None:
        """Save or update a habit pattern."""
        with self._connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO habit_patterns (
                    pattern_id, profile_id, trigger_json, action, frequency,
                    sample_size, punishment_rate, success_rate, outcomes_json,
                    trend, trend_confidence, exploitability, exploitability_reason,
                    alternatives_json, first_observed, last_observed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                pattern.pattern_id,
                profile_id,
                json.dumps(_serialize_dataclass(pattern.trigger)),
                pattern.action.value,
                pattern.frequency,
                pattern.sample_size,
                pattern.punishment_rate,
                pattern.success_rate,
                json.dumps({k.value: v for k, v in pattern.outcomes.items()}),
                pattern.trend.value,
                pattern.trend_confidence,
                pattern.exploitability.value,
                pattern.exploitability_reason,
                json.dumps([_serialize_dataclass(a) for a in pattern.alternatives]),
                pattern.first_observed.isoformat() if pattern.first_observed else None,
                pattern.last_observed.isoformat() if pattern.last_observed else None,
            ))

    def load_patterns(
        self,
        profile_id: str,
        exploitability_min: Optional[str] = None
    ) -> list[HabitPattern]:
        """Load patterns for a profile."""
        with self._connection() as conn:
            query = "SELECT * FROM habit_patterns WHERE profile_id = ?"
            params: list = [profile_id]

            if exploitability_min:
                exploitability_order = ["low", "medium", "high", "critical"]
                min_idx = exploitability_order.index(exploitability_min.lower())
                placeholders = ",".join("?" * len(exploitability_order[min_idx:]))
                query += f" AND exploitability IN ({placeholders})"
                params.extend(exploitability_order[min_idx:])

            query += " ORDER BY frequency DESC"

            rows = conn.execute(query, params).fetchall()
            return [self._row_to_pattern(row) for row in rows]

    def _row_to_pattern(self, row: sqlite3.Row) -> HabitPattern:
        """Convert a database row to HabitPattern."""
        from mra.tracking.models import ActionCategory, Outcome, Trend, Exploitability, ActionWithRate

        trigger_data = json.loads(row["trigger_json"] or "{}")
        trigger = SituationalContext(
            stock_differential=trigger_data.get("stock_differential", 0),
            # ... etc - simplified for brevity
        )

        outcomes = {}
        for k, v in json.loads(row["outcomes_json"] or "{}").items():
            try:
                outcomes[Outcome(k)] = v
            except ValueError:
                pass

        alternatives = []
        for a in json.loads(row["alternatives_json"] or "[]"):
            try:
                alternatives.append(ActionWithRate(
                    action=ActionCategory(a.get("action", "other")),
                    rate=a.get("rate", 0.0),
                    success_rate=a.get("success_rate", 0.0),
                    sample_size=a.get("sample_size", 0),
                ))
            except (ValueError, KeyError):
                pass

        return HabitPattern(
            pattern_id=row["pattern_id"],
            trigger=trigger,
            action=ActionCategory(row["action"]) if row["action"] else ActionCategory.OTHER,
            frequency=row["frequency"] or 0.0,
            sample_size=row["sample_size"] or 0,
            punishment_rate=row["punishment_rate"] or 0.0,
            success_rate=row["success_rate"] or 0.0,
            outcomes=outcomes,
            trend=Trend(row["trend"]) if row["trend"] else Trend.STABLE,
            trend_confidence=row["trend_confidence"] or 0.0,
            exploitability=Exploitability(row["exploitability"]) if row["exploitability"] else Exploitability.LOW,
            exploitability_reason=row["exploitability_reason"] or "",
            alternatives=alternatives,
            first_observed=datetime.fromisoformat(row["first_observed"]) if row["first_observed"] else None,
            last_observed=datetime.fromisoformat(row["last_observed"]) if row["last_observed"] else None,
        )

    # =========================================================================
    # Skill Snapshot Operations
    # =========================================================================

    def save_skill_snapshot(self, profile_id: str, snapshot: SkillSnapshot) -> None:
        """Save a skill snapshot."""
        with self._connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO skill_snapshots (
                    snapshot_id, profile_id, date, character, tier,
                    lcancel_rate, tech_rate, avg_punish_damage, openings_per_kill,
                    neutral_win_rate, adaptation_score, character_metrics_json,
                    tier_blockers_json, games_analyzed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                snapshot.snapshot_id,
                profile_id,
                snapshot.date.isoformat(),
                snapshot.character.value if snapshot.character else None,
                snapshot.tier.value,
                snapshot.lcancel_rate,
                snapshot.tech_rate,
                snapshot.avg_punish_damage,
                snapshot.openings_per_kill,
                snapshot.neutral_win_rate,
                snapshot.adaptation_score,
                json.dumps(snapshot.character_metrics),
                json.dumps(snapshot.tier_blockers),
                snapshot.games_analyzed,
            ))

    def load_skill_snapshots(
        self,
        profile_id: str,
        limit: Optional[int] = None
    ) -> list[SkillSnapshot]:
        """Load skill snapshots for a profile."""
        with self._connection() as conn:
            query = "SELECT * FROM skill_snapshots WHERE profile_id = ? ORDER BY date DESC"
            params: list = [profile_id]

            if limit:
                query += " LIMIT ?"
                params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [self._row_to_snapshot(row) for row in rows]

    def _row_to_snapshot(self, row: sqlite3.Row) -> SkillSnapshot:
        """Convert a database row to SkillSnapshot."""
        from mra.tracking.models import SkillTier

        return SkillSnapshot(
            snapshot_id=row["snapshot_id"],
            date=datetime.fromisoformat(row["date"]) if row["date"] else datetime.now(),
            character=Character(row["character"]) if row["character"] else None,
            tier=SkillTier(row["tier"]) if row["tier"] else SkillTier.INTERMEDIATE,
            lcancel_rate=row["lcancel_rate"] or 0.0,
            tech_rate=row["tech_rate"] or 0.0,
            avg_punish_damage=row["avg_punish_damage"] or 0.0,
            openings_per_kill=row["openings_per_kill"] or 0.0,
            neutral_win_rate=row["neutral_win_rate"] or 0.0,
            adaptation_score=row["adaptation_score"] or 0.0,
            character_metrics=json.loads(row["character_metrics_json"] or "{}"),
            tier_blockers=json.loads(row["tier_blockers_json"] or "[]"),
            games_analyzed=row["games_analyzed"] or 0,
        )

    # =========================================================================
    # Serialization Helpers
    # =========================================================================

    def _serialize_career_patterns(self, patterns: CareerPatterns) -> str:
        """Serialize CareerPatterns to JSON."""
        return json.dumps({
            "pattern_ids": list(patterns.patterns.keys()),
            "exploitable_patterns": patterns.exploitable_patterns,
            "improving_patterns": patterns.improving_patterns,
            "resolved_patterns": patterns.resolved_patterns,
            "matchup_patterns": patterns.matchup_patterns,
            "last_updated": patterns.last_updated.isoformat() if patterns.last_updated else None,
        })

    def _deserialize_career_patterns(self, json_str: Optional[str]) -> CareerPatterns:
        """Deserialize CareerPatterns from JSON."""
        if not json_str:
            return CareerPatterns()

        data = json.loads(json_str)
        return CareerPatterns(
            patterns={},  # Patterns loaded separately
            exploitable_patterns=data.get("exploitable_patterns", []),
            improving_patterns=data.get("improving_patterns", []),
            resolved_patterns=data.get("resolved_patterns", []),
            matchup_patterns=data.get("matchup_patterns", {}),
            last_updated=datetime.fromisoformat(data["last_updated"]) if data.get("last_updated") else None,
        )

    def _serialize_skill_progression(self, progression: SkillProgression) -> str:
        """Serialize SkillProgression to JSON."""
        return json.dumps({
            "overall_trend": progression.overall_trend.value,
            "improving_metrics": progression.improving_metrics,
            "declining_metrics": progression.declining_metrics,
            "tier_history": [
                (dt.isoformat(), tier.value) for dt, tier in progression.tier_history
            ],
        })

    def _deserialize_skill_progression(self, json_str: Optional[str]) -> SkillProgression:
        """Deserialize SkillProgression from JSON."""
        from mra.tracking.models import Trend, SkillTier

        if not json_str:
            return SkillProgression()

        data = json.loads(json_str)
        return SkillProgression(
            snapshots=[],  # Loaded separately
            overall_trend=Trend(data.get("overall_trend", "stable")),
            improving_metrics=data.get("improving_metrics", []),
            declining_metrics=data.get("declining_metrics", []),
            tier_history=[
                (datetime.fromisoformat(dt), SkillTier(tier))
                for dt, tier in data.get("tier_history", [])
            ],
        )

    def _serialize_session_patterns(self, patterns: SessionPatterns) -> str:
        """Serialize SessionPatterns to JSON."""
        return json.dumps({
            "habit_frequencies": patterns.habit_frequencies,
            "new_patterns": patterns.new_patterns,
            "exploited_patterns": patterns.exploited_patterns,
            "well_mixed_situations": patterns.well_mixed_situations,
        })

    def _deserialize_session_patterns(self, json_str: Optional[str]) -> SessionPatterns:
        """Deserialize SessionPatterns from JSON."""
        if not json_str:
            return SessionPatterns()

        data = json.loads(json_str)
        return SessionPatterns(
            habit_frequencies=data.get("habit_frequencies", {}),
            new_patterns=data.get("new_patterns", []),
            exploited_patterns=data.get("exploited_patterns", []),
            well_mixed_situations=data.get("well_mixed_situations", []),
        )


# Module-level convenience instance
_default_storage: Optional[TrackingStorage] = None


def get_storage() -> TrackingStorage:
    """Get the default storage instance (lazy-loaded)."""
    global _default_storage
    if _default_storage is None:
        _default_storage = TrackingStorage()
    return _default_storage
