"""Habit pattern detection algorithm.

Detects recurring behavioral patterns by:
1. Tracking actions taken in specific situations
2. Computing frequency and success rates
3. Identifying exploitable tendencies
4. Providing positive context (alternatives used)
"""

import logging
from collections import defaultdict
from datetime import datetime
from uuid import uuid4

from mra.parsing.action_states import (
    ACTIONABLE_STATES,
    AERIAL_ATTACK_STATES,
    DODGE_STATES,
    GRAB_STATES,
    GROUNDED_ATTACK_STATES,
    HITSTUN_STATES,
    LEDGE_STATES,
    ROLL_STATES,
    SHIELD_STATES,
)
from mra.parsing.types import FrameData, Stage
from mra.tracking.context import ContextExtractor
from mra.tracking.models import (
    ActionCategory,
    ActionWithRate,
    Exploitability,
    HabitPattern,
    Outcome,
    SituationalContext,
    Trend,
)

logger = logging.getLogger(__name__)

# Thresholds for exploitability
EXPLOITABILITY_THRESHOLDS = {
    Exploitability.LOW: 0.30,
    Exploitability.MEDIUM: 0.50,
    Exploitability.HIGH: 0.70,
    Exploitability.CRITICAL: 0.85,
}

# Minimum sample size for pattern detection
MIN_SAMPLE_SIZE = 5

# Trend calculation thresholds
TREND_CHANGE_THRESHOLD = 0.10  # 10% change required to not be "stable"
TREND_MIN_HISTORICAL_SAMPLES = 10  # Need at least this many historical samples

# State to action category mappings
STATE_TO_ACTION = {}

# Build mapping from action states to action categories
for state in ROLL_STATES:
    STATE_TO_ACTION[state] = ActionCategory.ROLL_FORWARD  # Will refine by direction
for state in DODGE_STATES:
    STATE_TO_ACTION[state] = ActionCategory.SPOT_DODGE
for state in SHIELD_STATES:
    STATE_TO_ACTION[state] = ActionCategory.SHIELD
for state in GRAB_STATES:
    STATE_TO_ACTION[state] = ActionCategory.GRAB
for state in AERIAL_ATTACK_STATES:
    STATE_TO_ACTION[state] = ActionCategory.AERIAL
for state in GROUNDED_ATTACK_STATES:
    STATE_TO_ACTION[state] = ActionCategory.TILT  # Will refine
for state in LEDGE_STATES:
    # Will be refined by specific state
    STATE_TO_ACTION[state] = ActionCategory.LEDGE_GETUP


