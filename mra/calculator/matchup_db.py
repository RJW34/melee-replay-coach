"""Pre-computed matchup database system.

This module provides:
- Complete matchup data pre-generation
- JSON storage for instant lookup
- CLI integration for cache warming

Pre-computing matchup data eliminates cold-start latency and enables
instant analysis without browser queries.
"""

import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.calculator.models import Character, Stage

logger = logging.getLogger(__name__)


# Common kill moves per character
KILL_MOVES: dict[str, list[str]] = {
    "fox": ["usmash", "uair", "bair", "dsmash", "fsmash"],
    "falco": ["dair", "bair", "fsmash", "dsmash", "usmash"],
    "marth": ["fsmash", "dair", "bair", "uair", "dtilt", "usmash"],
    "sheik": ["fair", "bair", "uair", "fsmash", "usmash", "dsmash"],
    "falcon": ["knee", "stomp", "uair", "bair", "fsmash", "usmash"],
    "puff": ["rest", "bair", "fsmash", "usmash"],
    "peach": ["fsmash", "usmash", "dsmash", "bair", "fair", "nair"],
    "icies": ["fsmash", "dsmash", "bair", "uair"],
}

# Moves that can be crouch cancelled
CC_MOVES: dict[str, list[str]] = {
    "fox": ["nair", "bair", "uair", "ftilt", "dtilt", "fsmash", "dsmash"],
    "falco": ["nair", "bair", "dair", "ftilt", "dtilt", "fsmash", "dsmash"],
    "marth": ["nair", "fair", "dtilt", "ftilt", "fsmash"],
    "sheik": ["fair", "nair", "ftilt", "dtilt"],
    "falcon": ["nair", "stomp", "knee", "ftilt", "dtilt"],
    "puff": ["bair", "fair", "pound"],
    "peach": ["nair", "fair", "bair", "ftilt", "dsmash"],
    "icies": ["nair", "fair", "bair", "ftilt", "dsmash"],
}

# Default stages for matchup generation
DEFAULT_STAGES = [
    Stage.BATTLEFIELD,
    Stage.FINAL_DESTINATION,
    Stage.YOSHIS_STORY,
    Stage.DREAMLAND,
    Stage.FOUNTAIN_OF_DREAMS,
]


@dataclass
class KillMoveData:
    """Kill data for a specific move."""
    move: str
    kill_percent_no_di: int
    kill_percent_optimal_di: int
    optimal_di_angle: float
    kill_direction: str


@dataclass
class DIRecommendation:
    """DI recommendation for a move at a percent range."""
    move: str
    percent: int
    survival_di_angle: float
    kills_without_di: bool
    kills_with_optimal_di: bool


@dataclass
class CCBreakpoint:
    """Crouch cancel breakpoint for a move."""
    move: str
    max_cc_percent: int


@dataclass
class MatchupData:
    """Complete pre-computed data for a matchup."""
    player: str
    opponent: str
    stage: str

    # Kill data (player's kill moves vs opponent)
    player_kill_moves: list[KillMoveData] = field(default_factory=list)

    # Kill data (opponent's kill moves vs player)
    opponent_kill_moves: list[KillMoveData] = field(default_factory=list)

    # DI recommendations (for player getting hit)
    di_recommendations: list[DIRecommendation] = field(default_factory=list)

    # CC breakpoints (opponent moves player can CC)
    cc_breakpoints: list[CCBreakpoint] = field(default_factory=list)

    # Metadata
    generated_at: str = ""
    calculator_version: str = "1.0"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "player": self.player,
            "opponent": self.opponent,
            "stage": self.stage,
            "player_kill_moves": [asdict(m) for m in self.player_kill_moves],
            "opponent_kill_moves": [asdict(m) for m in self.opponent_kill_moves],
            "di_recommendations": [asdict(r) for r in self.di_recommendations],
            "cc_breakpoints": [asdict(b) for b in self.cc_breakpoints],
            "generated_at": self.generated_at,
            "calculator_version": self.calculator_version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MatchupData":
        """Create from dictionary."""
        return cls(
            player=data["player"],
            opponent=data["opponent"],
            stage=data["stage"],
            player_kill_moves=[KillMoveData(**m) for m in data.get("player_kill_moves", [])],
            opponent_kill_moves=[KillMoveData(**m) for m in data.get("opponent_kill_moves", [])],
            di_recommendations=[DIRecommendation(**r) for r in data.get("di_recommendations", [])],
            cc_breakpoints=[CCBreakpoint(**b) for b in data.get("cc_breakpoints", [])],
            generated_at=data.get("generated_at", ""),
            calculator_version=data.get("calculator_version", "1.0"),
        )


