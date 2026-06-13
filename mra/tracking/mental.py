"""Mental state inference system.

Infers player mental/emotional state from gameplay indicators:
- Input diversity (variety of options used)
- Tech skill level (L-cancel rate, tech rate vs baseline)
- Aggression/defensive indices
- Pattern repetition (autopilot detection)

States: FOCUSED, AUTOPILOT, TILTED, PANICKING, DEFEATED
"""

import logging
from collections import Counter, deque
from dataclasses import dataclass, field

from mra.parsing.action_states import (
    AERIAL_ATTACK_STATES,
    DODGE_STATES,
    GRAB_STATES,
    GROUNDED_ATTACK_STATES,
    ROLL_STATES,
    SHIELD_STATES,
)
from mra.parsing.types import FrameData
from mra.tracking.models import (
    MentalState,
    MentalStateSnapshot,
)

logger = logging.getLogger(__name__)

# Window sizes for analysis
INPUT_WINDOW = 300  # 5 seconds of inputs
TECH_WINDOW = 600   # 10 seconds for tech skill
ACTION_WINDOW = 180  # 3 seconds for action counting

# Thresholds for state inference
AUTOPILOT_THRESHOLD = 0.7   # Repetition score above this = autopilot
PANIC_ACTION_RATE = 4.0     # Actions per second above this = panicking
TILT_AGGRESSION = 0.8       # Aggression index above this after loss = tilted
DEFEATED_ACTION_RATE = 1.0  # Actions per second below this = defeated


@dataclass
class MentalStateIndicators:
    """Intermediate indicators for mental state inference."""
    # Diversity (0-1, higher = more diverse)
    action_diversity: float = 0.5
    option_diversity: float = 0.5

    # Technical execution
    lcancel_rate: float = 0.0
    tech_rate: float = 0.0
    baseline_lcancel: float = 0.0
    baseline_tech: float = 0.0

    # Tempo
    actions_per_second: float = 2.0
    input_frequency: float = 0.0

    # Tendency
    aggression_index: float = 0.5  # 0 = defensive, 1 = aggressive
    defensive_index: float = 0.5  # Shield, roll, spot dodge usage

    # Patterns
    repetition_score: float = 0.0  # 0 = varied, 1 = same thing
    recent_options: list[int] = field(default_factory=list)

    # Context
    recently_lost_stock: bool = False
    recently_took_stock: bool = False
    stock_deficit: int = 0


