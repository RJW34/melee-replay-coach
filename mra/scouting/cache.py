"""Scouting report cache using SQLite.

Provides persistent storage for scouting reports so they don't need
to be regenerated on every analysis. Reports are cached indefinitely
since kill percents don't change.
"""
import json
import logging
import os
import sqlite3
from datetime import datetime

from mra.calculator.models import Character, Stage
from mra.scouting.report import MatchupScoutingReport

logger = logging.getLogger(__name__)


def _get_default_cache_path() -> str:
    """Get default cache path (.mra/scouting_cache.db)."""
    cache_dir = os.path.join(os.getcwd(), ".mra")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, "scouting_cache.db")


class ScoutingCache:
    """SQLite-based cache for scouting reports.

    Stores serialized MatchupScoutingReport objects indexed by
    (player, opponent, stage) tuples.
    """

    def __init__(self, db_path: str | None = None):
        """Initialize cache.

        Args:
            db_path: Path to SQLite database. Defaults to .mra/scouting_cache.db
        """
        self.db_path = db_path or _get_default_cache_path()
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scouting_reports (
                    player TEXT NOT NULL,
                    opponent TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    PRIMARY KEY (player, opponent, stage)
                )
            """
            )
            conn.commit()

    def _make_key(
        self, player: Character, opponent: Character, stage: Stage
    ) -> tuple[str, str, str]:
        """Create cache key from matchup."""
        return (player.value, opponent.value, stage.value)

    def get(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> MatchupScoutingReport | None:
        """Retrieve cached scouting report.

        Args:
            player: Player's character
            opponent: Opponent's character
            stage: Stage

        Returns:
            Cached MatchupScoutingReport or None if not found
        """
        key = self._make_key(player, opponent, stage)

        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """
                    SELECT report_json FROM scouting_reports
                    WHERE player = ? AND opponent = ? AND stage = ?
                    """,
                    key,
                )
                row = cursor.fetchone()

            if row:
                data = json.loads(row[0])
                report = MatchupScoutingReport.from_dict(data)
                logger.debug(
                    f"Cache hit: {player.value} vs {opponent.value} on {stage.value}"
                )
                return report

        except (json.JSONDecodeError, KeyError, sqlite3.Error) as e:
            logger.warning(f"Failed to retrieve cached report: {e}")

        return None

    def set(self, report: MatchupScoutingReport) -> None:
        """Store scouting report in cache.

        Args:
            report: MatchupScoutingReport to cache
        """
        key = self._make_key(report.player, report.opponent, report.stage)
        report_json = json.dumps(report.to_dict())

        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO scouting_reports
                    (player, opponent, stage, report_json, generated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (*key, report_json, report.generated_at.isoformat()),
                )
                conn.commit()
            logger.debug(
                f"Cached: {report.player.value} vs {report.opponent.value} "
                f"on {report.stage.value}"
            )
        except sqlite3.Error as e:
            logger.error(f"Failed to cache report: {e}")

    def delete(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> bool:
        """Delete cached report.

        Returns:
            True if a report was deleted, False if not found
        """
        key = self._make_key(player, opponent, stage)

        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """
                    DELETE FROM scouting_reports
                    WHERE player = ? AND opponent = ? AND stage = ?
                    """,
                    key,
                )
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"Failed to delete cached report: {e}")
            return False

    def exists(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> bool:
        """Check if a report is cached."""
        key = self._make_key(player, opponent, stage)

        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """
                    SELECT 1 FROM scouting_reports
                    WHERE player = ? AND opponent = ? AND stage = ?
                    """,
                    key,
                )
                return cursor.fetchone() is not None
        except sqlite3.Error:
            return False

    def list_cached(self) -> list[tuple[str, str, str, datetime]]:
        """List all cached reports.

        Returns:
            List of (player, opponent, stage, generated_at) tuples
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    """
                    SELECT player, opponent, stage, generated_at
                    FROM scouting_reports
                    ORDER BY generated_at DESC
                    """
                )
                return [
                    (row[0], row[1], row[2], datetime.fromisoformat(row[3]))
                    for row in cursor.fetchall()
                ]
        except sqlite3.Error as e:
            logger.error(f"Failed to list cached reports: {e}")
            return []

    def count(self) -> int:
        """Get number of cached reports."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("SELECT COUNT(*) FROM scouting_reports")
                row = cursor.fetchone()
                return row[0] if row else 0
        except sqlite3.Error:
            return 0

    def clear(self) -> int:
        """Clear all cached reports.

        Returns:
            Number of reports deleted
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("DELETE FROM scouting_reports")
                conn.commit()
                count = cursor.rowcount
                logger.info(f"Cleared {count} cached scouting reports")
                return count
        except sqlite3.Error as e:
            logger.error(f"Failed to clear cache: {e}")
            return 0

    def get_stats(self) -> dict:
        """Get cache statistics."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                # Total count
                cursor = conn.execute("SELECT COUNT(*) FROM scouting_reports")
                total = cursor.fetchone()[0]

                # Unique players
                cursor = conn.execute(
                    "SELECT COUNT(DISTINCT player) FROM scouting_reports"
                )
                unique_players = cursor.fetchone()[0]

                # Unique matchups (player-opponent pairs)
                cursor = conn.execute(
                    "SELECT COUNT(DISTINCT player || '-' || opponent) FROM scouting_reports"
                )
                unique_matchups = cursor.fetchone()[0]

                # Oldest and newest
                cursor = conn.execute(
                    "SELECT MIN(generated_at), MAX(generated_at) FROM scouting_reports"
                )
                row = cursor.fetchone()
                oldest = datetime.fromisoformat(row[0]) if row[0] else None
                newest = datetime.fromisoformat(row[1]) if row[1] else None

                return {
                    "total_reports": total,
                    "unique_players": unique_players,
                    "unique_matchups": unique_matchups,
                    "oldest_report": oldest,
                    "newest_report": newest,
                }
        except sqlite3.Error as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {
                "total_reports": 0,
                "unique_players": 0,
                "unique_matchups": 0,
                "oldest_report": None,
                "newest_report": None,
            }

    def close(self) -> None:
        """Close cache (no-op for SQLite, included for interface consistency)."""
        pass
