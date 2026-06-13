"""SDI (Smash DI) and ASDI analysis for multi-hit moves.

This module provides:
- SDI input detection during hitlag
- ASDI (automatic smash DI) tracking
- Multi-hit move escape analysis
- SDI efficiency grading
- Per-move SDI effectiveness tracking

SDI Mechanics:
- During hitlag, quick stick inputs shift character position
- Each SDI input moves ~6 units in the stick direction
- ASDI adds ~3 units based on held stick direction
- Multi-hit moves (drill, dsmash, etc.) allow multiple SDI inputs
- Effective SDI can escape multi-hit moves early
"""

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from mra.parsing.action_states import HITSTUN_STATES
from mra.parsing.types import ParsedGame, PlayerState


class SDIDirection(Enum):
    """Direction of SDI input."""
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    UP_LEFT = "up_left"
    UP_RIGHT = "up_right"
    DOWN_LEFT = "down_left"
    DOWN_RIGHT = "down_right"
    NONE = "none"


class SDIQuality(Enum):
    """Quality rating for SDI performance."""
    OPTIMAL = "optimal"  # Max SDI inputs, correct direction
    GOOD = "good"  # Multiple inputs, mostly correct direction
    ADEQUATE = "adequate"  # Some inputs, okay direction
    POOR = "poor"  # Few inputs or wrong direction
    NONE = "none"  # No SDI attempted


# Multi-hit moves that benefit most from SDI
# NOTE: Only true multi-hit moves where SDI between hits is meaningful
# Single-hit moves with long hitlag still allow SDI but only one input
MULTI_HIT_MOVES: dict[str, list[str]] = {
    "fox": ["dair"],  # Drill (5 hits) - uair/shine are single hit
    "falco": ["dair"],  # Drill (5 hits) - shine is single hit
    "marth": [],  # No multi-hit moves
    "sheik": [],  # Fair is single hit, not multi-hit
    "falcon": [],  # Uair is single hit, gentleman is single hit
    "puff": [],  # No true multi-hit moves
    "peach": ["dsmash"],  # Dsmash (up to 7 hits) - nair is single hit
    "icies": ["dsmash", "blizzard"],  # Both multi-hit
    "pikachu": ["dair"],  # Drill - thunder is projectile, different mechanic
    "samus": ["nair"],  # Nair (3 hits) - charge shot is projectile
    "link": ["dair"],  # Drill
    "ylink": ["dair"],  # Drill
    "ness": ["dair", "pkfire"],  # Dair, PK Fire (multi-hit trap)
    "kirby": ["dair"],  # Drill
}

# Expected hitlag frames for multi-hit moves (approximate)
MOVE_HITLAG_FRAMES: dict[str, int] = {
    "dair": 4,  # Most drills
    "dsmash": 3,  # Peach dsmash
    "uair": 3,
    "nair": 3,
    "fair": 3,
    "shine": 1,  # Very short
    "blizzard": 2,
    "thunder": 4,
}

# SDI distance per input (in game units)
SDI_DISTANCE = 6.0
ASDI_DISTANCE = 3.0


@dataclass
class SDIInput:
    """A single SDI input during hitlag."""
    frame: int
    stick_x: float
    stick_y: float
    direction: SDIDirection
    magnitude: float  # 0.0-1.0
    is_new_input: bool  # True if this crossed the 0.7 threshold (true SDI)

    @property
    def distance_moved(self) -> float:
        """Estimated distance moved by this input.

        True SDI (threshold crossing) moves ~6 units.
        ASDI (held direction) moves ~3 units, once per hitlag event.
        """
        if self.is_new_input:
            # True SDI input - full 6 unit movement
            return SDI_DISTANCE * min(self.magnitude, 1.0)
        elif self.magnitude > 0.3:
            # ASDI - 3 unit movement based on held direction
            return ASDI_DISTANCE * min(self.magnitude, 1.0)
        return 0.0


@dataclass
class MultiHitEvent:
    """A multi-hit move event with SDI tracking."""
    start_frame: int
    end_frame: Optional[int] = None
    move_name: str = "unknown"
    total_hits: int = 0

    # SDI tracking
    sdi_inputs: list[SDIInput] = field(default_factory=list)
    total_sdi_distance: float = 0.0
    primary_sdi_direction: SDIDirection = SDIDirection.NONE

    # Outcome
    escaped_early: bool = False  # Got out before all hits connected
    hits_taken: int = 0
    damage_taken: float = 0.0

    # Grading
    quality: SDIQuality = SDIQuality.NONE
    optimal_sdi_inputs: int = 0  # How many inputs were possible
    actual_sdi_inputs: int = 0  # How many inputs were made

    # Position tracking
    start_x: float = 0.0
    start_y: float = 0.0
    end_x: float = 0.0
    end_y: float = 0.0

    @property
    def position_shift(self) -> float:
        """Total position shift during the event."""
        return math.sqrt((self.end_x - self.start_x)**2 + (self.end_y - self.start_y)**2)

    @property
    def sdi_efficiency(self) -> float:
        """Ratio of actual to optimal SDI inputs."""
        if self.optimal_sdi_inputs == 0:
            return 0.0
        return self.actual_sdi_inputs / self.optimal_sdi_inputs

    @property
    def duration_frames(self) -> int:
        """Duration of the multi-hit event."""
        if self.end_frame is None:
            return 0
        return self.end_frame - self.start_frame