class MatchupDatabaseGenerator:
    """Generates pre-computed matchup databases."""

    # Percent step for DI recommendations
    PERCENT_STEP = 10
    MAX_PERCENT = 200

    def __init__(
        self,
        calculator: "CalculatorInterface",
        output_dir: Optional[Path] = None,
    ):
        """Initialize generator.

        Args:
            calculator: Calculator for queries
            output_dir: Directory for matchup files (default: .mra/matchup_data/)
        """
        self.calculator = calculator
        self.output_dir = output_dir or Path(".mra/matchup_data")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_matchup(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> MatchupData:
        """Generate complete matchup data.

        Args:
            player: Player character
            opponent: Opponent character
            stage: Stage

        Returns:
            Complete MatchupData
        """
        logger.info(f"Generating matchup: {player.value} vs {opponent.value} on {stage.value}")

        data = MatchupData(
            player=player.value,
            opponent=opponent.value,
            stage=stage.value,
            generated_at=datetime.now().isoformat(),
        )

        # Generate player kill move data
        player_kills = KILL_MOVES.get(player.value, [])
        for move in player_kills:
            kill_data = await self._compute_kill_data(player, opponent, move, stage)
            if kill_data:
                data.player_kill_moves.append(kill_data)

        # Generate opponent kill move data
        opponent_kills = KILL_MOVES.get(opponent.value, [])
        for move in opponent_kills:
            kill_data = await self._compute_kill_data(opponent, player, move, stage)
            if kill_data:
                data.opponent_kill_moves.append(kill_data)

        # Generate DI recommendations for opponent moves
        for move in opponent_kills:
            for percent in range(0, self.MAX_PERCENT, self.PERCENT_STEP):
                di_rec = await self._compute_di_recommendation(
                    opponent, player, move, percent, stage
                )
                if di_rec:
                    data.di_recommendations.append(di_rec)

        # Generate CC breakpoints for opponent moves
        cc_moves = CC_MOVES.get(opponent.value, [])
        for move in cc_moves:
            breakpoint = await self._compute_cc_breakpoint(opponent, player, move, stage)
            if breakpoint:
                data.cc_breakpoints.append(breakpoint)

        return data

    async def _compute_kill_data(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
    ) -> Optional[KillMoveData]:
        """Compute kill data for a move."""
        try:
            result = await self.calculator.find_kill_percent(
                attacker, victim, move, stage
            )
            if result:
                return KillMoveData(
                    move=move,
                    kill_percent_no_di=result.kill_percent_no_di,
                    kill_percent_optimal_di=result.kill_percent_optimal_di,
                    optimal_di_angle=result.optimal_di_angle,
                    kill_direction="up",  # Would need more logic to determine
                )
        except Exception as e:
            logger.warning(f"Failed to compute kill data for {move}: {e}")
        return None

    async def _compute_di_recommendation(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> Optional[DIRecommendation]:
        """Compute DI recommendation for a situation."""
        try:
            from mra.calculator.models import CalculatorQuery

            # Query without DI
            no_di_result = await self.calculator.query(CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
            ))

            # Get optimal DI angle
            optimal_angle = await self.calculator.get_optimal_di(
                attacker, victim, move, percent, stage
            )

            if no_di_result and optimal_angle is not None:
                # Query with optimal DI
                optimal_result = await self.calculator.query(CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=percent,
                    stage=stage,
                    di_angle=optimal_angle,
                ))

                return DIRecommendation(
                    move=move,
                    percent=percent,
                    survival_di_angle=optimal_angle,
                    kills_without_di=no_di_result.kills,
                    kills_with_optimal_di=optimal_result.kills if optimal_result else False,
                )
        except Exception as e:
            logger.debug(f"Failed to compute DI for {move} at {percent}%: {e}")
        return None

    async def _compute_cc_breakpoint(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
    ) -> Optional[CCBreakpoint]:
        """Compute CC breakpoint for a move using binary search."""
        try:
            from mra.calculator.models import CalculatorQuery

            low, high = 0, 100
            last_effective = 0

            while low <= high:
                mid = (low + high) // 2

                # Query with CC
                cc_result = await self.calculator.query(CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    crouch_cancel=True,
                ))

                # Query without CC
                no_cc_result = await self.calculator.query(CalculatorQuery(
                    attacker=attacker,
                    victim=victim,
                    move=move,
                    percent=mid,
                    stage=stage,
                    crouch_cancel=False,
                ))

                if cc_result and no_cc_result:
                    hitstun_diff = no_cc_result.hitstun_frames - cc_result.hitstun_frames

                    if hitstun_diff >= 5:  # CC is effective
                        last_effective = mid
                        low = mid + 1
                    else:
                        high = mid - 1
                else:
                    high = mid - 1

            if last_effective > 0:
                return CCBreakpoint(move=move, max_cc_percent=last_effective)

        except Exception as e:
            logger.debug(f"Failed to compute CC breakpoint for {move}: {e}")
        return None

    def save_matchup(self, data: MatchupData) -> Path:
        """Save matchup data to JSON file.

        Args:
            data: Matchup data to save

        Returns:
            Path to saved file
        """
        filename = f"{data.player}_vs_{data.opponent}_{data.stage}.json"
        filepath = self.output_dir / filename

        with open(filepath, "w") as f:
            json.dump(data.to_dict(), f, indent=2)

        logger.info(f"Saved matchup data to {filepath}")
        return filepath

    def load_matchup(
        self,
        player: str,
        opponent: str,
        stage: str,
    ) -> Optional[MatchupData]:
        """Load matchup data from JSON file.

        Args:
            player: Player character
            opponent: Opponent character
            stage: Stage

        Returns:
            MatchupData or None if not found
        """
        filename = f"{player}_vs_{opponent}_{stage}.json"
        filepath = self.output_dir / filename

        if not filepath.exists():
            return None

        try:
            with open(filepath) as f:
                data = json.load(f)
            return MatchupData.from_dict(data)
        except Exception as e:
            logger.warning(f"Failed to load matchup data: {e}")
            return None


