"""Scouting report generator using calculator.

Generates comprehensive matchup scouting reports by querying the
iKneeData calculator for kill percents across all relevant moves.
"""
import asyncio
import logging
from collections.abc import Callable
from datetime import datetime

from mra.calculator.interface import CalculatorInterface, get_calculator
from mra.calculator.models import Character, Stage
from mra.scouting.cache import ScoutingCache
from mra.scouting.report import (
    KillThreshold,
    MatchupScoutingReport,
)

logger = logging.getLogger(__name__)

# Progress callback type: (current, total, description)
ProgressCallback = Callable[[int, int, str], None]


class ScoutingReportGenerator:
    """Generates matchup scouting reports using the calculator.

    Queries the calculator for kill percents on all relevant moves
    for both characters, then caches the result for future use.
    """

    # Kill moves to check per character
    # These are the primary kill options worth tracking
    CHARACTER_KILL_MOVES: dict[Character, list[str]] = {
        Character.FOX: [
            "usmash",
            "uair",
            "bair",
            "dsmash",
            "fsmash",
            "nair",
        ],
        Character.FALCO: [
            "dair",
            "bair",
            "fsmash",
            "dsmash",
            "usmash",
            "uair",
        ],
        Character.MARTH: [
            "fsmash",
            "dair",
            "bair",
            "uair",
            "fthrow",
            "dsmash",
            "dtilt",
        ],
        Character.SHEIK: [
            "fair",
            "bair",
            "uair",
            "fthrow",
            "dsmash",
            "usmash",
            "ftilt",
        ],
        Character.CAPTAIN_FALCON: [
            "knee",
            "uair",
            "stomp",
            "dair",
            "fsmash",
            "usmash",
            "bair",
        ],
        Character.JIGGLYPUFF: [
            "rest",
            "bair",
            "fsmash",
            "usmash",
            "uair",
            "fair",
        ],
        Character.PEACH: [
            "fsmash",
            "dsmash",
            "bair",
            "nair",
            "uair",
            "fair",
            "fthrow",
        ],
        Character.ICE_CLIMBERS: [
            "fsmash",
            "dsmash",
            "bair",
            "dair",
            "uair",
            "fthrow",
        ],
    }

    # Default moves if character not in mapping
    DEFAULT_KILL_MOVES = [
        "fsmash",
        "dsmash",
        "usmash",
        "bair",
        "uair",
        "fair",
        "dair",
    ]

    # Maximum kill percent to consider (moves that don't kill by 200% aren't worth tracking)
    MAX_KILL_PERCENT = 200

    def __init__(
        self,
        calculator: CalculatorInterface | None = None,
        cache: ScoutingCache | None = None,
    ):
        """Initialize generator.

        Args:
            calculator: Calculator interface. Uses global if not provided.
            cache: Scouting cache. Creates default if not provided.
        """
        self.calculator = calculator or get_calculator()
        self.cache = cache or ScoutingCache()

    def get_kill_moves(self, character: Character) -> list[str]:
        """Get list of kill moves to check for a character."""
        return self.CHARACTER_KILL_MOVES.get(character, self.DEFAULT_KILL_MOVES)

    async def generate(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
        force_refresh: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> MatchupScoutingReport:
        """Generate scouting report for a matchup.

        Args:
            player: Player's character
            opponent: Opponent's character
            stage: Stage
            force_refresh: If True, regenerate even if cached
            progress_callback: Optional callback for progress updates
                Signature: (current: int, total: int, description: str) -> None

        Returns:
            MatchupScoutingReport with kill thresholds and other data
        """
        # Check cache first
        if not force_refresh:
            cached = self.cache.get(player, opponent, stage)
            if cached:
                logger.info(
                    f"Using cached scouting report for "
                    f"{player.value} vs {opponent.value} on {stage.value}"
                )
                if progress_callback:
                    progress_callback(1, 1, "Loaded from cache")
                return cached

        # Check calculator availability
        if not self.calculator.is_available():
            logger.warning("Calculator not available, returning empty report")
            return MatchupScoutingReport(
                player=player,
                opponent=opponent,
                stage=stage,
                generated_at=datetime.now(),
                calculator_verified=False,
            )

        # Calculate total queries for progress tracking
        player_moves = self.get_kill_moves(player)
        opponent_moves = self.get_kill_moves(opponent)
        total_queries = len(player_moves) + len(opponent_moves)
        current_query = 0

        def update_progress(description: str) -> None:
            nonlocal current_query
            current_query += 1
            if progress_callback:
                progress_callback(current_query, total_queries, description)

        # Calculate YOUR kill options
        logger.info(f"Calculating kill thresholds for {player.value}...")
        player_kills = await self._calculate_kill_thresholds(
            attacker=player,
            victim=opponent,
            stage=stage,
            moves=player_moves,
            progress_fn=lambda move: update_progress(f"Your {move}"),
        )

        # Calculate THEIR kill options
        logger.info(f"Calculating kill thresholds for {opponent.value}...")
        opponent_kills = await self._calculate_kill_thresholds(
            attacker=opponent,
            victim=player,
            stage=stage,
            moves=opponent_moves,
            progress_fn=lambda move: update_progress(f"Their {move}"),
        )

        # Build report
        report = MatchupScoutingReport(
            player=player,
            opponent=opponent,
            stage=stage,
            generated_at=datetime.now(),
            calculator_verified=True,
            kill_moves=sorted(player_kills, key=lambda k: k.kill_percent_no_di),
            opponent_kill_moves=sorted(
                opponent_kills, key=lambda k: k.kill_percent_no_di
            ),
            kill_confirms=[],  # TODO: Phase 2
            cc_windows=[],  # TODO: Phase 2
        )

        # Cache for future use
        self.cache.set(report)
        logger.info(
            f"Scouting report generated and cached for "
            f"{player.value} vs {opponent.value} on {stage.value}"
        )

        return report

    async def _calculate_kill_thresholds(
        self,
        attacker: Character,
        victim: Character,
        stage: Stage,
        moves: list[str],
        progress_fn: Callable[[str], None] | None = None,
    ) -> list[KillThreshold]:
        """Calculate kill percent for each move.

        Args:
            attacker: Attacking character
            victim: Character being hit
            stage: Stage
            moves: List of move names to check
            progress_fn: Optional progress callback per move

        Returns:
            List of KillThreshold for moves that kill by MAX_KILL_PERCENT
        """
        results = []

        for move in moves:
            if progress_fn:
                progress_fn(move)

            try:
                kill_data = await self.calculator.find_kill_percent(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    stage=stage,
                )

                if kill_data and kill_data.kill_percent_no_di <= self.MAX_KILL_PERCENT:
                    results.append(
                        KillThreshold(
                            move=move,
                            kill_percent_no_di=kill_data.kill_percent_no_di,
                            kill_percent_optimal_di=kill_data.kill_percent_optimal_di,
                            optimal_di_angle=kill_data.optimal_di_angle,
                        )
                    )
                    logger.debug(
                        f"{attacker.value} {move} kills {victim.value} at "
                        f"{kill_data.kill_percent_no_di}% (no DI), "
                        f"{kill_data.kill_percent_optimal_di}% (optimal DI)"
                    )
                elif kill_data:
                    logger.debug(
                        f"{attacker.value} {move} doesn't kill {victim.value} "
                        f"until {kill_data.kill_percent_no_di}% (above threshold)"
                    )
                else:
                    logger.debug(
                        f"No kill data for {attacker.value} {move} vs {victim.value}"
                    )

            except Exception as e:
                logger.warning(f"Failed to get kill percent for {move}: {e}")

        return results

    def generate_sync(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
        force_refresh: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> MatchupScoutingReport:
        """Synchronous wrapper for generate().

        Note: This creates a new event loop. For integration with
        async code, use generate() directly.
        """
        return asyncio.run(
            self.generate(player, opponent, stage, force_refresh, progress_callback)
        )

    async def get_or_generate(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> MatchupScoutingReport:
        """Get cached report or generate if not available.

        This is the primary method for use in analysis - it returns
        cached data instantly if available, otherwise generates.
        """
        cached = self.cache.get(player, opponent, stage)
        if cached:
            return cached
        return await self.generate(player, opponent, stage)

    def get_or_generate_sync(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> MatchupScoutingReport:
        """Synchronous wrapper for get_or_generate()."""
        cached = self.cache.get(player, opponent, stage)
        if cached:
            return cached
        return self.generate_sync(player, opponent, stage)

    def is_cached(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> bool:
        """Check if a report is already cached."""
        return self.cache.exists(player, opponent, stage)

    async def generate_batch(
        self,
        matchups: list[tuple[Character, Character, Stage]],
        force_refresh: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> list[MatchupScoutingReport]:
        """Generate multiple scouting reports.

        Useful for pre-generating common matchups.

        Args:
            matchups: List of (player, opponent, stage) tuples
            force_refresh: If True, regenerate even if cached
            progress_callback: Progress callback for overall batch

        Returns:
            List of MatchupScoutingReport in same order as input
        """
        results = []
        total = len(matchups)

        for i, (player, opponent, stage) in enumerate(matchups):
            if progress_callback:
                progress_callback(
                    i,
                    total,
                    f"{player.value} vs {opponent.value} on {stage.value}",
                )

            report = await self.generate(
                player, opponent, stage, force_refresh=force_refresh
            )
            results.append(report)

        if progress_callback:
            progress_callback(total, total, "Complete")

        return results


# Module-level convenience functions
_default_generator: ScoutingReportGenerator | None = None


def get_scouting_generator() -> ScoutingReportGenerator:
    """Get the default scouting report generator."""
    global _default_generator
    if _default_generator is None:
        _default_generator = ScoutingReportGenerator()
    return _default_generator


def get_scouting_report(
    player: Character,
    opponent: Character,
    stage: Stage,
) -> MatchupScoutingReport:
    """Convenience function to get or generate a scouting report."""
    return get_scouting_generator().get_or_generate_sync(player, opponent, stage)
