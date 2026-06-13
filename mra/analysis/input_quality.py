"""Controller input quality analyzer.

This module scrutinizes player controller inputs including:
- Stick coordinates and movement patterns
- DI quality during hitstun
- SDI (Smash DI) detection and effectiveness
- L-cancel timing precision
- Dash dance and movement patterns

Includes DIAnalyzer class that can use the calculator for precise DI grading.
"""

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface, Character, Stage
    from mra.knowledge.loader import KnowledgeBase

from mra.parsing.action_states import (
    ActionState,
    is_in_hitstun,
)
from mra.parsing.types import ParsedGame


class DIQuality(str, Enum):
    """Quality rating for DI input."""

    NONE = "none"  # No DI (stick near neutral)
    WEAK = "weak"  # Stick not fully extended
    GOOD = "good"  # Strong DI but suboptimal direction
    OPTIMAL = "optimal"  # Correct direction and full magnitude


@dataclass
class DIAnalysis:
    """Analysis of DI during a single hitstun event."""

    start_frame: int
    end_frame: int
    duration: int

    # Stick inputs during hitstun
    avg_stick_x: float
    avg_stick_y: float
    max_magnitude: float
    avg_magnitude: float

    # Quality assessment
    quality: DIQuality
    optimal_direction: Optional[tuple[float, float]] = None

    # SDI detection
    sdi_inputs: int = 0  # Number of SDI inputs detected
    sdi_effective: bool = False

    def to_dict(self) -> dict:
        """Convert to dictionary for reporting."""
        return {
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "duration": self.duration,
            "avg_stick": (self.avg_stick_x, self.avg_stick_y),
            "max_magnitude": self.max_magnitude,
            "quality": self.quality.value,
            "sdi_inputs": self.sdi_inputs,
        }


@dataclass
class InputQualityStats:
    """Aggregate statistics for input quality."""

    # DI stats
    total_hitstun_events: int = 0
    di_quality_counts: dict[DIQuality, int] = field(default_factory=dict)
    avg_di_magnitude: float = 0.0

    # SDI stats
    total_sdi_inputs: int = 0
    avg_sdi_per_hitstun: float = 0.0

    # Movement stats
    dash_dance_instances: int = 0
    avg_dash_dance_length: float = 0.0

    # L-cancel stats (from triggers)
    early_lcancels: int = 0  # Pressed too early
    late_lcancels: int = 0  # Pressed too late
    perfect_lcancels: int = 0  # Optimal timing

    def di_quality_rate(self, quality: DIQuality) -> float:
        """Get percentage of DI events at given quality level."""
        if self.total_hitstun_events == 0:
            return 0.0
        return self.di_quality_counts.get(quality, 0) / self.total_hitstun_events * 100


@dataclass
class InputEvent:
    """A notable input event for review."""

    frame: int
    event_type: str
    description: str
    stick_x: float
    stick_y: float
    severity: float  # 0-1, how notable this is

    def to_timestamp(self) -> str:
        """Convert frame to timestamp."""
        if self.frame < 0:
            return "countdown"
        total_seconds = self.frame / 60.0
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:05.2f}"


