"""Percent milestone tracking during game analysis.

Tracks when key kill thresholds are crossed during a game,
generating events and insights based on scouting report data.
"""

from dataclasses import dataclass, field
from enum import Enum

from mra.calculator.models import Character, Stage
from mra.scouting.generator import ScoutingReportGenerator
from mra.scouting.report import KillThreshold, MatchupScoutingReport


class MilestoneType(Enum):
    """Types of percent milestones."""

    # Offensive milestones (opponent's percent)
    KILL_OPTION_AVAILABLE = "kill_option_available"  # A kill move now works
    GUARANTEED_KILL_AVAILABLE = "guaranteed_kill_available"  # Kill even with DI
    KILL_CONFIRM_AVAILABLE = "kill_confirm_available"  # A kill confirm now works

    # Defensive milestones (player's percent)
    ENTERED_DANGER_ZONE = "entered_danger_zone"  # Opponent can now kill you
    ENTERED_CRITICAL_ZONE = "entered_critical_zone"  # Die even with optimal DI
    EXITED_SAFE_ZONE = "exited_safe_zone"  # First kill threat becomes active


@dataclass
class MilestoneEvent:
    """A milestone event that occurred during the game."""

    type: MilestoneType
    frame: int
    percent: float
    description: str

    # Associated move/confirm that triggered this milestone
    move: str | None = None
    kill_threshold: KillThreshold | None = None

    # Whether this is about player (offensive) or opponent (defensive)
    is_offensive: bool = True  # True = opponent's %, False = player's %

    # Priority for insights (higher = more important)
    priority: float = 1.0

    def to_timestamp(self) -> str:
        """Convert frame to timestamp string."""
        total_seconds = self.frame / 60.0
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:05.2f}"


@dataclass
class MilestoneTrackerState:
    """Tracks what milestones have been triggered for a stock."""

    # Offensive milestones triggered (by move name)
    kill_options_triggered: set[str] = field(default_factory=set)
    guaranteed_kills_triggered: set[str] = field(default_factory=set)

    # Defensive milestones triggered
    danger_zone_entered: bool = False
    critical_zone_entered: bool = False
    safe_zone_exited: bool = False

    def reset(self) -> None:
        """Reset state for new stock."""
        self.kill_options_triggered.clear()
        self.guaranteed_kills_triggered.clear()
        self.danger_zone_entered = False
        self.critical_zone_entered = False
        self.safe_zone_exited = False


