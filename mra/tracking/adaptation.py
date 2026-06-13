"""Adaptation tracking and scoring.

Tracks how well players adapt to opponent patterns:
- Detects opponent patterns being used against you
- Tracks when/if you adapt to those patterns
- Grades adaptation speed and effectiveness
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional
from uuid import uuid4

from mra.parsing.action_states import (
    HITSTUN_STATES,
    SHIELD_STATES,
    DODGE_STATES,
)
from mra.parsing.types import FrameData, Stage
from mra.tracking.models import (
    AdaptationEvent,
    Grade,
    SituationalContext,
)
from mra.tracking.context import ContextExtractor
from mra.tracking.patterns import PatternDetector

logger = logging.getLogger(__name__)

# Grading thresholds (in occurrences)
GRADE_THRESHOLDS = {
    Grade.A: 2,   # Adapted after 1-2 times getting hit
    Grade.B: 4,   # Adapted after 3-4 times
    Grade.C: 6,   # Adapted after 5-6 times
    Grade.D: 10,  # Adapted after 7-10 times
    Grade.F: 999, # Never adapted or >10 times
}


@dataclass
class OpponentPattern:
    """Tracking data for a single opponent pattern."""
    pattern_id: str = field(default_factory=lambda: str(uuid4())[:8])
    description: str = ""
    first_frame: int = 0
    first_game: int = 0

    # How often opponent used this
    times_used: int = 0
    times_hit_you: int = 0

    # Your response
    times_blocked: int = 0
    times_dodged: int = 0
    times_punished: int = 0

    # Frames/games where you started defending
    first_defend_frame: Optional[int] = None
    first_defend_game: Optional[int] = None

    def is_adapted(self) -> bool:
        """Check if player has adapted to this pattern."""
        if self.times_used < 3:
            return False
        # Adapted = defending more than getting hit recently
        recent_success = self.times_blocked + self.times_dodged + self.times_punished
        return recent_success > self.times_hit_you * 0.5


class AdaptationTracker:
    """Tracks adaptation to opponent patterns across a session."""

    def __init__(self):
        """Initialize tracker."""
        self.context_extractor = ContextExtractor()
        self.opponent_detector = PatternDetector()

        # Track opponent patterns
        self._opponent_patterns: dict[str, OpponentPattern] = {}

        # Session tracking
        self._current_game = 0
        self._current_frame = 0
        self._prev_player_state = 0
        self._prev_opponent_state = 0

        # Track recent hits on player
        self._recent_hits_by_pattern: dict[str, list[int]] = defaultdict(list)

    def reset(self) -> None:
        """Reset for a new session."""
        self._opponent_patterns.clear()
        self._recent_hits_by_pattern.clear()
        self._current_game = 0
        self._current_frame = 0
        self.context_extractor.reset()
        self.opponent_detector.reset()

    def start_game(self, game_number: int) -> None:
        """Start tracking a new game.

        Args:
            game_number: Game number in session (0-indexed)
        """
        self._current_game = game_number
        self._current_frame = 0
        self.context_extractor.reset()

    def process_frame(self, frame: FrameData, stage: Stage) -> None:
        """Process a frame looking for opponent patterns and adaptations.

        Args:
            frame: Current frame data
            stage: Current stage
        """
        self._current_frame = frame.frame_number
        player = frame.player
        opponent = frame.opponent

        player_state = player.action_state
        opponent_state = opponent.action_state

        # Check if opponent is attacking and what context
        if self._is_attacking(opponent_state) and not self._is_attacking(self._prev_opponent_state):
            # New opponent attack - extract context and track pattern
            context = self.context_extractor.extract(frame, stage)
            pattern_key = self._get_pattern_key(context, opponent_state)

            if pattern_key not in self._opponent_patterns:
                self._opponent_patterns[pattern_key] = OpponentPattern(
                    description=f"Attack in {context.advantage_state.value}",
                    first_frame=self._current_frame,
                    first_game=self._current_game,
                )

            self._opponent_patterns[pattern_key].times_used += 1

        # Check if player got hit
        if player_state in HITSTUN_STATES and self._prev_player_state not in HITSTUN_STATES:
            # Player just got hit - attribute to most recent opponent pattern
            recent_pattern = self._find_recent_opponent_pattern()
            if recent_pattern:
                self._opponent_patterns[recent_pattern].times_hit_you += 1
                self._recent_hits_by_pattern[recent_pattern].append(self._current_frame)

        # Check if player defended successfully
        if self._prev_player_state in HITSTUN_STATES or self._is_attacking(self._prev_opponent_state):
            recent_pattern = self._find_recent_opponent_pattern()
            if recent_pattern:
                # Check what player did
                if player_state in SHIELD_STATES:
                    self._opponent_patterns[recent_pattern].times_blocked += 1
                    self._mark_first_defense(recent_pattern)
                elif player_state in DODGE_STATES:
                    self._opponent_patterns[recent_pattern].times_dodged += 1
                    self._mark_first_defense(recent_pattern)
                elif self._is_attacking(player_state) and opponent_state in HITSTUN_STATES:
                    self._opponent_patterns[recent_pattern].times_punished += 1
                    self._mark_first_defense(recent_pattern)

        self._prev_player_state = player_state
        self._prev_opponent_state = opponent_state

    def _is_attacking(self, state: int) -> bool:
        """Check if a state is an attack."""
        # Attack states are generally 0x2C-0x40 for ground, 0x41-0x4C for aerials
        return (0x2C <= state <= 0x4C) or (0x127 <= state <= 0x138)

    def _get_pattern_key(self, context: SituationalContext, attack_state: int) -> str:
        """Generate a key for an opponent pattern."""
        return f"{context.advantage_state.value}|{context.stage_region.value}|{attack_state}"

    def _find_recent_opponent_pattern(self) -> Optional[str]:
        """Find the most recently used opponent pattern."""
        self._current_frame - 30  # Within last half second
        for key, pattern in self._opponent_patterns.items():
            if pattern.times_used > 0:
                return key
        return None

    def _mark_first_defense(self, pattern_key: str) -> None:
        """Mark first successful defense against a pattern."""
        pattern = self._opponent_patterns.get(pattern_key)
        if pattern and pattern.first_defend_frame is None:
            pattern.first_defend_frame = self._current_frame
            pattern.first_defend_game = self._current_game

    def get_adaptation_events(self) -> list[AdaptationEvent]:
        """Generate adaptation events from tracked data.

        Returns:
            List of adaptation events for the session
        """
        events: list[AdaptationEvent] = []

        for key, pattern in self._opponent_patterns.items():
            if pattern.times_used < 3:
                # Not enough data
                continue

            # Check if adapted
            adapted = pattern.is_adapted()
            frames_to_adapt = None
            games_to_adapt = None

            if adapted and pattern.first_defend_frame:
                frames_to_adapt = pattern.first_defend_frame - pattern.first_frame
                games_to_adapt = pattern.first_defend_game - pattern.first_game if pattern.first_defend_game else 0

            # Grade the adaptation
            grade, explanation = self._grade_adaptation(pattern, adapted)

            event = AdaptationEvent(
                event_id=pattern.pattern_id,
                opponent_pattern=pattern.description,
                first_occurrence_frame=pattern.first_frame,
                times_opponent_used=pattern.times_used,
                times_you_got_hit=pattern.times_hit_you,
                adapted=adapted,
                frames_to_adapt=frames_to_adapt,
                games_to_adapt=games_to_adapt,
                adaptation_action=self._describe_adaptation(pattern) if adapted else None,
                adaptation_grade=grade,
                explanation=explanation,
            )

            events.append(event)

        # Sort by grade (worst first for improvement focus)
        grade_order = [Grade.F, Grade.D, Grade.C, Grade.B, Grade.A]
        events.sort(key=lambda e: grade_order.index(e.adaptation_grade))

        return events

    def _grade_adaptation(
        self,
        pattern: OpponentPattern,
        adapted: bool,
    ) -> tuple[Grade, str]:
        """Grade how well the player adapted.

        Args:
            pattern: The opponent pattern data
            adapted: Whether player adapted

        Returns:
            (Grade, explanation)
        """
        if not adapted:
            if pattern.times_hit_you >= 5:
                return Grade.F, (
                    f"Got hit {pattern.times_hit_you} times by this pattern. "
                    "Need to recognize and counter."
                )
            else:
                return Grade.D, (
                    f"Still getting hit by this pattern ({pattern.times_hit_you} times)."
                )

        # Calculate how many hits before adapting
        hits_before_adapt = pattern.times_hit_you - (pattern.times_blocked + pattern.times_dodged + pattern.times_punished)
        hits_before_adapt = max(1, hits_before_adapt)

        if hits_before_adapt <= GRADE_THRESHOLDS[Grade.A]:
            return Grade.A, "Quick adaptation - recognized and countered fast."
        elif hits_before_adapt <= GRADE_THRESHOLDS[Grade.B]:
            return Grade.B, "Good adaptation - adjusted within a few exchanges."
        elif hits_before_adapt <= GRADE_THRESHOLDS[Grade.C]:
            return Grade.C, "Decent adaptation - took some time but adjusted."
        elif hits_before_adapt <= GRADE_THRESHOLDS[Grade.D]:
            return Grade.D, "Slow adaptation - consider anticipating patterns sooner."
        else:
            return Grade.F, "Very slow adaptation - work on pattern recognition."

    def _describe_adaptation(self, pattern: OpponentPattern) -> str:
        """Describe how the player adapted."""
        if pattern.times_punished > pattern.times_blocked and pattern.times_punished > pattern.times_dodged:
            return "Started punishing the pattern"
        elif pattern.times_blocked > pattern.times_dodged:
            return "Started shielding the approach"
        elif pattern.times_dodged > 0:
            return "Started dodging/evading"
        else:
            return "Started defending"

    def calculate_session_score(self) -> float:
        """Calculate overall adaptation score for the session.

        Returns:
            Score from 0.0 (no adaptation) to 1.0 (perfect adaptation)
        """
        events = self.get_adaptation_events()
        if not events:
            return 0.5  # Neutral if no data

        # Weight by grade
        grade_scores = {
            Grade.A: 1.0,
            Grade.B: 0.8,
            Grade.C: 0.6,
            Grade.D: 0.4,
            Grade.F: 0.2,
        }

        # Weight more by patterns that were used more often
        total_weight = 0.0
        weighted_score = 0.0

        for event in events:
            weight = event.times_opponent_used
            weighted_score += grade_scores[event.adaptation_grade] * weight
            total_weight += weight

        if total_weight == 0:
            return 0.5

        return weighted_score / total_weight


def track_adaptation(
    games: list[list[FrameData]],
    stage: Stage,
) -> tuple[list[AdaptationEvent], float]:
    """Track adaptation across a session of games.

    Args:
        games: List of games, each game is a list of frames
        stage: Stage played on

    Returns:
        (List of adaptation events, overall score)
    """
    tracker = AdaptationTracker()
    tracker.reset()

    for game_num, frames in enumerate(games):
        tracker.start_game(game_num)
        for frame in frames:
            tracker.process_frame(frame, stage)

    events = tracker.get_adaptation_events()
    score = tracker.calculate_session_score()

    logger.info(f"Tracked {len(events)} adaptation events, score: {score:.2f}")
    return events, score