class InputQualityAnalyzer:
    """Analyzes controller input quality throughout a game."""

    # Thresholds
    STICK_DEAD_ZONE = 0.2  # Below this is "no input"
    WEAK_DI_THRESHOLD = 0.7  # Below this is "weak DI"
    SDI_THRESHOLD = 0.6  # Minimum magnitude for SDI
    SDI_CHANGE_THRESHOLD = 0.5  # Minimum change between frames for SDI

    def __init__(self):
        self.di_events: list[DIAnalysis] = []
        self.input_events: list[InputEvent] = []
        self.stats = InputQualityStats()

    def analyze(self, game: ParsedGame) -> InputQualityStats:
        """Analyze input quality for entire game.

        Args:
            game: Parsed game data

        Returns:
            InputQualityStats with aggregate metrics
        """
        self.di_events = []
        self.input_events = []
        self.stats = InputQualityStats()
        self.stats.di_quality_counts = {q: 0 for q in DIQuality}

        # Analyze DI during hitstun
        self._analyze_hitstun_di(game)

        # Analyze movement patterns
        self._analyze_movement_patterns(game)

        return self.stats

    def _analyze_hitstun_di(self, game: ParsedGame) -> None:
        """Analyze DI quality during hitstun events."""
        in_hitstun = False
        hitstun_start = 0
        hitstun_sticks: list[tuple[float, float]] = []

        for idx, frame in enumerate(game.frames):
            player = frame.player
            controller = player.controller
            currently_in_hitstun = is_in_hitstun(player.action_state)

            if currently_in_hitstun and not in_hitstun:
                # Entered hitstun
                in_hitstun = True
                hitstun_start = idx
                hitstun_sticks = [(controller.stick_x, controller.stick_y)]

            elif currently_in_hitstun and in_hitstun:
                # Still in hitstun - record stick
                hitstun_sticks.append((controller.stick_x, controller.stick_y))

            elif not currently_in_hitstun and in_hitstun:
                # Exited hitstun - analyze the DI
                in_hitstun = False
                if len(hitstun_sticks) >= 2:  # Need at least 2 frames
                    di_analysis = self._analyze_di_sequence(
                        game.frames[hitstun_start].frame,
                        frame.frame,
                        hitstun_sticks,
                        game,
                        hitstun_start,
                    )
                    self.di_events.append(di_analysis)
                    self.stats.total_hitstun_events += 1
                    self.stats.di_quality_counts[di_analysis.quality] += 1
                    self.stats.total_sdi_inputs += di_analysis.sdi_inputs

        # Calculate averages
        if self.di_events:
            self.stats.avg_di_magnitude = sum(
                e.avg_magnitude for e in self.di_events
            ) / len(self.di_events)
            self.stats.avg_sdi_per_hitstun = (
                self.stats.total_sdi_inputs / len(self.di_events)
            )

    def _analyze_di_sequence(
        self,
        start_frame: int,
        end_frame: int,
        sticks: list[tuple[float, float]],
        game: ParsedGame,
        start_idx: int,
    ) -> DIAnalysis:
        """Analyze a sequence of stick inputs during hitstun."""
        # Calculate statistics
        magnitudes = [math.sqrt(x * x + y * y) for x, y in sticks]
        avg_x = sum(s[0] for s in sticks) / len(sticks)
        avg_y = sum(s[1] for s in sticks) / len(sticks)
        max_mag = max(magnitudes)
        avg_mag = sum(magnitudes) / len(magnitudes)

        # Detect SDI (rapid stick changes)
        sdi_count = 0
        for i in range(1, len(sticks)):
            prev_x, prev_y = sticks[i - 1]
            curr_x, curr_y = sticks[i]
            change = math.sqrt((curr_x - prev_x) ** 2 + (curr_y - prev_y) ** 2)
            curr_mag = magnitudes[i]

            # SDI: significant change while stick is extended
            if change > self.SDI_CHANGE_THRESHOLD and curr_mag > self.SDI_THRESHOLD:
                sdi_count += 1

        # Determine DI quality
        if max_mag < self.STICK_DEAD_ZONE:
            quality = DIQuality.NONE
            # Log this as a notable event
            self.input_events.append(
                InputEvent(
                    frame=start_frame,
                    event_type="no_di",
                    description="No DI input during hitstun",
                    stick_x=avg_x,
                    stick_y=avg_y,
                    severity=0.7,
                )
            )
        elif avg_mag < self.WEAK_DI_THRESHOLD:
            quality = DIQuality.WEAK
            self.input_events.append(
                InputEvent(
                    frame=start_frame,
                    event_type="weak_di",
                    description=f"Weak DI (magnitude: {avg_mag:.2f})",
                    stick_x=avg_x,
                    stick_y=avg_y,
                    severity=0.4,
                )
            )
        else:
            # Could check optimal direction here based on knockback
            quality = DIQuality.GOOD

        return DIAnalysis(
            start_frame=start_frame,
            end_frame=end_frame,
            duration=len(sticks),
            avg_stick_x=avg_x,
            avg_stick_y=avg_y,
            max_magnitude=max_mag,
            avg_magnitude=avg_mag,
            quality=quality,
            sdi_inputs=sdi_count,
            sdi_effective=sdi_count >= 2,
        )

    def _analyze_movement_patterns(self, game: ParsedGame) -> None:
        """Analyze movement patterns like dash dancing."""
        # Track direction changes while dashing
        dash_dance_count = 0
        consecutive_direction_changes = 0
        last_direction = 0

        for idx, frame in enumerate(game.frames):
            player = frame.player
            controller = player.controller

            # Check if in dash/run state
            if player.action_state in (ActionState.DASH, ActionState.RUN):
                current_direction = 1 if controller.stick_x > 0.5 else (
                    -1 if controller.stick_x < -0.5 else 0
                )

                if current_direction != 0 and current_direction == -last_direction:
                    consecutive_direction_changes += 1
                    if consecutive_direction_changes >= 3:
                        dash_dance_count += 1
                        consecutive_direction_changes = 0

                last_direction = current_direction if current_direction != 0 else last_direction
            else:
                if consecutive_direction_changes >= 3:
                    dash_dance_count += 1
                consecutive_direction_changes = 0

        self.stats.dash_dance_instances = dash_dance_count

    def get_di_events(self) -> list[DIAnalysis]:
        """Get all analyzed DI events."""
        return self.di_events

    def get_input_events(self) -> list[InputEvent]:
        """Get notable input events for review."""
        return self.input_events

    def get_weak_di_frames(self) -> list[int]:
        """Get frames where DI was weak or missing."""
        return [
            e.start_frame
            for e in self.di_events
            if e.quality in (DIQuality.NONE, DIQuality.WEAK)
        ]


def analyze_input_quality(game: ParsedGame) -> tuple[InputQualityStats, list[InputEvent]]:
    """Convenience function to analyze input quality.

    Args:
        game: Parsed game data

    Returns:
        Tuple of (stats, notable_events)
    """
    analyzer = InputQualityAnalyzer()
    stats = analyzer.analyze(game)
    return stats, analyzer.get_input_events()