class MentalStateAnalyzer:
    """Analyzes gameplay to infer mental state."""

    def __init__(self):
        """Initialize analyzer."""
        self._action_history: deque[int] = deque(maxlen=INPUT_WINDOW)
        self._input_times: deque[int] = deque(maxlen=INPUT_WINDOW)
        self._tech_attempts: list[bool] = []
        self._lcancel_attempts: list[bool] = []
        self._prev_state = 0
        self._prev_stocks = 4
        self._frame_count = 0
        self._game_number = 0

        # Baseline skill (from session start)
        self._baseline_lcancel = 0.0
        self._baseline_tech = 0.0
        self._baseline_set = False

        # Recent stock events
        self._stock_lost_frame = -9999
        self._stock_taken_frame = -9999

    def reset(self, game_number: int = 0) -> None:
        """Reset for a new game."""
        self._action_history.clear()
        self._input_times.clear()
        self._tech_attempts = []
        self._lcancel_attempts = []
        self._prev_state = 0
        self._prev_stocks = 4
        self._frame_count = 0
        self._game_number = game_number
        self._stock_lost_frame = -9999
        self._stock_taken_frame = -9999

    def set_baseline(self, lcancel_rate: float, tech_rate: float) -> None:
        """Set baseline tech skill from early games.

        Args:
            lcancel_rate: Player's baseline L-cancel rate
            tech_rate: Player's baseline tech rate
        """
        self._baseline_lcancel = lcancel_rate
        self._baseline_tech = tech_rate
        self._baseline_set = True
        logger.debug(f"Set baseline: L-cancel={lcancel_rate:.1%}, Tech={tech_rate:.1%}")

    def process_frame(self, frame: FrameData) -> None:
        """Process a single frame of gameplay.

        Args:
            frame: Frame data to process
        """
        player = frame.player
        current_state = player.action_state
        current_stocks = player.stocks

        self._frame_count += 1

        # Track action transitions
        if current_state != self._prev_state:
            self._action_history.append(current_state)
            self._input_times.append(self._frame_count)

        # Track stock changes
        if current_stocks < self._prev_stocks:
            self._stock_lost_frame = self._frame_count
        # Check opponent stocks would require frame.opponent

        self._prev_state = current_state
        self._prev_stocks = current_stocks

    def record_tech(self, successful: bool) -> None:
        """Record a tech attempt.

        Args:
            successful: Whether the tech was successful
        """
        self._tech_attempts.append(successful)

    def record_lcancel(self, successful: bool) -> None:
        """Record an L-cancel attempt.

        Args:
            successful: Whether the L-cancel was successful
        """
        self._lcancel_attempts.append(successful)

    def get_indicators(self, frame: FrameData) -> MentalStateIndicators:
        """Calculate current mental state indicators.

        Args:
            frame: Current frame for context

        Returns:
            Calculated indicators
        """
        indicators = MentalStateIndicators()

        # Action diversity
        if len(self._action_history) >= 10:
            unique_actions = len(set(self._action_history))
            total_actions = len(self._action_history)
            indicators.action_diversity = min(1.0, unique_actions / max(total_actions * 0.3, 1))

            # Option diversity (what percentage of action types are used)
            action_types = self._categorize_actions(list(self._action_history))
            indicators.option_diversity = min(1.0, len(action_types) / 6.0)

        # Technical execution
        if self._lcancel_attempts:
            indicators.lcancel_rate = sum(self._lcancel_attempts) / len(self._lcancel_attempts)
        if self._tech_attempts:
            indicators.tech_rate = sum(self._tech_attempts) / len(self._tech_attempts)

        indicators.baseline_lcancel = self._baseline_lcancel
        indicators.baseline_tech = self._baseline_tech

        # Tempo (actions per second)
        if len(self._input_times) >= 2 and self._frame_count > 60:
            recent_times = [t for t in self._input_times if t > self._frame_count - 180]
            if len(recent_times) >= 2:
                time_span = (max(recent_times) - min(recent_times)) / 60  # in seconds
                if time_span > 0:
                    indicators.actions_per_second = len(recent_times) / time_span

        # Aggression/defensive indices
        offensive_actions = 0
        defensive_actions = 0

        for state in list(self._action_history)[-60:]:  # Last second
            if state in AERIAL_ATTACK_STATES or state in GROUNDED_ATTACK_STATES or state in GRAB_STATES:
                offensive_actions += 1
            elif state in SHIELD_STATES or state in ROLL_STATES or state in DODGE_STATES:
                defensive_actions += 1

        total_actions = offensive_actions + defensive_actions
        if total_actions > 0:
            indicators.aggression_index = offensive_actions / total_actions
            indicators.defensive_index = defensive_actions / total_actions

        # Repetition score
        indicators.repetition_score = self._calculate_repetition()
        indicators.recent_options = list(self._action_history)[-30:]

        # Stock context
        indicators.recently_lost_stock = (self._frame_count - self._stock_lost_frame) < 300
        indicators.recently_took_stock = (self._frame_count - self._stock_taken_frame) < 300
        indicators.stock_deficit = frame.opponent.stocks - frame.player.stocks

        return indicators

    def infer_state(self, frame: FrameData) -> MentalStateSnapshot:
        """Infer mental state from current gameplay.

        Args:
            frame: Current frame

        Returns:
            Mental state snapshot with confidence and evidence
        """
        indicators = self.get_indicators(frame)

        # Collect evidence for each state
        scores: dict[MentalState, float] = {
            MentalState.FOCUSED: 0.0,
            MentalState.AUTOPILOT: 0.0,
            MentalState.TILTED: 0.0,
            MentalState.PANICKING: 0.0,
            MentalState.DEFEATED: 0.0,
        }
        evidence: list[str] = []

        # FOCUSED indicators
        if indicators.action_diversity > 0.6:
            scores[MentalState.FOCUSED] += 0.3
            evidence.append("High action diversity")
        if self._baseline_set and indicators.lcancel_rate >= self._baseline_lcancel * 0.95:
            scores[MentalState.FOCUSED] += 0.3
            evidence.append("Maintaining tech skill")
        if 2.0 <= indicators.actions_per_second <= 3.5:
            scores[MentalState.FOCUSED] += 0.2
            evidence.append("Measured pace")

        # AUTOPILOT indicators
        if indicators.repetition_score > AUTOPILOT_THRESHOLD:
            scores[MentalState.AUTOPILOT] += 0.5
            evidence.append(f"Repetitive patterns ({indicators.repetition_score:.0%})")
        if indicators.action_diversity < 0.3:
            scores[MentalState.AUTOPILOT] += 0.3
            evidence.append("Low action variety")
        if self._baseline_set and indicators.lcancel_rate < self._baseline_lcancel * 0.8:
            scores[MentalState.AUTOPILOT] += 0.2
            evidence.append("Declining tech skill")

        # TILTED indicators
        if indicators.recently_lost_stock and indicators.aggression_index > TILT_AGGRESSION:
            scores[MentalState.TILTED] += 0.5
            evidence.append("Aggressive after stock loss")
        if indicators.stock_deficit >= 2 and indicators.aggression_index > 0.7:
            scores[MentalState.TILTED] += 0.3
            evidence.append("Down stocks, playing aggressive")
        if indicators.recently_lost_stock and indicators.repetition_score > 0.5:
            scores[MentalState.TILTED] += 0.2
            evidence.append("Autopilot after losing stock")

        # PANICKING indicators
        if indicators.actions_per_second > PANIC_ACTION_RATE:
            scores[MentalState.PANICKING] += 0.4
            evidence.append(f"Fast inputs ({indicators.actions_per_second:.1f}/sec)")
        if indicators.defensive_index > 0.7:
            scores[MentalState.PANICKING] += 0.3
            evidence.append("Excessive defensive options")
        if indicators.stock_deficit >= 2 and indicators.defensive_index > 0.6:
            scores[MentalState.PANICKING] += 0.3
            evidence.append("Defensive while down stocks")

        # DEFEATED indicators
        if indicators.actions_per_second < DEFEATED_ACTION_RATE:
            scores[MentalState.DEFEATED] += 0.5
            evidence.append("Very slow play")
        if indicators.stock_deficit >= 3:
            scores[MentalState.DEFEATED] += 0.3
            evidence.append("Large stock deficit")
        if indicators.action_diversity < 0.2 and indicators.actions_per_second < 1.5:
            scores[MentalState.DEFEATED] += 0.2
            evidence.append("Minimal engagement")

        # Find highest scoring state
        best_state = max(scores, key=scores.get)  # type: ignore
        best_score = scores[best_state]

        # Calculate confidence
        total_score = sum(scores.values())
        confidence = best_score / total_score if total_score > 0 else 0.5

        # Filter evidence to most relevant
        relevant_evidence = [e for e in evidence if best_state.value.lower() in e.lower() or
                           any(kw in e.lower() for kw in ["diversity", "tech", "pace", "aggressive", "defensive"])][:3]

        return MentalStateSnapshot(
            timestamp_frame=self._frame_count,
            game_number=self._game_number,
            input_diversity=indicators.action_diversity,
            tech_skill_level=indicators.lcancel_rate / max(self._baseline_lcancel, 0.5) if self._baseline_set else 1.0,
            aggression_index=indicators.aggression_index,
            defensive_index=indicators.defensive_index,
            autopilot_score=indicators.repetition_score,
            inferred_state=best_state,
            confidence=confidence,
            evidence=relevant_evidence or evidence[:3],
        )

    def _categorize_actions(self, actions: list[int]) -> set[str]:
        """Categorize actions into types."""
        types = set()
        for action in actions:
            if action in AERIAL_ATTACK_STATES:
                types.add("aerial")
            elif action in GROUNDED_ATTACK_STATES:
                types.add("ground_attack")
            elif action in GRAB_STATES:
                types.add("grab")
            elif action in SHIELD_STATES:
                types.add("shield")
            elif action in ROLL_STATES or action in DODGE_STATES:
                types.add("dodge")
        return types

    def _calculate_repetition(self) -> float:
        """Calculate how repetitive recent actions are."""
        if len(self._action_history) < 10:
            return 0.0

        recent = list(self._action_history)[-30:]
        if len(recent) < 10:
            return 0.0

        # Count most common action
        counter = Counter(recent)
        most_common_count = counter.most_common(1)[0][1]

        # Repetition = most common / total
        return most_common_count / len(recent)