@dataclass
class SDIAnalysisResult:
    """Results of SDI analysis for a game or session."""
    total_multi_hit_events: int = 0
    events: list[MultiHitEvent] = field(default_factory=list)

    # Aggregate stats
    total_sdi_inputs: int = 0
    total_optimal_inputs: int = 0
    total_escapes: int = 0

    # Quality distribution
    quality_distribution: dict[SDIQuality, int] = field(default_factory=lambda: {
        q: 0 for q in SDIQuality
    })

    # Per-move stats
    sdi_by_move: dict[str, list[MultiHitEvent]] = field(default_factory=dict)

    @property
    def overall_sdi_efficiency(self) -> float:
        """Overall SDI efficiency across all events."""
        if self.total_optimal_inputs == 0:
            return 0.0
        return self.total_sdi_inputs / self.total_optimal_inputs

    @property
    def escape_rate(self) -> float:
        """Rate of escaping multi-hit moves early."""
        if self.total_multi_hit_events == 0:
            return 0.0
        return self.total_escapes / self.total_multi_hit_events

    @property
    def average_quality(self) -> SDIQuality:
        """Average SDI quality."""
        if self.total_multi_hit_events == 0:
            return SDIQuality.NONE

        weights = {
            SDIQuality.OPTIMAL: 4,
            SDIQuality.GOOD: 3,
            SDIQuality.ADEQUATE: 2,
            SDIQuality.POOR: 1,
            SDIQuality.NONE: 0,
        }

        total = sum(
            weights[q] * count
            for q, count in self.quality_distribution.items()
        )
        avg = total / self.total_multi_hit_events

        if avg >= 3.5:
            return SDIQuality.OPTIMAL
        elif avg >= 2.5:
            return SDIQuality.GOOD
        elif avg >= 1.5:
            return SDIQuality.ADEQUATE
        elif avg >= 0.5:
            return SDIQuality.POOR
        return SDIQuality.NONE

    def get_worst_matchups(self, limit: int = 3) -> list[tuple[str, float]]:
        """Get moves player struggles to SDI."""
        move_efficiency = []
        for move, events in self.sdi_by_move.items():
            if len(events) >= 2:  # Need enough samples
                total_eff = sum(e.sdi_efficiency for e in events)
                avg_eff = total_eff / len(events)
                move_efficiency.append((move, avg_eff))

        move_efficiency.sort(key=lambda x: x[1])
        return move_efficiency[:limit]