class PatternDetector:
    """Detects behavioral patterns from game data."""

    def __init__(self):
        """Initialize pattern detector."""
        self.context_extractor = ContextExtractor()

        # Pattern data: context_key -> action -> observations
        self._observations: dict[str, dict[ActionCategory, list[Outcome]]] = defaultdict(
            lambda: defaultdict(list)
        )

        # Track when patterns were first/last seen
        self._first_seen: dict[str, datetime] = {}
        self._last_seen: dict[str, datetime] = {}

    def reset(self) -> None:
        """Reset detector state."""
        self._observations.clear()
        self._first_seen.clear()
        self._last_seen.clear()
        self.context_extractor.reset()

    def observe(
        self,
        context: SituationalContext,
        action: ActionCategory,
        outcome: Outcome,
    ) -> None:
        """Record an observation of player behavior.

        Args:
            context: Situational context when decision was made
            action: Action the player took
            outcome: Result of the action
        """
        key = context.to_key()
        self._observations[key][action].append(outcome)

        now = datetime.now()
        if key not in self._first_seen:
            self._first_seen[key] = now
        self._last_seen[key] = now

    def detect_action(
        self,
        current_state: int,
        prev_state: int,
        facing_direction: float = 1.0,
    ) -> ActionCategory:
        """Detect what action category a state represents.

        Args:
            current_state: Current action state
            prev_state: Previous action state
            facing_direction: Player facing direction (1.0 = right, -1.0 = left)

        Returns:
            Detected action category
        """
        # Check state mappings
        if current_state in STATE_TO_ACTION:
            action = STATE_TO_ACTION[current_state]

            # Refine roll direction
            if action in (ActionCategory.ROLL_FORWARD, ActionCategory.ROLL_BACK):
                # Roll forward/back based on direction faced
                # State values: 0xE9 = roll forward, 0xEA = roll back
                if current_state == 0xE9:
                    return ActionCategory.ROLL_FORWARD
                elif current_state == 0xEA:
                    return ActionCategory.ROLL_BACK

            return action

        # Check for movement
        # Dash states: 0x14 = dash, 0x15-0x18 = run
        if current_state in (0x14, 0x15, 0x16, 0x17, 0x18):
            if facing_direction > 0:
                return ActionCategory.DASH_FORWARD
            else:
                return ActionCategory.DASH_BACK

        # Jump states: 0x18-0x1A = jump squat, 0x1B-0x1C = jump
        if current_state in range(0x18, 0x1D):
            return ActionCategory.JUMP

        # Wait/Stand
        if current_state in ACTIONABLE_STATES:
            return ActionCategory.WAIT

        return ActionCategory.OTHER

    def determine_outcome(
        self,
        player_hit_opponent: bool,
        player_got_hit: bool,
        escaped_disadvantage: bool = False,
    ) -> Outcome:
        """Determine the outcome of an action.

        Args:
            player_hit_opponent: Player's attack connected
            player_got_hit: Player was hit after the action
            escaped_disadvantage: Player escaped a bad situation

        Returns:
            Outcome category
        """
        if player_hit_opponent:
            return Outcome.HIT
        elif player_got_hit:
            return Outcome.PUNISHED
        elif escaped_disadvantage:
            return Outcome.ESCAPED
        else:
            return Outcome.NEUTRAL

    def process_frames(
        self,
        frames: list[FrameData],
        stage: Stage,
    ) -> list[tuple[SituationalContext, ActionCategory, Outcome]]:
        """Process a sequence of frames and record observations.

        Args:
            frames: List of frame data from a game
            stage: Current stage

        Returns:
            List of (context, action, outcome) tuples observed
        """
        self.context_extractor.reset()
        observations: list[tuple[SituationalContext, ActionCategory, Outcome]] = []

        prev_state = 0
        prev_context: SituationalContext | None = None
        current_action: ActionCategory | None = None

        for i, frame in enumerate(frames):
            player = frame.player

            # Extract context
            context = self.context_extractor.extract(frame, stage)

            # Detect action transitions
            current_state = player.action_state
            if current_state != prev_state:
                # New action started
                if current_action is not None and prev_context is not None:
                    # Determine outcome of previous action
                    # Look ahead a bit to see if we got hit
                    player_hit = False
                    player_got_hit = False

                    # Check next 30 frames for outcome
                    for j in range(i, min(i + 30, len(frames))):
                        future = frames[j]
                        if future.opponent.action_state in HITSTUN_STATES:
                            player_hit = True
                        if future.player.action_state in HITSTUN_STATES:
                            player_got_hit = True

                    outcome = self.determine_outcome(player_hit, player_got_hit)

                    # Record observation
                    self.observe(prev_context, current_action, outcome)
                    observations.append((prev_context, current_action, outcome))

                # Start tracking new action
                current_action = self.detect_action(
                    current_state, prev_state, player.facing_direction
                )
                prev_context = context

            prev_state = current_state

        logger.debug(
            f"Processed {len(frames)} frames, found {len(observations)} action observations"
        )
        return observations

    def get_patterns(
        self,
        min_sample_size: int = MIN_SAMPLE_SIZE,
        historical_patterns: list[HabitPattern] | None = None,
    ) -> list[HabitPattern]:
        """Generate detected patterns from observations.

        Args:
            min_sample_size: Minimum observations for a pattern to be valid
            historical_patterns: Previous session patterns for trend calculation

        Returns:
            List of detected habit patterns
        """
        patterns: list[HabitPattern] = []

        for context_key, actions in self._observations.items():
            # Calculate total observations in this context
            total_in_context = sum(len(outcomes) for outcomes in actions.values())

            if total_in_context < min_sample_size:
                continue

            # Get all actions with their rates
            action_rates: list[ActionWithRate] = []
            for action, outcomes in actions.items():
                sample_size = len(outcomes)
                if sample_size == 0:
                    continue

                frequency = sample_size / total_in_context

                # Calculate success and punishment rates
                hit_count = sum(1 for o in outcomes if o == Outcome.HIT)
                sum(1 for o in outcomes if o == Outcome.PUNISHED)
                escape_count = sum(1 for o in outcomes if o == Outcome.ESCAPED)

                success_rate = (hit_count + escape_count) / sample_size

                action_rates.append(ActionWithRate(
                    action=action,
                    rate=frequency,
                    success_rate=success_rate,
                    sample_size=sample_size,
                ))

            if not action_rates:
                continue

            # Sort by frequency (most common first)
            action_rates.sort(key=lambda x: x.rate, reverse=True)
            most_common = action_rates[0]

            # Determine exploitability
            exploitability, reason = self._calculate_exploitability(
                most_common, action_rates, actions
            )

            # Calculate trend from historical data
            trend, trend_confidence = self._calculate_trend(
                current_frequency=most_common.rate,
                current_sample_size=most_common.sample_size,
                context_key=context_key,
                action=most_common.action,
                historical_patterns=historical_patterns,
            )

            # Create pattern for most common action
            pattern = HabitPattern(
                pattern_id=str(uuid4())[:8],
                trigger=self._key_to_context(context_key),
                action=most_common.action,
                frequency=most_common.rate,
                sample_size=most_common.sample_size,
                punishment_rate=self._calculate_punishment_rate(actions[most_common.action]),
                success_rate=most_common.success_rate,
                outcomes=self._aggregate_outcomes(actions[most_common.action]),
                trend=trend,
                trend_confidence=trend_confidence,
                exploitability=exploitability,
                exploitability_reason=reason,
                alternatives=action_rates[1:4],  # Top 3 alternatives
                first_observed=self._first_seen.get(context_key),
                last_observed=self._last_seen.get(context_key),
            )

            patterns.append(pattern)

        # Sort by exploitability (most exploitable first)
        patterns.sort(
            key=lambda p: (
                list(Exploitability).index(p.exploitability),
                -p.frequency
            ),
            reverse=True
        )

        logger.info(f"Detected {len(patterns)} habit patterns")
        return patterns

    def _calculate_exploitability(
        self,
        most_common: ActionWithRate,
        all_actions: list[ActionWithRate],
        outcomes: dict[ActionCategory, list[Outcome]],
    ) -> tuple[Exploitability, str]:
        """Calculate how exploitable a pattern is.

        Args:
            most_common: The most frequent action
            all_actions: All actions with rates
            outcomes: Raw outcome data

        Returns:
            (Exploitability level, explanation string)
        """
        freq = most_common.rate
        punishment_rate = self._calculate_punishment_rate(outcomes[most_common.action])
        num_options = len([a for a in all_actions if a.rate > 0.1])

        # High frequency + high punishment = exploitable
        if freq >= 0.85:
            if punishment_rate > 0.3:
                return Exploitability.CRITICAL, (
                    f"You do this {freq:.0%} of the time and get punished {punishment_rate:.0%}. "
                    f"Opponent can easily exploit this."
                )
            else:
                return Exploitability.HIGH, (
                    f"Very predictable ({freq:.0%} frequency). Mix in alternatives."
                )

        if freq >= 0.70:
            if punishment_rate > 0.2:
                return Exploitability.HIGH, (
                    f"Too common ({freq:.0%}) with {punishment_rate:.0%} punishment rate."
                )
            else:
                return Exploitability.MEDIUM, (
                    f"Predictable pattern ({freq:.0%}), consider mixing up."
                )

        if freq >= 0.50:
            if punishment_rate > 0.25:
                return Exploitability.MEDIUM, (
                    f"Getting punished {punishment_rate:.0%} when using this option."
                )
            else:
                return Exploitability.LOW, (
                    f"Moderate frequency ({freq:.0%}), generally safe."
                )

        # Good mixup
        return Exploitability.LOW, (
            f"Well-mixed options ({num_options} viable alternatives used)."
        )

    def _calculate_punishment_rate(self, outcomes: list[Outcome]) -> float:
        """Calculate punishment rate from outcomes."""
        if not outcomes:
            return 0.0
        punished = sum(1 for o in outcomes if o == Outcome.PUNISHED)
        return punished / len(outcomes)

    def _aggregate_outcomes(self, outcomes: list[Outcome]) -> dict[Outcome, int]:
        """Aggregate outcomes into counts."""
        result: dict[Outcome, int] = {}
        for outcome in Outcome:
            count = sum(1 for o in outcomes if o == outcome)
            if count > 0:
                result[outcome] = count
        return result

    def _calculate_trend(
        self,
        current_frequency: float,
        current_sample_size: int,
        context_key: str,
        action: ActionCategory,
        historical_patterns: list[HabitPattern] | None,
    ) -> tuple[Trend, float]:
        """Calculate trend by comparing current frequency to historical data.

        Args:
            current_frequency: Current session's frequency for this pattern
            current_sample_size: Number of observations this session
            context_key: Context key for pattern matching
            action: Action being analyzed
            historical_patterns: Previous patterns to compare against

        Returns:
            (Trend direction, confidence 0.0-1.0)
        """
        if not historical_patterns:
            return Trend.STABLE, 0.0

        # Find matching historical pattern
        historical_match: HabitPattern | None = None
        for pattern in historical_patterns:
            if pattern.trigger.to_key() == context_key and pattern.action == action:
                historical_match = pattern
                break

        if not historical_match:
            # New pattern, no historical data
            return Trend.STABLE, 0.0

        historical_freq = historical_match.frequency
        historical_samples = historical_match.sample_size

        # Need sufficient historical data for reliable trend
        if historical_samples < TREND_MIN_HISTORICAL_SAMPLES:
            return Trend.STABLE, 0.0

        # Calculate frequency change
        freq_change = current_frequency - historical_freq

        # Determine trend direction
        if freq_change > TREND_CHANGE_THRESHOLD:
            trend = Trend.INCREASING
        elif freq_change < -TREND_CHANGE_THRESHOLD:
            trend = Trend.DECREASING
        else:
            trend = Trend.STABLE

        # Calculate confidence based on sample sizes
        # More samples in both current and historical = higher confidence
        sample_factor = min(1.0, current_sample_size / 20) * min(1.0, historical_samples / 50)
        change_magnitude = abs(freq_change) / max(historical_freq, 0.1)
        confidence = min(0.95, sample_factor * (0.5 + 0.5 * min(1.0, change_magnitude)))

        logger.debug(
            f"Trend for {action.value} in {context_key}: "
            f"{historical_freq:.2f} -> {current_frequency:.2f} = {trend.value} "
            f"(confidence: {confidence:.2f})"
        )

        return trend, confidence

    def _key_to_context(self, key: str) -> SituationalContext:
        """Convert a context key back to a SituationalContext.

        This is a simplified reconstruction - actual context has more fields.
        """
        from mra.tracking.models import AdvantageState, Distance, PressureContext, StageRegion

        parts = key.split("|")
        if len(parts) != 4:
            return SituationalContext()

        try:
            return SituationalContext(
                advantage_state=AdvantageState(parts[0]),
                pressure_context=PressureContext(parts[1]),
                opponent_distance=Distance(parts[2]),
                stage_region=StageRegion(parts[3]),
            )
        except ValueError:
            return SituationalContext()

    def merge_patterns(
        self,
        existing: list[HabitPattern],
        new: list[HabitPattern],
    ) -> list[HabitPattern]:
        """Merge new pattern observations with existing patterns.

        Args:
            existing: Previously detected patterns
            new: Newly detected patterns

        Returns:
            Merged pattern list
        """
        # Index existing by trigger key
        pattern_map: dict[str, HabitPattern] = {}
        for p in existing:
            key = p.trigger.to_key() + "|" + p.action.value
            pattern_map[key] = p

        for new_pattern in new:
            key = new_pattern.trigger.to_key() + "|" + new_pattern.action.value

            if key in pattern_map:
                # Merge with existing
                old = pattern_map[key]

                # Update statistics with weighted average
                total_samples = old.sample_size + new_pattern.sample_size
                if total_samples > 0:
                    old.frequency = (
                        (old.frequency * old.sample_size +
                         new_pattern.frequency * new_pattern.sample_size) / total_samples
                    )
                    old.punishment_rate = (
                        (old.punishment_rate * old.sample_size +
                         new_pattern.punishment_rate * new_pattern.sample_size) / total_samples
                    )
                    old.success_rate = (
                        (old.success_rate * old.sample_size +
                         new_pattern.success_rate * new_pattern.sample_size) / total_samples
                    )

                old.sample_size = total_samples
                old.last_observed = new_pattern.last_observed

                # Recalculate exploitability
                # (simplified - would ideally recompute from raw data)

            else:
                # New pattern
                pattern_map[key] = new_pattern

        return list(pattern_map.values())


# Module-level convenience
_default_detector: PatternDetector | None = None


def get_detector() -> PatternDetector:
    """Get the default pattern detector."""
    global _default_detector
    if _default_detector is None:
        _default_detector = PatternDetector()
    return _default_detector


def detect_patterns(
    frames: list[FrameData],
    stage: Stage,
    historical_patterns: list[HabitPattern] | None = None,
) -> list[HabitPattern]:
    """Detect patterns from a game's frames.

    Args:
        frames: List of frame data from a game
        stage: Current stage
        historical_patterns: Previous patterns for trend calculation

    Returns:
        List of detected habit patterns with trends calculated
    """
    detector = get_detector()
    detector.process_frames(frames, stage)
    return detector.get_patterns(historical_patterns=historical_patterns)