class MilestoneTracker:
    """Tracks percent milestones during game analysis.

    Uses scouting report data to identify when key kill thresholds
    are crossed during a game.
    """

    def __init__(
        self,
        scouting_report: MatchupScoutingReport | None = None,
        generator: ScoutingReportGenerator | None = None,
    ):
        """Initialize milestone tracker.

        Args:
            scouting_report: Pre-generated scouting report to use
            generator: Generator for creating reports on demand
        """
        self.scouting_report = scouting_report
        self.generator = generator or ScoutingReportGenerator()

        # State tracking per stock
        self._player_state = MilestoneTrackerState()
        self._opponent_state = MilestoneTrackerState()

        # Collected events
        self.events: list[MilestoneEvent] = []

        # Tracking previous percents to detect crossings
        self._last_player_percent: float = 0.0
        self._last_opponent_percent: float = 0.0
        self._last_player_stocks: int = 4
        self._last_opponent_stocks: int = 4

    def load_report(
        self,
        player: Character,
        opponent: Character,
        stage: Stage,
    ) -> bool:
        """Load or generate scouting report for matchup.

        Args:
            player: Player's character
            opponent: Opponent's character
            stage: Stage

        Returns:
            True if report was loaded successfully
        """
        try:
            self.scouting_report = self.generator.get_or_generate_sync(
                player, opponent, stage
            )
            return self.scouting_report.calculator_verified
        except Exception:
            return False

    def reset(self) -> None:
        """Reset tracker for new game."""
        self._player_state.reset()
        self._opponent_state.reset()
        self.events.clear()
        self._last_player_percent = 0.0
        self._last_opponent_percent = 0.0
        self._last_player_stocks = 4
        self._last_opponent_stocks = 4

    def process_frame(
        self,
        frame: int,
        player_percent: float,
        opponent_percent: float,
        player_stocks: int,
        opponent_stocks: int,
    ) -> list[MilestoneEvent]:
        """Process a frame and check for milestone crossings.

        Args:
            frame: Current frame number
            player_percent: Player's current damage percent
            opponent_percent: Opponent's current damage percent
            player_stocks: Player's current stock count
            opponent_stocks: Opponent's current stock count

        Returns:
            List of milestone events triggered this frame
        """
        if not self.scouting_report:
            return []

        new_events: list[MilestoneEvent] = []

        # Check for stock loss (reset state)
        if player_stocks < self._last_player_stocks:
            self._player_state.reset()
            self._last_player_percent = 0.0

        if opponent_stocks < self._last_opponent_stocks:
            self._opponent_state.reset()
            self._last_opponent_percent = 0.0

        # Check offensive milestones (opponent's percent increased)
        if opponent_percent > self._last_opponent_percent:
            new_events.extend(
                self._check_offensive_milestones(frame, opponent_percent)
            )

        # Check defensive milestones (player's percent increased)
        if player_percent > self._last_player_percent:
            new_events.extend(
                self._check_defensive_milestones(frame, player_percent)
            )

        # Update state
        self._last_player_percent = player_percent
        self._last_opponent_percent = opponent_percent
        self._last_player_stocks = player_stocks
        self._last_opponent_stocks = opponent_stocks

        # Add to collected events
        self.events.extend(new_events)

        return new_events

    def _check_offensive_milestones(
        self, frame: int, opponent_percent: float
    ) -> list[MilestoneEvent]:
        """Check for offensive milestones (your kill options).

        Args:
            frame: Current frame
            opponent_percent: Opponent's current percent

        Returns:
            List of new milestone events
        """
        events: list[MilestoneEvent] = []
        report = self.scouting_report

        if not report:
            return events

        # Check each kill move
        for kill_move in report.kill_moves:
            move_name = kill_move.move

            # Check kill option (no DI)
            if (
                move_name not in self._opponent_state.kill_options_triggered
                and opponent_percent >= kill_move.kill_percent_no_di
                and self._last_opponent_percent < kill_move.kill_percent_no_di
            ):
                self._opponent_state.kill_options_triggered.add(move_name)
                events.append(
                    MilestoneEvent(
                        type=MilestoneType.KILL_OPTION_AVAILABLE,
                        frame=frame,
                        percent=opponent_percent,
                        description=f"{move_name} now kills at {kill_move.kill_percent_no_di}%",
                        move=move_name,
                        kill_threshold=kill_move,
                        is_offensive=True,
                        priority=self._calculate_priority(kill_move, is_guaranteed=False),
                    )
                )

            # Check guaranteed kill (with optimal DI)
            if (
                move_name not in self._opponent_state.guaranteed_kills_triggered
                and opponent_percent >= kill_move.kill_percent_optimal_di
                and self._last_opponent_percent < kill_move.kill_percent_optimal_di
            ):
                self._opponent_state.guaranteed_kills_triggered.add(move_name)
                events.append(
                    MilestoneEvent(
                        type=MilestoneType.GUARANTEED_KILL_AVAILABLE,
                        frame=frame,
                        percent=opponent_percent,
                        description=(
                            f"{move_name} now kills even with DI "
                            f"at {kill_move.kill_percent_optimal_di}%"
                        ),
                        move=move_name,
                        kill_threshold=kill_move,
                        is_offensive=True,
                        priority=self._calculate_priority(kill_move, is_guaranteed=True),
                    )
                )

        return events

    def _check_defensive_milestones(
        self, frame: int, player_percent: float
    ) -> list[MilestoneEvent]:
        """Check for defensive milestones (opponent's kill options).

        Args:
            frame: Current frame
            player_percent: Player's current percent

        Returns:
            List of new milestone events
        """
        events: list[MilestoneEvent] = []
        report = self.scouting_report

        if not report:
            return events

        # Check danger zone (first kill threat)
        if (
            not self._player_state.danger_zone_entered
            and player_percent >= report.danger_percent
            and self._last_player_percent < report.danger_percent
        ):
            self._player_state.danger_zone_entered = True

            # Find which move created the threat
            threat_moves = [
                k for k in report.opponent_kill_moves
                if k.kill_percent_no_di <= player_percent
            ]
            threat_move = threat_moves[0] if threat_moves else None

            events.append(
                MilestoneEvent(
                    type=MilestoneType.ENTERED_DANGER_ZONE,
                    frame=frame,
                    percent=player_percent,
                    description=(
                        f"DANGER: Opponent can now kill with "
                        f"{threat_move.move if threat_move else 'kill moves'}"
                    ),
                    move=threat_move.move if threat_move else None,
                    kill_threshold=threat_move,
                    is_offensive=False,
                    priority=3.0,  # High priority - survival awareness
                )
            )

        # Check critical zone (die even with optimal DI)
        if (
            not self._player_state.critical_zone_entered
            and player_percent >= report.critical_percent
            and self._last_player_percent < report.critical_percent
        ):
            self._player_state.critical_zone_entered = True

            # Find critical threats
            critical_moves = [
                k for k in report.opponent_kill_moves
                if k.kill_percent_optimal_di <= player_percent
            ]
            critical_move = critical_moves[0] if critical_moves else None

            events.append(
                MilestoneEvent(
                    type=MilestoneType.ENTERED_CRITICAL_ZONE,
                    frame=frame,
                    percent=player_percent,
                    description=(
                        f"CRITICAL: "
                        f"{critical_move.move if critical_move else 'Kill moves'} "
                        f"will kill even with DI"
                    ),
                    move=critical_move.move if critical_move else None,
                    kill_threshold=critical_move,
                    is_offensive=False,
                    priority=4.0,  # Highest priority
                )
            )

        return events

    def _calculate_priority(
        self, kill_threshold: KillThreshold, is_guaranteed: bool
    ) -> float:
        """Calculate priority for a kill option milestone.

        Earlier kill options and guaranteed kills get higher priority.
        """
        base_priority = 2.0 if is_guaranteed else 1.0

        # Earlier kill percents are more significant
        if kill_threshold.kill_percent_no_di < 80:
            base_priority += 1.0
        elif kill_threshold.kill_percent_no_di < 100:
            base_priority += 0.5

        return base_priority

    def get_active_kill_options(self, opponent_percent: float) -> list[KillThreshold]:
        """Get kill moves that work at current percent.

        Args:
            opponent_percent: Opponent's current percent

        Returns:
            List of kill moves that kill at this percent (no DI)
        """
        if not self.scouting_report:
            return []
        return self.scouting_report.get_kill_options_at_percent(opponent_percent)

    def get_guaranteed_kills(self, opponent_percent: float) -> list[KillThreshold]:
        """Get kill moves that are guaranteed at current percent.

        Args:
            opponent_percent: Opponent's current percent

        Returns:
            List of kill moves that kill even with optimal DI
        """
        if not self.scouting_report:
            return []
        return self.scouting_report.get_guaranteed_kill_options(opponent_percent)

    def get_current_threats(self, player_percent: float) -> list[KillThreshold]:
        """Get opponent kill moves that threaten at current percent.

        Args:
            player_percent: Player's current percent

        Returns:
            List of opponent kill moves that can kill you
        """
        if not self.scouting_report:
            return []
        return self.scouting_report.get_threats_at_percent(player_percent)

    def is_in_danger_zone(self, player_percent: float) -> bool:
        """Check if player is in danger zone (can be killed)."""
        if not self.scouting_report:
            return False
        return player_percent >= self.scouting_report.danger_percent

    def is_in_critical_zone(self, player_percent: float) -> bool:
        """Check if player is in critical zone (dies with any DI)."""
        if not self.scouting_report:
            return False
        return player_percent >= self.scouting_report.critical_percent

    def get_summary(self) -> dict:
        """Get summary of milestones triggered during the game.

        Returns:
            Dictionary with milestone counts and key events
        """
        offensive_events = [e for e in self.events if e.is_offensive]
        defensive_events = [e for e in self.events if not e.is_offensive]

        return {
            "total_milestones": len(self.events),
            "kill_options_unlocked": len(
                [e for e in offensive_events if e.type == MilestoneType.KILL_OPTION_AVAILABLE]
            ),
            "guaranteed_kills_unlocked": len(
                [e for e in offensive_events if e.type == MilestoneType.GUARANTEED_KILL_AVAILABLE]
            ),
            "danger_zone_entries": len(
                [e for e in defensive_events if e.type == MilestoneType.ENTERED_DANGER_ZONE]
            ),
            "critical_zone_entries": len(
                [e for e in defensive_events if e.type == MilestoneType.ENTERED_CRITICAL_ZONE]
            ),
            "key_offensive_events": sorted(
                offensive_events, key=lambda e: e.priority, reverse=True
            )[:5],
            "key_defensive_events": sorted(
                defensive_events, key=lambda e: e.priority, reverse=True
            )[:5],
        }


# Module-level convenience functions
_default_tracker: MilestoneTracker | None = None


def get_milestone_tracker() -> MilestoneTracker:
    """Get the default milestone tracker."""
    global _default_tracker
    if _default_tracker is None:
        _default_tracker = MilestoneTracker()
    return _default_tracker


def create_milestone_tracker(
    player: Character,
    opponent: Character,
    stage: Stage,
) -> MilestoneTracker:
    """Create a milestone tracker pre-loaded with scouting report.

    Args:
        player: Player's character
        opponent: Opponent's character
        stage: Stage

    Returns:
        MilestoneTracker with loaded scouting report
    """
    tracker = MilestoneTracker()
    tracker.load_report(player, opponent, stage)
    return tracker
