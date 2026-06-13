"""SQLite caching for calculator results."""
import sqlite3
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any


class CalculatorCache:
    """SQLite cache for calculator results.

    Caches knockback queries and kill percent searches to avoid
    redundant browser automation.
    """

    def __init__(self, db_path: Optional[str] = None):
        """Initialize cache with database path.

        Args:
            db_path: Path to SQLite database. Defaults to ~/.mra/calc_cache.db
        """
        if db_path is None:
            db_path = Path.home() / ".mra" / "calc_cache.db"
        else:
            db_path = Path(db_path).expanduser()

        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path))
        self._init_tables()

    def _init_tables(self):
        """Create database tables if they don't exist."""
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS knockback_cache (
                query_hash TEXT PRIMARY KEY,
                attacker TEXT NOT NULL,
                victim TEXT NOT NULL,
                move TEXT NOT NULL,
                percent INTEGER NOT NULL,
                stage TEXT NOT NULL,
                di_angle REAL,
                di_strength REAL NOT NULL DEFAULT 1.0,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS kill_percent_cache (
                cache_key TEXT PRIMARY KEY,
                attacker TEXT NOT NULL,
                victim TEXT NOT NULL,
                move TEXT NOT NULL,
                stage TEXT NOT NULL,
                kill_no_di INTEGER NOT NULL,
                kill_optimal_di INTEGER,
                optimal_di_angle REAL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_kb_lookup
            ON knockback_cache(attacker, victim, move, stage);

            CREATE INDEX IF NOT EXISTS idx_kp_lookup
            ON kill_percent_cache(attacker, victim, move, stage);
        """)
        self.conn.commit()

    def _query_hash(
        self,
        attacker: str,
        victim: str,
        move: str,
        percent: int,
        stage: str,
        di_angle: Optional[float],
        di_strength: float = 1.0,
    ) -> str:
        """Generate hash for a knockback query."""
        # Normalize di_angle to None if 0 and strength is 0
        if di_strength == 0:
            di_angle = None

        key = (
            f"{attacker}:{victim}:{move}:{percent}:{stage}:"
            f"{di_angle}:{di_strength}"
        )
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    def get_knockback(
        self,
        attacker: str,
        victim: str,
        move: str,
        percent: int,
        stage: str,
        di_angle: Optional[float] = None,
        di_strength: float = 1.0,
    ) -> Optional[Dict[str, Any]]:
        """Get cached knockback result.

        Args:
            attacker: Attacker character code
            victim: Victim character code
            move: Move/attack ID
            percent: Damage percent
            stage: Stage code
            di_angle: DI angle in degrees
            di_strength: DI strength (0-1)

        Returns:
            Cached result dict or None if not cached
        """
        qhash = self._query_hash(
            attacker, victim, move, percent, stage, di_angle, di_strength
        )
        row = self.conn.execute(
            "SELECT result_json FROM knockback_cache WHERE query_hash = ?",
            (qhash,)
        ).fetchone()

        if row:
            return json.loads(row[0])
        return None

    def set_knockback(
        self,
        attacker: str,
        victim: str,
        move: str,
        percent: int,
        stage: str,
        di_angle: Optional[float],
        di_strength: float,
        result: Dict[str, Any],
    ) -> None:
        """Cache a knockback result.

        Args:
            attacker: Attacker character code
            victim: Victim character code
            move: Move/attack ID
            percent: Damage percent
            stage: Stage code
            di_angle: DI angle in degrees
            di_strength: DI strength (0-1)
            result: Result dict to cache
        """
        qhash = self._query_hash(
            attacker, victim, move, percent, stage, di_angle, di_strength
        )
        self.conn.execute(
            """INSERT OR REPLACE INTO knockback_cache
               (query_hash, attacker, victim, move, percent, stage,
                di_angle, di_strength, result_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                qhash,
                attacker,
                victim,
                move,
                percent,
                stage,
                di_angle,
                di_strength,
                json.dumps(result),
                datetime.now(timezone.utc).isoformat(),
            )
        )
        self.conn.commit()

    def get_kill_percent(
        self,
        attacker: str,
        victim: str,
        move: str,
        stage: str,
    ) -> Optional[Dict[str, Any]]:
        """Get cached kill percent result.

        Args:
            attacker: Attacker character code
            victim: Victim character code
            move: Move/attack ID
            stage: Stage code

        Returns:
            Dict with kill_no_di, kill_optimal_di, optimal_di_angle or None
        """
        row = self.conn.execute(
            """SELECT kill_no_di, kill_optimal_di, optimal_di_angle
               FROM kill_percent_cache
               WHERE attacker=? AND victim=? AND move=? AND stage=?""",
            (attacker, victim, move, stage)
        ).fetchone()

        if row:
            return {
                "kill_percent_no_di": row[0],
                "kill_percent_optimal_di": row[1],
                "optimal_di_angle": row[2],
            }
        return None

    def set_kill_percent(
        self,
        attacker: str,
        victim: str,
        move: str,
        stage: str,
        kill_no_di: int,
        kill_optimal_di: Optional[int] = None,
        optimal_di_angle: Optional[float] = None,
    ) -> None:
        """Cache a kill percent result.

        Args:
            attacker: Attacker character code
            victim: Victim character code
            move: Move/attack ID
            stage: Stage code
            kill_no_di: Kill percent without DI
            kill_optimal_di: Kill percent with optimal DI
            optimal_di_angle: Optimal DI angle
        """
        cache_key = f"{attacker}:{victim}:{move}:{stage}"
        self.conn.execute(
            """INSERT OR REPLACE INTO kill_percent_cache
               (cache_key, attacker, victim, move, stage,
                kill_no_di, kill_optimal_di, optimal_di_angle, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                cache_key,
                attacker,
                victim,
                move,
                stage,
                kill_no_di,
                kill_optimal_di,
                optimal_di_angle,
                datetime.now(timezone.utc).isoformat(),
            )
        )
        self.conn.commit()

    def clear(self) -> None:
        """Clear all cached data."""
        self.conn.executescript("""
            DELETE FROM knockback_cache;
            DELETE FROM kill_percent_cache;
        """)
        self.conn.commit()

    def clear_knockback(self) -> None:
        """Clear only knockback cache."""
        self.conn.execute("DELETE FROM knockback_cache")
        self.conn.commit()

    def clear_kill_percent(self) -> None:
        """Clear only kill percent cache."""
        self.conn.execute("DELETE FROM kill_percent_cache")
        self.conn.commit()

    def get_stats(self) -> Dict[str, int]:
        """Get cache statistics.

        Returns:
            Dict with cache counts
        """
        kb_count = self.conn.execute(
            "SELECT COUNT(*) FROM knockback_cache"
        ).fetchone()[0]
        kp_count = self.conn.execute(
            "SELECT COUNT(*) FROM kill_percent_cache"
        ).fetchone()[0]

        return {
            "knockback_entries": kb_count,
            "kill_percent_entries": kp_count,
        }

    def close(self) -> None:
        """Close database connection."""
        self.conn.close()