# =============================================================================
# Calculator-Enhanced DI Analysis
# =============================================================================


@dataclass
class DIAnalysisResult:
    """Result of analyzing a player's DI on a specific hit."""
    actual_di_angle: float
    grade: str  # A, B, C, D, F
    grade_explanation: str
    resulted_in_death: bool
    # Calculator-enhanced fields (None if calculator unavailable)
    optimal_di_angle: Optional[float] = None
    would_survive_with_optimal: Optional[bool] = None
    survival_percent_diff: Optional[int] = None
    calculator_verified: bool = False


class DIAnalyzer:
    """Analyze DI quality on knockback events.

    Can use the calculator for precise grading if available,
    otherwise falls back to heuristic-based grading.
    """

    def __init__(
        self,
        knowledge_base: Optional["KnowledgeBase"] = None,
        calculator: Optional["CalculatorInterface"] = None,
    ):
        """Initialize the DI analyzer.

        Args:
            knowledge_base: Knowledge base for move data lookups
            calculator: Optional calculator for precise DI grading
        """
        self.knowledge = knowledge_base
        self.calculator = calculator

    async def analyze(
        self,
        attacker: "Character",
        victim: "Character",
        move: str,
        percent: int,
        stage: "Stage",
        actual_di_angle: float,
        resulted_in_death: bool,
    ) -> DIAnalysisResult:
        """Analyze DI quality for a specific hit.

        Uses calculator if available for precise grading,
        otherwise falls back to heuristic-based grading.
        """
        if self.calculator and self.calculator.is_available():
            return await self._analyze_with_calculator(
                attacker, victim, move, percent, stage,
                actual_di_angle, resulted_in_death
            )

        return self._analyze_static(
            attacker, victim, move, percent,
            actual_di_angle, resulted_in_death
        )

    async def _analyze_with_calculator(
        self,
        attacker: "Character",
        victim: "Character",
        move: str,
        percent: int,
        stage: "Stage",
        actual_di_angle: float,
        resulted_in_death: bool,
    ) -> DIAnalysisResult:
        """Calculator-enhanced DI analysis."""
        from mra.calculator import CalculatorQuery

        query = CalculatorQuery(
            attacker=attacker,
            victim=victim,
            move=move,
            percent=percent,
            stage=stage,
        )

        comparison = await self.calculator.compare_di(query, actual_di_angle)

        if comparison is None:
            # Calculator failed, fall back to static
            return self._analyze_static(
                attacker, victim, move, percent,
                actual_di_angle, resulted_in_death
            )

        return DIAnalysisResult(
            actual_di_angle=actual_di_angle,
            grade=comparison.di_grade,
            grade_explanation=comparison.grade_explanation,
            resulted_in_death=resulted_in_death,
            optimal_di_angle=comparison.optimal_di_angle,
            would_survive_with_optimal=not comparison.optimal_would_kill,
            survival_percent_diff=comparison.survival_percent_diff,
            calculator_verified=True,
        )

    def _analyze_static(
        self,
        attacker: "Character",
        victim: "Character",
        move: str,
        percent: int,
        actual_di_angle: float,
        resulted_in_death: bool,
    ) -> DIAnalysisResult:
        """Heuristic-based DI analysis without calculator.

        Uses move launch angle from knowledge base to estimate
        optimal DI direction.
        """
        # Get move data from knowledge base
        move_data = None
        if self.knowledge:
            try:
                char_name = attacker.value if hasattr(attacker, 'value') else str(attacker)
                char_config = self.knowledge.get_character(char_name)
                if char_config and hasattr(char_config, 'moves'):
                    move_data = char_config.moves.get(move)
            except Exception:
                pass

        if not move_data:
            return DIAnalysisResult(
                actual_di_angle=actual_di_angle,
                grade="?",
                grade_explanation="Unknown move - cannot grade DI",
                resulted_in_death=resulted_in_death,
            )

        # Estimate optimal DI based on launch angle
        launch_angle = move_data.get("launch_angle", 45) if isinstance(move_data, dict) else 45

        # Optimal survival DI is perpendicular to launch trajectory
        # For moves that send up, DI horizontally toward stage
        # For moves that send sideways, DI up
        if launch_angle > 60:  # Mostly vertical
            estimated_optimal = 0 if actual_di_angle > 180 else 180  # Toward stage
        else:  # Mostly horizontal
            estimated_optimal = 90  # Up

        # Grade based on how close to estimated optimal
        angle_diff = abs(actual_di_angle - estimated_optimal)
        if angle_diff > 180:
            angle_diff = 360 - angle_diff

        if angle_diff <= 30:
            grade, explanation = "B+", "Good DI direction (estimated)"
        elif angle_diff <= 60:
            grade, explanation = "C", "Acceptable DI (estimated)"
        elif angle_diff <= 90:
            grade, explanation = "D", "Suboptimal DI direction"
        else:
            grade, explanation = "F", "Poor DI - wrong direction"

        return DIAnalysisResult(
            actual_di_angle=actual_di_angle,
            grade=grade,
            grade_explanation=explanation,
            resulted_in_death=resulted_in_death,
            calculator_verified=False,
        )