def analyze_game_mental_state(
    frames: list[FrameData],
    baseline_lcancel: float = 0.0,
    baseline_tech: float = 0.0,
    game_number: int = 0,
    sample_interval: int = 300,  # Every 5 seconds
) -> list[MentalStateSnapshot]:
    """Analyze mental state throughout a game.

    Args:
        frames: All frames from the game
        baseline_lcancel: Player's baseline L-cancel rate
        baseline_tech: Player's baseline tech rate
        game_number: Game number in session
        sample_interval: How often to sample state (in frames)

    Returns:
        List of mental state snapshots at intervals
    """
    analyzer = MentalStateAnalyzer()
    analyzer.reset(game_number)

    if baseline_lcancel > 0 or baseline_tech > 0:
        analyzer.set_baseline(baseline_lcancel, baseline_tech)

    snapshots: list[MentalStateSnapshot] = []

    for i, frame in enumerate(frames):
        analyzer.process_frame(frame)

        # Sample at intervals
        if i > 0 and i % sample_interval == 0:
            snapshot = analyzer.infer_state(frame)
            snapshots.append(snapshot)

    # Final snapshot at end of game
    if frames:
        final = analyzer.infer_state(frames[-1])
        snapshots.append(final)

    return snapshots


def get_average_mental_state(snapshots: list[MentalStateSnapshot]) -> MentalState:
    """Get the most common mental state from snapshots.

    Args:
        snapshots: List of mental state snapshots

    Returns:
        Most common state
    """
    if not snapshots:
        return MentalState.FOCUSED

    counter = Counter(s.inferred_state for s in snapshots)
    return counter.most_common(1)[0][0]
