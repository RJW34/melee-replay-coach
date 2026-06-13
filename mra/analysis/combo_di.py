"""Combo-level DI analysis for comprehensive knockback defense tracking.

This module provides:
- Analysis of DI effectiveness across entire combos, not just single hits
- Detection of DI patterns and tendencies (e.g., always DIing wrong on up-throw)
- Identification of critical DI moments (hits that led to death)
- Integration with calculator for optimal DI comparison
- Narrative feedback like "escaped early but failed DI on kill move"
"""

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from mra.calculator import CalculatorInterface

from mra.analysis.frame_utils import ComboHit, ComboSequence, FrameAnalyzer
from mra.parsing.action_states import HITSTUN_STATES
from mra.parsing.types import ParsedGame


class DIOutcome(Enum):
    """Outcome of DI in a combo context."""
    ESCAPED_EARLY = "escaped_early"  # Got out due to good DI
    SURVIVED_COMBO = "survived_combo"  # Took full combo but lived
    DIED_GOOD_DI = "died_good_di"  # Died but DI was good (high % death)
    DIED_BAD_DI = "died_bad_di"  # Could have survived with better DI
    DIED_NO_DI = "died_no_di"  # Died with no DI input


class DITendency(Enum):
    """Detected DI tendency/pattern."""
    ALWAYS_IN = "always_in"  # Always DI toward opponent
    ALWAYS_AWAY = "always_away"  # Always DI away
    ALWAYS_UP = "always_up"
    ALWAYS_DOWN = "always_down"
    PREDICTABLE_VS_THROWS = "predictable_vs_throws"  # Same DI vs throws
    PREDICTABLE_VS_AERIALS = "predictable_vs_aerials"
    CORRECT_ON_VERTICAL = "correct_on_vertical"  # Good vs vertical moves
    STRUGGLES_ON_HORIZONTAL = "struggles_on_horizontal"  # Bad vs horizontal


@dataclass
class ComboDIHit:
    """DI analysis for a single hit within a combo."""
    frame: int
    move_name: str
    damage: float

    # DI input (stick position when hit)
    di_angle: Optional[float] = None  # 0-360 degrees, None if no input
    di_magnitude: float = 0.0  # 0.0-1.0

    # Optimal DI for this hit (from calculator or heuristic)
    optimal_di_angle: Optional[float] = None
    angle_difference: Optional[float] = None  # Degrees off optimal

    # DI grade for this specific hit
    di_grade: Optional[str] = None  # A, B, C, D, F

    # Impact
    knockback_angle: Optional[float] = None
    would_have_killed_no_di: bool = False
    would_have_killed_with_this_di: bool = False
    could_survive_optimal_di: bool = True

    # SDI for multi-hit context
    sdi_inputs: int = 0

    @property
    def was_critical(self) -> bool:
        """Was this a critical DI moment (death difference)?"""
        return self.would_have_killed_no_di and self.could_survive_optimal_di