class SDIAnalyzer:
    """Analyzes SDI inputs and effectiveness.

    SDI (Smash DI) Mechanics:
    - SDI occurs when stick position CROSSES from below 0.7 to above 0.7
    - Simply holding the stick above 0.7 does NOT give SDI
    - Each threshold crossing in a cardinal direction gives one SDI input
    - ASDI occurs once per hitlag based on held stick direction (magnitude > 0.3)
    - Maximum SDI inputs = hitlag frames (one per frame if wiggling fast enough)
    """

    # Thresholds for SDI detection (Melee-accurate values)
    SDI_THRESHOLD = 0.7  # Must CROSS this threshold for SDI
    ASDI_THRESHOLD = 0.3  # Held direction for ASDI
    # SDI requires crossing from below to above 0.7, not just being above
    # This is the key distinction from ASDI

    def __init__(self, opponent_character: Optional[str] = None):
        """Initialize SDI analyzer.

        Args:
            opponent_character: Opponent character for move lookups
        """
        self.opponent_character = opponent_character
        self._multi_hit_moves = MULTI_HIT_MOVES.get(
            opponent_character.lower() if opponent_character else "", []
        )

    def analyze_game(self, game: ParsedGame) -> SDIAnalysisResult:
        """Analyze all SDI opportunities in a game.

        Args:
            game: Parsed game data

        Returns:
            SDIAnalysisResult with all events and stats
        """
        result = SDIAnalysisResult()

        # Track multi-hit events
        current_event: Optional[MultiHitEvent] = None
        hitlag_frames = 0
        last_stick_x = 0.0
        last_stick_y = 0.0

        for i, frame_data in enumerate(game.frames):
            player = frame_data.player
            prev_player = game.frames[i - 1].player if i > 0 else None

            # Detect start of hitstun (potential multi-hit)
            if self._is_entering_hitstun(player, prev_player):
                if current_event is None:
                    current_event = MultiHitEvent(
                        start_frame=frame_data.frame,
                        start_x=player.position_x,
                        start_y=player.position_y,
                    )
                    hitlag_frames = 0

            # Track SDI during hitstun/hitlag
            if current_event and player.action_state in HITSTUN_STATES:
                hitlag_frames += 1

                # Detect SDI inputs
                stick_x = player.stick_x
                stick_y = player.stick_y
                magnitude = math.sqrt(stick_x**2 + stick_y**2)

                # Check if this is a true SDI input (threshold crossing)
                is_sdi = self._is_sdi_input(
                    stick_x, stick_y, last_stick_x, last_stick_y
                )

                if magnitude >= self.ASDI_THRESHOLD:
                    direction = self._get_direction(stick_x, stick_y)
                    sdi_input = SDIInput(
                        frame=frame_data.frame,
                        stick_x=stick_x,
                        stick_y=stick_y,
                        direction=direction,
                        magnitude=magnitude,
                        is_new_input=is_sdi,  # True SDI = threshold crossing
                    )
                    current_event.sdi_inputs.append(sdi_input)
                    current_event.total_sdi_distance += sdi_input.distance_moved

                    if is_sdi:
                        current_event.actual_sdi_inputs += 1

                last_stick_x = stick_x
                last_stick_y = stick_y

                # Track damage
                if prev_player:
                    damage = player.percent - prev_player.percent
                    if damage > 0:
                        current_event.damage_taken += damage
                        current_event.hits_taken += 1

            # Detect end of hitstun
            elif current_event and player.action_state not in HITSTUN_STATES:
                # Finalize the event
                current_event.end_frame = frame_data.frame
                current_event.end_x = player.position_x
                current_event.end_y = player.position_y

                # Calculate optimal SDI inputs
                # Rough estimate: 1 SDI input per 4 frames of hitlag
                current_event.optimal_sdi_inputs = max(1, hitlag_frames // 4)

                # Determine primary SDI direction
                current_event.primary_sdi_direction = self._get_primary_direction(
                    current_event.sdi_inputs
                )

                # Grade the SDI
                current_event.quality = self._grade_sdi(current_event)

                # Check if escaped early (position shifted significantly)
                if current_event.position_shift > SDI_DISTANCE * 2:
                    current_event.escaped_early = True
                    result.total_escapes += 1

                # Only count as multi-hit event if there were multiple hits
                if current_event.hits_taken >= 2 or hitlag_frames >= 6:
                    result.events.append(current_event)
                    result.total_multi_hit_events += 1
                    result.total_sdi_inputs += current_event.actual_sdi_inputs
                    result.total_optimal_inputs += current_event.optimal_sdi_inputs
                    result.quality_distribution[current_event.quality] += 1

                    # Track by move
                    move = current_event.move_name
                    if move not in result.sdi_by_move:
                        result.sdi_by_move[move] = []
                    result.sdi_by_move[move].append(current_event)

                current_event = None
                hitlag_frames = 0

        return result

    def _is_entering_hitstun(
        self,
        current: PlayerState,
        previous: Optional[PlayerState],
    ) -> bool:
        """Check if player is entering hitstun."""
        if not previous:
            return current.action_state in HITSTUN_STATES
        return (
            current.action_state in HITSTUN_STATES and
            previous.action_state not in HITSTUN_STATES
        )

    def _is_sdi_input(
        self,
        stick_x: float,
        stick_y: float,
        last_x: float,
        last_y: float,
    ) -> bool:
        """Check if this is a true SDI input (threshold crossing).

        SDI requires the stick to CROSS from below 0.7 to above 0.7.
        This can happen in any cardinal/diagonal direction.
        Simply holding the stick doesn't count - you must flick it.
        """
        current_mag = math.sqrt(stick_x**2 + stick_y**2)
        last_mag = math.sqrt(last_x**2 + last_y**2)

        # SDI occurs when crossing from below to above the threshold
        crossed_threshold = last_mag < self.SDI_THRESHOLD and current_mag >= self.SDI_THRESHOLD

        # Also check for direction change while above threshold (wiggling)
        # This allows multiple SDIs by quickly moving stick in different directions
        if current_mag >= self.SDI_THRESHOLD and last_mag >= self.SDI_THRESHOLD:
            # Check if direction changed significantly (at least 45 degrees)
            if last_mag > 0.1 and current_mag > 0.1:
                last_angle = math.atan2(last_y, last_x)
                current_angle = math.atan2(stick_y, stick_x)
                angle_diff = abs(current_angle - last_angle)
                if angle_diff > math.pi:
                    angle_diff = 2 * math.pi - angle_diff
                # ~45 degrees change indicates intentional direction change
                if angle_diff > math.pi / 4:
                    return True

        return crossed_threshold

    def _get_direction(self, stick_x: float, stick_y: float) -> SDIDirection:
        """Get SDI direction from stick position."""
        if abs(stick_x) < 0.3 and abs(stick_y) < 0.3:
            return SDIDirection.NONE

        angle = math.degrees(math.atan2(stick_y, stick_x))

        # Map angle to direction
        if -22.5 <= angle < 22.5:
            return SDIDirection.RIGHT
        elif 22.5 <= angle < 67.5:
            return SDIDirection.UP_RIGHT
        elif 67.5 <= angle < 112.5:
            return SDIDirection.UP
        elif 112.5 <= angle < 157.5:
            return SDIDirection.UP_LEFT
        elif angle >= 157.5 or angle < -157.5:
            return SDIDirection.LEFT
        elif -157.5 <= angle < -112.5:
            return SDIDirection.DOWN_LEFT
        elif -112.5 <= angle < -67.5:
            return SDIDirection.DOWN
        elif -67.5 <= angle < -22.5:
            return SDIDirection.DOWN_RIGHT

        return SDIDirection.NONE

    def _get_primary_direction(self, inputs: list[SDIInput]) -> SDIDirection:
        """Get the most common SDI direction from inputs."""
        if not inputs:
            return SDIDirection.NONE

        direction_counts: dict[SDIDirection, int] = {}
        for inp in inputs:
            if inp.direction != SDIDirection.NONE:
                direction_counts[inp.direction] = direction_counts.get(inp.direction, 0) + 1

        if not direction_counts:
            return SDIDirection.NONE

        return max(direction_counts, key=direction_counts.get)  # type: ignore

    def _grade_sdi(self, event: MultiHitEvent) -> SDIQuality:
        """Grade SDI performance for an event."""
        efficiency = event.sdi_efficiency

        if efficiency >= 0.8:
            return SDIQuality.OPTIMAL
        elif efficiency >= 0.6:
            return SDIQuality.GOOD
        elif efficiency >= 0.4:
            return SDIQuality.ADEQUATE
        elif efficiency > 0:
            return SDIQuality.POOR
        return SDIQuality.NONE


def analyze_sdi(
    game: ParsedGame,
    opponent_character: Optional[str] = None,
) -> SDIAnalysisResult:
    """Convenience function to analyze SDI in a game.

    Args:
        game: Parsed game data
        opponent_character: Opponent character name

    Returns:
        SDIAnalysisResult with all events and stats
    """
    analyzer = SDIAnalyzer(opponent_character)
    return analyzer.analyze_game(game)


def get_sdi_feedback(result: SDIAnalysisResult) -> list[str]:
    """Generate actionable SDI feedback.

    Args:
        result: SDI analysis result

    Returns:
        List of feedback strings
    """
    feedback = []

    if result.total_multi_hit_events == 0:
        return ["No multi-hit moves detected in this game."]

    # Overall efficiency
    eff = result.overall_sdi_efficiency
    if eff < 0.3:
        feedback.append(
            f"SDI needs significant work ({eff:.0%} efficiency). "
            "Practice mashing stick during hitlag on multi-hit moves."
        )
    elif eff < 0.5:
        feedback.append(
            f"SDI is below average ({eff:.0%} efficiency). "
            "Try to input more stick movements during hitlag."
        )
    elif eff < 0.7:
        feedback.append(
            f"SDI is decent ({eff:.0%} efficiency). "
            "Focus on consistent direction to maximize escape potential."
        )
    else:
        feedback.append(f"Strong SDI! ({eff:.0%} efficiency)")

    # Escape rate
    if result.escape_rate > 0.5:
        feedback.append(
            f"Great escape rate ({result.escape_rate:.0%}) from multi-hit moves!"
        )
    elif result.escape_rate < 0.2 and result.total_multi_hit_events >= 3:
        feedback.append(
            "Rarely escaping multi-hit moves. SDI away from the attacker."
        )

    # Move-specific feedback
    worst = result.get_worst_matchups(2)
    for move, eff in worst:
        if eff < 0.3:
            feedback.append(f"Struggling to SDI {move} - focus on mashing during hitlag.")

    return feedback