class MatchupDatabase:
    """Interface for accessing pre-computed matchup data."""

    def __init__(self, data_dir: Optional[Path] = None):
        """Initialize database.

        Args:
            data_dir: Directory containing matchup JSON files
        """
        self.data_dir = data_dir or Path(".mra/matchup_data")
        self._cache: dict[str, MatchupData] = {}

    def _cache_key(self, player: str, opponent: str, stage: str) -> str:
        """Generate cache key."""
        return f"{player}_{opponent}_{stage}"

    def get_matchup(
        self,
        player: str,
        opponent: str,
        stage: str,
    ) -> Optional[MatchupData]:
        """Get matchup data.

        Args:
            player: Player character
            opponent: Opponent character
            stage: Stage

        Returns:
            MatchupData or None if not available
        """
        key = self._cache_key(player, opponent, stage)

        # Check memory cache
        if key in self._cache:
            return self._cache[key]

        # Try to load from disk
        filename = f"{player}_vs_{opponent}_{stage}.json"
        filepath = self.data_dir / filename

        if filepath.exists():
            try:
                with open(filepath) as f:
                    data = json.load(f)
                matchup = MatchupData.from_dict(data)
                self._cache[key] = matchup
                return matchup
            except Exception as e:
                logger.warning(f"Failed to load matchup: {e}")

        return None

    def get_kill_percent(
        self,
        attacker: str,
        victim: str,
        move: str,
        stage: str,
        with_di: bool = False,
    ) -> Optional[int]:
        """Get kill percent for a move.

        Args:
            attacker: Attacking character
            victim: Victim character
            move: Move name
            stage: Stage
            with_di: Whether to return percent with optimal DI

        Returns:
            Kill percent or None if not available
        """
        matchup = self.get_matchup(attacker, victim, stage)
        if not matchup:
            return None

        for kill_move in matchup.player_kill_moves:
            if kill_move.move == move:
                if with_di:
                    return kill_move.kill_percent_optimal_di
                return kill_move.kill_percent_no_di

        return None

    def get_optimal_di(
        self,
        attacker: str,
        victim: str,
        move: str,
        percent: int,
        stage: str,
    ) -> Optional[float]:
        """Get optimal DI angle.

        Args:
            attacker: Attacking character
            victim: Victim character
            move: Move name
            percent: Damage percent
            stage: Stage

        Returns:
            Optimal DI angle or None
        """
        matchup = self.get_matchup(victim, attacker, stage)
        if not matchup:
            return None

        # Find closest percent
        closest_rec = None
        closest_diff = float('inf')

        for rec in matchup.di_recommendations:
            if rec.move == move:
                diff = abs(rec.percent - percent)
                if diff < closest_diff:
                    closest_diff = diff
                    closest_rec = rec

        if closest_rec:
            return closest_rec.survival_di_angle

        return None

    def get_cc_breakpoint(
        self,
        attacker: str,
        victim: str,
        move: str,
        stage: str,
    ) -> Optional[int]:
        """Get CC breakpoint for a move.

        Args:
            attacker: Attacking character
            victim: Victim character
            move: Move name
            stage: Stage

        Returns:
            Max CC percent or None
        """
        matchup = self.get_matchup(victim, attacker, stage)
        if not matchup:
            return None

        for bp in matchup.cc_breakpoints:
            if bp.move == move:
                return bp.max_cc_percent

        return None

    def list_available_matchups(self) -> list[tuple[str, str, str]]:
        """List all available matchups.

        Returns:
            List of (player, opponent, stage) tuples
        """
        matchups = []
        if self.data_dir.exists():
            for filepath in self.data_dir.glob("*.json"):
                parts = filepath.stem.split("_vs_")
                if len(parts) == 2:
                    player = parts[0]
                    rest = parts[1].rsplit("_", 1)
                    if len(rest) == 2:
                        opponent, stage = rest
                        matchups.append((player, opponent, stage))
        return matchups


async def generate_all_matchups(
    calculator: "CalculatorInterface",
    characters: Optional[list[str]] = None,
    stages: Optional[list[Stage]] = None,
    output_dir: Optional[Path] = None,
) -> int:
    """Generate matchup data for all character combinations.

    Args:
        calculator: Calculator for queries
        characters: Characters to generate (default: top tiers)
        stages: Stages to generate (default: tournament legal)
        output_dir: Output directory

    Returns:
        Number of matchups generated
    """
    if characters is None:
        characters = ["fox", "falco", "marth", "sheik", "falcon", "puff", "peach"]

    if stages is None:
        stages = DEFAULT_STAGES

    generator = MatchupDatabaseGenerator(calculator, output_dir)
    count = 0

    for player_name in characters:
        for opponent_name in characters:
            for stage in stages:
                try:
                    player = Character(player_name)
                    opponent = Character(opponent_name)

                    data = await generator.generate_matchup(player, opponent, stage)
                    generator.save_matchup(data)
                    count += 1

                    logger.info(
                        f"Generated {count}: {player_name} vs {opponent_name} on {stage.value}"
                    )
                except Exception as e:
                    logger.error(f"Failed to generate matchup: {e}")

    return count