@dataclass
class ComboDIAnalysis:
    """Complete DI analysis for a combo sequence."""
    combo_start_frame: int
    combo_end_frame: Optional[int]
    total_hits: int

    # All hits with DI analysis
    hits: list[ComboDIHit] = field(default_factory=list)

    # Outcome
    outcome: DIOutcome = DIOutcome.SURVIVED_COMBO
    killed: bool = False

    # Overall grades
    average_di_grade: Optional[str] = None
    worst_di_grade: Optional[str] = None
    critical_hit_grade: Optional[str] = None  # Grade on the hit that mattered most

    # Key metrics
    hits_with_good_di: int = 0  # A or B grade
    hits_with_bad_di: int = 0  # D or F grade
    hits_with_no_di: int = 0

    # Critical moment (the hit that mattered most)
    critical_hit_frame: Optional[int] = None
    critical_hit_move: Optional[str] = None
    critical_hit_analysis: Optional[str] = None  # Narrative explanation

    # Percent context
    start_percent: float = 0.0
    end_percent: float = 0.0
    damage_taken: float = 0.0

    # Calculator verification
    calculator_verified: bool = False

    @property
    def escape_rate(self) -> float:
        """Rate of good DI hits (A/B grade)."""
        if not self.hits:
            return 0.0
        return self.hits_with_good_di / len(self.hits)

    @property
    def di_consistency(self) -> float:
        """How consistent DI was across the combo (0-1)."""
        if len(self.hits) < 2:
            return 1.0

        angles = [h.di_angle for h in self.hits if h.di_angle is not None]
        if len(angles) < 2:
            return 1.0

        # Calculate variance in DI angles
        mean_angle = sum(angles) / len(angles)
        variance = sum((a - mean_angle) ** 2 for a in angles) / len(angles)
        # Normalize to 0-1 (180 degrees variance = 0 consistency)
        return max(0.0, 1.0 - math.sqrt(variance) / 180)

    def get_narrative(self) -> str:
        """Generate narrative feedback for this combo."""
        if not self.hits:
            return "No DI data available for this combo."

        parts = []

        if self.outcome == DIOutcome.ESCAPED_EARLY:
            parts.append(f"Good DI! Escaped the combo after {self.total_hits} hits.")
        elif self.outcome == DIOutcome.DIED_NO_DI:
            parts.append("Died without DI input. Remember to hold a direction when hit!")
        elif self.outcome == DIOutcome.DIED_BAD_DI:
            if self.critical_hit_analysis:
                parts.append(self.critical_hit_analysis)
            else:
                parts.append("Could have survived with better DI on the kill move.")
        elif self.outcome == DIOutcome.DIED_GOOD_DI:
            parts.append("Good DI, but the combo was too strong at this percent.")
        else:
            if self.average_di_grade in ("A", "B"):
                parts.append("Solid DI throughout the combo.")
            elif self.average_di_grade in ("D", "F"):
                parts.append("DI needs work. Focus on holding away from kill directions.")

        # Add specific feedback
        if self.hits_with_no_di > 0:
            parts.append(f"{self.hits_with_no_di} hits had no DI input.")

        if self.worst_di_grade == "F" and self.critical_hit_move:
            parts.append(f"Critical mistake: F-grade DI on {self.critical_hit_move}.")

        return " ".join(parts)


@dataclass
class DIPattern:
    """Detected DI pattern/tendency."""
    tendency: DITendency
    confidence: float  # 0.0-1.0
    sample_size: int
    move_types: list[str]  # Moves this pattern applies to
    description: str
    recommendation: str


@dataclass
class SessionDIAnalysis:
    """DI analysis aggregated across multiple combos/games."""
    total_combos_analyzed: int = 0
    total_hits_analyzed: int = 0

    # Grade distribution
    grade_distribution: dict[str, int] = field(default_factory=lambda: {
        "A": 0, "B": 0, "C": 0, "D": 0, "F": 0
    })

    # Outcomes
    outcome_distribution: dict[DIOutcome, int] = field(default_factory=dict)

    # Patterns
    detected_patterns: list[DIPattern] = field(default_factory=list)

    # Per-move analysis
    di_grades_by_move: dict[str, list[str]] = field(default_factory=dict)

    # Critical moments
    critical_deaths: int = 0  # Deaths where DI could have saved
    critical_survival_rate: float = 0.0  # Rate of surviving critical situations

    @property
    def average_grade(self) -> str:
        """Calculate weighted average grade."""
        weights = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
        total_points = sum(
            weights[grade] * count
            for grade, count in self.grade_distribution.items()
        )
        total_samples = sum(self.grade_distribution.values())
        if total_samples == 0:
            return "N/A"

        avg = total_points / total_samples
        if avg >= 3.5:
            return "A"
        elif avg >= 2.5:
            return "B"
        elif avg >= 1.5:
            return "C"
        elif avg >= 0.5:
            return "D"
        return "F"

    def get_weakest_matchups(self, limit: int = 3) -> list[tuple[str, float]]:
        """Get moves player struggles to DI against."""
        move_grades = []
        for move, grades in self.di_grades_by_move.items():
            if len(grades) >= 3:  # Need enough samples
                weights = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
                avg = sum(weights.get(g, 0) for g in grades) / len(grades)
                move_grades.append((move, avg))

        move_grades.sort(key=lambda x: x[1])
        return move_grades[:limit]


class ComboDIAnalyzer:
    """Analyzes DI across combos for comprehensive defensive feedback."""

    # DI magnitude threshold - below this counts as "no DI"
    NO_DI_THRESHOLD = 0.3
    WEAK_DI_THRESHOLD = 0.7

    def __init__(
        self,
        calculator: Optional["CalculatorInterface"] = None,
        player_character: Optional[str] = None,
        opponent_character: Optional[str] = None,
        stage: Optional[str] = None,
    ):
        """Initialize combo DI analyzer.

        Args:
            calculator: Optional calculator for optimal DI lookups
            player_character: Player character (the one receiving combos)
            opponent_character: Opponent character (the one dealing combos)
            stage: Stage name for blastzone calculations
        """
        self.calculator = calculator
        self.player_character = player_character
        self.opponent_character = opponent_character
        self.stage = stage

        # Session tracking
        self._session_analysis = SessionDIAnalysis()

    def analyze_combo(
        self,
        combo: ComboSequence,
        game: ParsedGame,
    ) -> ComboDIAnalysis:
        """Analyze DI for a combo sequence.

        Args:
            combo: Combo sequence to analyze
            game: Full game data for frame lookups

        Returns:
            Complete DI analysis for the combo
        """
        analysis = ComboDIAnalysis(
            combo_start_frame=combo.start_frame,
            combo_end_frame=combo.end_frame,
            total_hits=combo.hit_count,
            killed=combo.killed,
            start_percent=combo.start_percent,
            end_percent=combo.end_percent,
            damage_taken=combo.total_damage,
        )

        # Analyze each hit
        hits_analyzed = self._analyze_hits(combo, game)
        analysis.hits = hits_analyzed

        # Calculate grades
        self._calculate_grades(analysis)

        # Determine outcome
        analysis.outcome = self._determine_outcome(analysis)

        # Find critical moment
        self._find_critical_moment(analysis)

        # Update session tracking
        self._update_session(analysis)

        return analysis

    def _analyze_hits(
        self,
        combo: ComboSequence,
        game: ParsedGame,
    ) -> list[ComboDIHit]:
        """Analyze DI for each hit in the combo."""
        hits = []

        # Use pre-tracked hits if available
        if combo.hits:
            for hit in combo.hits:
                analyzed = self._analyze_single_hit(hit, game)
                hits.append(analyzed)
        else:
            # Fall back to scanning frames for hitstun entries
            hits = self._scan_for_hits(combo, game)

        return hits

    def _analyze_single_hit(
        self,
        hit: ComboHit,
        game: ParsedGame,
    ) -> ComboDIHit:
        """Analyze DI for a single hit."""
        analyzed = ComboDIHit(
            frame=hit.frame,
            move_name=hit.move_name,
            damage=hit.damage,
            knockback_angle=hit.knockback_angle,
            sdi_inputs=hit.sdi_inputs,
        )

        # Get DI from hit data or frame data
        if hit.di_x is not None and hit.di_y is not None:
            analyzed.di_magnitude = math.sqrt(hit.di_x**2 + hit.di_y**2)
            if analyzed.di_magnitude > 0.1:
                analyzed.di_angle = math.degrees(math.atan2(hit.di_y, hit.di_x)) % 360
        else:
            # Try to get from frame data
            frame_data = game.get_frame(hit.frame)
            if frame_data:
                stick_x = frame_data.player.stick_x
                stick_y = frame_data.player.stick_y
                analyzed.di_magnitude = math.sqrt(stick_x**2 + stick_y**2)
                if analyzed.di_magnitude > 0.1:
                    analyzed.di_angle = math.degrees(math.atan2(stick_y, stick_x)) % 360

        # Get optimal DI (from calculator or heuristic)
        if self.calculator and self.calculator.is_available():
            analyzed.calculator_verified = True
            optimal = self._get_optimal_di_from_calc(hit)
            if optimal is not None:
                analyzed.optimal_di_angle = optimal
        else:
            # Heuristic for survival DI when calculator unavailable
            # NOTE: This is approximate. DI shifts launch angle up to ~18 degrees,
            # and optimal direction depends on position and knockback.
            if hit.knockback_angle is not None:
                analyzed.optimal_di_angle = self._heuristic_survival_di(hit.knockback_angle)

        # Calculate angle difference
        if analyzed.di_angle is not None and analyzed.optimal_di_angle is not None:
            diff = abs(analyzed.di_angle - analyzed.optimal_di_angle)
            analyzed.angle_difference = min(diff, 360 - diff)

        # Grade this hit
        analyzed.di_grade = self._grade_di(analyzed)

        return analyzed

    def _scan_for_hits(
        self,
        combo: ComboSequence,
        game: ParsedGame,
    ) -> list[ComboDIHit]:
        """Scan frame data to find hits within a combo."""
        hits = []
        in_hitstun = False

        start = combo.start_frame
        end = combo.end_frame or (combo.start_frame + 300)  # Max combo length

        for frame_idx in range(start, min(end + 1, len(game.frames))):
            frame = game.get_frame(frame_idx)
            if not frame:
                continue

            player = frame.player
            is_hit = player.action_state in HITSTUN_STATES

            # New hit detected
            if is_hit and not in_hitstun:
                in_hitstun = True

                # Calculate DI from stick position
                stick_x = player.stick_x
                stick_y = player.stick_y
                magnitude = math.sqrt(stick_x**2 + stick_y**2)
                angle = None
                if magnitude > 0.1:
                    angle = math.degrees(math.atan2(stick_y, stick_x)) % 360

                hit = ComboDIHit(
                    frame=frame_idx,
                    move_name="unknown",  # Would need opponent state analysis
                    damage=player.percent - (game.get_frame(frame_idx - 1).player.percent
                                             if game.get_frame(frame_idx - 1) else 0),
                    di_angle=angle,
                    di_magnitude=magnitude,
                )

                # Grade
                hit.di_grade = self._grade_di(hit)
                hits.append(hit)

            elif not is_hit and in_hitstun:
                in_hitstun = False

        return hits

    def _get_optimal_di_from_calc(self, hit: ComboHit) -> Optional[float]:
        """Get optimal DI angle from calculator."""
        if not self.calculator or not self.opponent_character or not self.player_character:
            return None

        try:
            from mra.calculator.models import Character, Stage

            # Get frame data for percent
            percent = int(hit.damage)  # Approximate

            optimal = self.calculator.get_optimal_di_sync(
                attacker=Character(self.opponent_character),
                victim=Character(self.player_character),
                move=hit.move_name,
                percent=percent,
                stage=Stage(self.stage) if self.stage else Stage.BATTLEFIELD,
            )
            return optimal
        except Exception:
            return None

    def _grade_di(self, hit: ComboDIHit) -> str:
        """Grade DI for a single hit."""
        # No DI input
        if hit.di_magnitude < self.NO_DI_THRESHOLD:
            return "F"

        # Weak DI
        if hit.di_magnitude < self.WEAK_DI_THRESHOLD:
            # Can still be okay if direction is right
            if hit.angle_difference is not None:
                if hit.angle_difference <= 30:
                    return "C"  # Right direction but weak
                return "D"  # Wrong direction and weak
            return "D"

        # Strong DI - grade based on angle
        if hit.angle_difference is not None:
            if hit.angle_difference <= 15:
                return "A"
            elif hit.angle_difference <= 30:
                return "B"
            elif hit.angle_difference <= 60:
                return "C"
            elif hit.angle_difference <= 90:
                return "D"
            return "F"  # Opposite direction

        # No optimal to compare - assume decent if magnitude is good
        return "C"

    def _heuristic_survival_di(self, knockback_angle: float) -> float:
        """Calculate heuristic survival DI when calculator unavailable.

        DI DOES NOT simply "go 90 degrees from knockback" - that's a misconception.
        DI shifts the LAUNCH ANGLE by up to ~18 degrees perpendicular to the DI.

        For survival, the goal is to shift the trajectory AWAY from the nearest
        blast zone. This heuristic provides reasonable defaults:

        - Upward launches (45-135°): DI horizontally to shift angle away from ceiling
        - Rightward launches (315-45°): DI up to shift angle away from right blastzone
        - Leftward launches (135-225°): DI up to shift angle away from left blastzone
        - Downward launches (225-315°): DI horizontally (usually toward stage)

        Args:
            knockback_angle: Launch angle in degrees (0 = right, 90 = up)

        Returns:
            Recommended DI angle in degrees
        """
        angle = knockback_angle % 360

        # Upward launches (45-135°): DI left or right
        # Without position info, default to DI left (will be adjusted elsewhere)
        if 45 <= angle <= 135:
            # DI horizontally - either direction works, pick based on angle
            if angle <= 90:
                return 180  # Launch slightly right of up, DI left
            else:
                return 0  # Launch slightly left of up, DI right

        # Rightward launches (315-360 or 0-45°): DI up to shift angle upward
        if angle >= 315 or angle < 45:
            return 90  # DI up

        # Leftward launches (135-225°): DI up to shift angle upward
        if 135 <= angle <= 225:
            return 90  # DI up

        # Downward launches (225-315°): DI toward stage (horizontal)
        # This is a tough situation - usually can't survive strong downward KB
        if angle < 270:
            return 0  # DI right
        else:
            return 180  # DI left

    def _calculate_grades(self, analysis: ComboDIAnalysis) -> None:
        """Calculate aggregate grades for the combo."""
        if not analysis.hits:
            return

        grades = [h.di_grade for h in analysis.hits if h.di_grade]
        if not grades:
            return

        # Count by quality
        analysis.hits_with_good_di = sum(1 for g in grades if g in ("A", "B"))
        analysis.hits_with_bad_di = sum(1 for g in grades if g in ("D", "F"))
        analysis.hits_with_no_di = sum(
            1 for h in analysis.hits if h.di_magnitude < self.NO_DI_THRESHOLD
        )

        # Calculate average
        weights = {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}
        total = sum(weights.get(g, 0) for g in grades)
        avg = total / len(grades)

        if avg >= 3.5:
            analysis.average_di_grade = "A"
        elif avg >= 2.5:
            analysis.average_di_grade = "B"
        elif avg >= 1.5:
            analysis.average_di_grade = "C"
        elif avg >= 0.5:
            analysis.average_di_grade = "D"
        else:
            analysis.average_di_grade = "F"

        # Find worst
        grade_order = ["F", "D", "C", "B", "A"]
        for grade in grade_order:
            if grade in grades:
                analysis.worst_di_grade = grade
                break

        # Calculator verification
        analysis.calculator_verified = any(
            getattr(h, 'calculator_verified', False) for h in analysis.hits
        )

    def _determine_outcome(self, analysis: ComboDIAnalysis) -> DIOutcome:
        """Determine the overall outcome of DI in this combo."""
        if not analysis.killed:
            if analysis.hits_with_good_di > analysis.hits_with_bad_di:
                return DIOutcome.ESCAPED_EARLY
            return DIOutcome.SURVIVED_COMBO

        # Died - check why
        if analysis.hits_with_no_di > len(analysis.hits) // 2:
            return DIOutcome.DIED_NO_DI

        # Check if last hit had bad DI
        if analysis.hits and analysis.hits[-1].di_grade in ("D", "F"):
            # Check if they could have survived
            last_hit = analysis.hits[-1]
            if last_hit.could_survive_optimal_di:
                return DIOutcome.DIED_BAD_DI

        if analysis.average_di_grade in ("A", "B"):
            return DIOutcome.DIED_GOOD_DI

        return DIOutcome.DIED_BAD_DI

    def _find_critical_moment(self, analysis: ComboDIAnalysis) -> None:
        """Find the most critical DI moment in the combo."""
        if not analysis.hits:
            return

        # For death combos, last hit is often most critical
        if analysis.killed and analysis.hits:
            last = analysis.hits[-1]
            analysis.critical_hit_frame = last.frame
            analysis.critical_hit_move = last.move_name
            analysis.critical_hit_grade = last.di_grade

            if last.di_grade in ("D", "F"):
                if last.di_angle is None:
                    analysis.critical_hit_analysis = (
                        f"No DI on the killing {last.move_name}. "
                        "Remember to hold a direction when hit by kill moves!"
                    )
                elif last.angle_difference and last.angle_difference > 90:
                    analysis.critical_hit_analysis = (
                        f"DI'd INTO the {last.move_name} instead of away. "
                        f"Optimal was ~{last.optimal_di_angle:.0f}°, "
                        f"you held ~{last.di_angle:.0f}°."
                    )
                else:
                    analysis.critical_hit_analysis = (
                        f"Poor DI on {last.move_name}. "
                        "Try holding perpendicular to the knockback direction."
                    )
            return

        # For survived combos, find worst DI moment
        worst_hit = None
        worst_grade = None
        grade_order = {"F": 0, "D": 1, "C": 2, "B": 3, "A": 4}

        for hit in analysis.hits:
            if hit.di_grade:
                current_order = grade_order.get(hit.di_grade, 5)
                worst_order = grade_order.get(worst_grade, 5)
                if worst_hit is None or current_order < worst_order:
                    worst_hit = hit
                    worst_grade = hit.di_grade

        if worst_hit:
            analysis.critical_hit_frame = worst_hit.frame
            analysis.critical_hit_move = worst_hit.move_name
            analysis.critical_hit_grade = worst_hit.di_grade

    def _update_session(self, analysis: ComboDIAnalysis) -> None:
        """Update session-level tracking."""
        self._session_analysis.total_combos_analyzed += 1
        self._session_analysis.total_hits_analyzed += len(analysis.hits)

        # Grade distribution
        for hit in analysis.hits:
            if hit.di_grade:
                self._session_analysis.grade_distribution[hit.di_grade] = \
                    self._session_analysis.grade_distribution.get(hit.di_grade, 0) + 1

                # Per-move tracking
                if hit.move_name not in self._session_analysis.di_grades_by_move:
                    self._session_analysis.di_grades_by_move[hit.move_name] = []
                self._session_analysis.di_grades_by_move[hit.move_name].append(hit.di_grade)

        # Outcome tracking
        self._session_analysis.outcome_distribution[analysis.outcome] = \
            self._session_analysis.outcome_distribution.get(analysis.outcome, 0) + 1

        # Critical death tracking
        if analysis.outcome == DIOutcome.DIED_BAD_DI:
            self._session_analysis.critical_deaths += 1

    def analyze_game(self, game: ParsedGame) -> list[ComboDIAnalysis]:
        """Analyze all combos in a game.

        Args:
            game: Parsed game

        Returns:
            List of ComboDIAnalysis for each combo where player was hit
        """
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        results = []
        for combo in analyzer.combo_defense:
            result = self.analyze_combo(combo, game)
            results.append(result)

        return results

    def get_session_analysis(self) -> SessionDIAnalysis:
        """Get aggregated session analysis."""
        return self._session_analysis

    def detect_patterns(self) -> list[DIPattern]:
        """Detect DI patterns from session data."""
        patterns = []
        session = self._session_analysis

        if session.total_hits_analyzed < 10:
            return patterns

        # Check for always-in or always-away tendency
        # Would need to track direction relative to opponent

        # Check for move-specific weaknesses
        for move, grades in session.di_grades_by_move.items():
            if len(grades) >= 5:
                bad_rate = sum(1 for g in grades if g in ("D", "F")) / len(grades)
                if bad_rate > 0.6:
                    patterns.append(DIPattern(
                        tendency=DITendency.STRUGGLES_ON_HORIZONTAL
                        if move in ("fsmash", "fair", "bair", "fthrow", "bthrow")
                        else DITendency.CORRECT_ON_VERTICAL,
                        confidence=bad_rate,
                        sample_size=len(grades),
                        move_types=[move],
                        description=f"Struggles to DI {move} ({bad_rate:.0%} bad DI)",
                        recommendation=f"Practice DI against {move} specifically",
                    ))

        session.detected_patterns = patterns
        return patterns

    def reset_session(self) -> None:
        """Reset session tracking."""
        self._session_analysis = SessionDIAnalysis()


def analyze_combo_di(
    game: ParsedGame,
    calculator: Optional["CalculatorInterface"] = None,
    player_character: Optional[str] = None,
    opponent_character: Optional[str] = None,
    stage: Optional[str] = None,
) -> list[ComboDIAnalysis]:
    """Convenience function to analyze DI for all combos in a game.

    Args:
        game: Parsed game
        calculator: Optional calculator for optimal DI
        player_character: Player character
        opponent_character: Opponent character
        stage: Stage name

    Returns:
        List of ComboDIAnalysis for each combo
    """
    analyzer = ComboDIAnalyzer(
        calculator=calculator,
        player_character=player_character,
        opponent_character=opponent_character,
        stage=stage,
    )
    return analyzer.analyze_game(game)
