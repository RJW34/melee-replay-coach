"""Neutral game analysis module.

Analyzes the neutral phase of gameplay including:
- Approach patterns and success rates
- Stage control and positioning
- Whiff punish rates
- Movement patterns (dash dancing, wavedashing)
- Spacing analysis
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from mra.parsing.types import ParsedGame
from mra.parsing.action_states import (
    ActionState,
    AERIAL_ATTACK_STATES,
    GROUNDED_ATTACK_STATES,
    SHIELD_STATES,
    is_in_hitstun,
)


class ApproachType(str, Enum):
    """Types of approach options."""
    DASH_ATTACK = "dash_attack"
    RUNNING_SHINE = "running_shine"  # Fox/Falco specific
    NAIR_APPROACH = "nair_approach"
    DAIR_APPROACH = "dair_approach"
    GRAB_APPROACH = "grab_approach"
    EMPTY_HOP = "empty_hop"
    WAVEDASH_IN = "wavedash_in"
    CROSS_UP = "cross_up"
    TOMAHAWK = "tomahawk"  # Empty jump to grab
    OTHER = "other"


class ApproachResult(str, Enum):
    """Result of an approach attempt."""
    HIT = "hit"
    SHIELDED = "shielded"
    WHIFFED = "whiffed"
    TRADED = "traded"
    GOT_HIT = "got_hit"
    GRABBED = "grabbed"


@dataclass
class ApproachEvent:
    """A single approach attempt."""
    frame: int
    approach_type: ApproachType
    result: ApproachResult
    damage_dealt: float = 0.0
    damage_taken: float = 0.0
    led_to_combo: bool = False
    from_position: tuple[float, float] = (0, 0)
    distance_traveled: float = 0.0


@dataclass
class WhiffPunish:
    """A whiff punish opportunity."""
    frame: int
    opponent_whiffed_move: str
    punish_successful: bool
    damage_dealt: float = 0.0
    frames_to_react: int = 0
    punish_starter: Optional[str] = None


@dataclass
class StageControlMetrics:
    """Stage control analysis."""
    center_stage_frames: int = 0  # Frames spent in center
    corner_frames: int = 0  # Frames spent in corner
    platform_frames: int = 0  # Frames on platforms
    ledge_frames: int = 0  # Frames on ledge
    offstage_frames: int = 0  # Frames offstage
    average_x_position: float = 0.0  # Average horizontal position
    position_variance: float = 0.0  # How much player moves around
    stage_control_percentage: float = 0.0  # Estimated % of game with stage control


@dataclass
class MovementMetrics:
    """Movement analysis."""
    dash_dances: int = 0
    wavedashes: int = 0
    wavelands: int = 0
    short_hops: int = 0
    full_hops: int = 0
    double_jumps_used: int = 0
    shield_drops: int = 0
    platform_movement_score: float = 0.0  # 0-1 rating of platform usage
    ground_movement_score: float = 0.0  # 0-1 rating of ground movement


@dataclass
class SpacingMetrics:
    """Spacing analysis."""
    average_engagement_distance: float = 0.0  # Distance when attacks start
    whiff_rate: float = 0.0  # % of attacks that whiff
    hits_at_max_range: int = 0  # Hits with good spacing
    hits_at_close_range: int = 0  # Hits up close
    got_whiff_punished: int = 0  # Times opponent punished our whiffs
    whiff_punished_opponent: int = 0  # Times we punished opponent whiffs


@dataclass
class NeutralAnalysisResult:
    """Complete neutral game analysis."""
    total_neutral_frames: int = 0
    neutral_wins: int = 0  # Times player won neutral
    neutral_losses: int = 0  # Times opponent won neutral
    neutral_win_rate: float = 0.0

    # Approach analysis
    approaches: list[ApproachEvent] = field(default_factory=list)
    approach_success_rate: float = 0.0
    best_approach_option: Optional[ApproachType] = None
    worst_approach_option: Optional[ApproachType] = None

    # Anti-approach
    anti_approach_success_rate: float = 0.0

    # Whiff punishes
    whiff_punishes: list[WhiffPunish] = field(default_factory=list)
    whiff_punish_rate: float = 0.0

    # Stage control
    stage_control: StageControlMetrics = field(default_factory=StageControlMetrics)

    # Movement
    movement: MovementMetrics = field(default_factory=MovementMetrics)

    # Spacing
    spacing: SpacingMetrics = field(default_factory=SpacingMetrics)

    # Opening types (how neutral was won)
    opening_types: dict[str, int] = field(default_factory=dict)


class NeutralAnalyzer:
    """Analyzes neutral game patterns."""

    # Stage position thresholds (Battlefield-ish)
    CENTER_THRESHOLD = 25.0  # Within 25 units of center = center stage
    CORNER_THRESHOLD = 50.0  # Beyond 50 units = corner
    PLATFORM_Y_THRESHOLD = 15.0  # Y position indicating platform
    OFFSTAGE_X_THRESHOLD = 68.0  # Beyond ledge

    # Distance thresholds for engagement
    CLOSE_RANGE = 15.0
    MID_RANGE = 35.0
    MAX_RANGE = 50.0

    # Frame windows
    WHIFF_WINDOW = 30  # Frames to punish a whiff
    APPROACH_WINDOW = 20  # Frames to determine approach result

    def __init__(self, stage_geometry: Optional[Any] = None):
        """Initialize analyzer.

        Args:
            stage_geometry: Optional stage-specific geometry (StageGeometry or dict)
        """
        if stage_geometry is not None:
            # Handle StageGeometry dataclass
            if hasattr(stage_geometry, 'ground_right'):
                # Calculate thresholds from stage geometry
                stage_width = abs(stage_geometry.ground_right - stage_geometry.ground_left)
                self.CENTER_THRESHOLD = stage_width * 0.2  # 20% from center
                self.CORNER_THRESHOLD = stage_width * 0.4  # 40% from center
                self.OFFSTAGE_X_THRESHOLD = abs(stage_geometry.ledge_right_x)
            elif isinstance(stage_geometry, dict):
                # Handle dict format
                self.CENTER_THRESHOLD = stage_geometry.get("center_threshold", self.CENTER_THRESHOLD)
                self.CORNER_THRESHOLD = stage_geometry.get("corner_threshold", self.CORNER_THRESHOLD)
                self.OFFSTAGE_X_THRESHOLD = stage_geometry.get("ledge_x", self.OFFSTAGE_X_THRESHOLD)

    def analyze(self, game: ParsedGame) -> NeutralAnalysisResult:
        """Perform complete neutral game analysis.

        Args:
            game: Parsed game data

        Returns:
            NeutralAnalysisResult with all metrics
        """
        result = NeutralAnalysisResult()

        if not game.frames or len(game.frames) < 60:
            return result

        # Analyze stage control and movement
        self._analyze_stage_control(game, result)
        self._analyze_movement(game, result)

        # Find neutral phases
        neutral_phases = self._identify_neutral_phases(game)
        result.total_neutral_frames = sum(end - start for start, end in neutral_phases)

        # Analyze approaches within neutral
        self._analyze_approaches(game, neutral_phases, result)

        # Analyze whiff punishes
        self._analyze_whiff_punishes(game, result)

        # Analyze spacing
        self._analyze_spacing(game, result)

        # Calculate neutral win rate
        total_neutral_outcomes = result.neutral_wins + result.neutral_losses
        if total_neutral_outcomes > 0:
            result.neutral_win_rate = result.neutral_wins / total_neutral_outcomes

        return result

    def _identify_neutral_phases(self, game: ParsedGame) -> list[tuple[int, int]]:
        """Identify frames where neutral is being played.

        Neutral is defined as:
        - Both players actionable (not in hitstun, knockdown, etc.)
        - Both players on stage
        - Neither player in extended combo/punish sequence
        """
        phases = []
        in_neutral = False
        neutral_start = 0

        for frame in game.frames:
            player = frame.player
            opponent = frame.opponent

            # Check if both are actionable and on stage
            both_actionable = (
                not is_in_hitstun(player.action_state) and
                not is_in_hitstun(opponent.action_state) and
                player.action_state not in {ActionState.DEAD_DOWN, ActionState.REBIRTH} and
                opponent.action_state not in {ActionState.DEAD_DOWN, ActionState.REBIRTH}
            )

            both_onstage = (
                abs(player.position_x) < self.OFFSTAGE_X_THRESHOLD and
                abs(opponent.position_x) < self.OFFSTAGE_X_THRESHOLD and
                player.position_y > -20 and
                opponent.position_y > -20
            )

            is_neutral = both_actionable and both_onstage

            if is_neutral and not in_neutral:
                # Entering neutral
                in_neutral = True
                neutral_start = frame.frame
            elif not is_neutral and in_neutral:
                # Exiting neutral
                in_neutral = False
                if frame.frame - neutral_start >= 30:  # Min 0.5 second
                    phases.append((neutral_start, frame.frame))

        # Handle game ending in neutral
        if in_neutral and game.frames:
            phases.append((neutral_start, game.frames[-1].frame))

        return phases

    def _analyze_stage_control(self, game: ParsedGame, result: NeutralAnalysisResult):
        """Analyze stage positioning over the game."""
        metrics = result.stage_control
        x_positions = []

        for frame in game.frames:
            player = frame.player
            x = player.position_x
            y = player.position_y
            x_positions.append(x)

            # Categorize position
            if abs(x) < self.CENTER_THRESHOLD:
                metrics.center_stage_frames += 1
            elif abs(x) > self.CORNER_THRESHOLD:
                metrics.corner_frames += 1

            if y > self.PLATFORM_Y_THRESHOLD and abs(x) < self.OFFSTAGE_X_THRESHOLD:
                metrics.platform_frames += 1

            if abs(x) > self.OFFSTAGE_X_THRESHOLD or y < -20:
                metrics.offstage_frames += 1

            if player.action_state in {ActionState.CLIFF_CATCH, ActionState.CLIFF_WAIT}:
                metrics.ledge_frames += 1

        if x_positions:
            metrics.average_x_position = sum(x_positions) / len(x_positions)
            # Calculate variance
            mean = metrics.average_x_position
            variance = sum((x - mean) ** 2 for x in x_positions) / len(x_positions)
            metrics.position_variance = variance ** 0.5

        # Estimate stage control percentage
        total_frames = len(game.frames)
        if total_frames > 0:
            # Stage control = center time + platform time when not in disadvantage
            control_frames = metrics.center_stage_frames + metrics.platform_frames
            metrics.stage_control_percentage = min(100, (control_frames / total_frames) * 100)

    def _analyze_movement(self, game: ParsedGame, result: NeutralAnalysisResult):
        """Analyze movement patterns."""
        metrics = result.movement
        prev_state = None
        prev_facing = None
        dash_streak = 0

        for i, frame in enumerate(game.frames):
            player = frame.player
            state = player.action_state
            facing = player.facing_direction

            # Detect dash dances (alternating dash directions)
            if state in {ActionState.DASH, ActionState.TURN}:
                if prev_state == ActionState.DASH and facing != prev_facing:
                    dash_streak += 1
                    if dash_streak >= 2:
                        metrics.dash_dances += 1
                        dash_streak = 0
            else:
                dash_streak = 0

            # Detect wavedashes (airdodge into ground slide)
            if state == ActionState.LANDING_FALL_SPECIAL:
                # Look back for airdodge
                if i > 5:
                    recent_states = [game.frames[j].player.action_state for j in range(max(0, i-10), i)]
                    if ActionState.ESCAPE_AIR in recent_states:
                        metrics.wavedashes += 1

            # Detect short hops vs full hops
            if state == ActionState.KNEE_BEND:
                # Check if it becomes short hop
                if i + 5 < len(game.frames):
                    future_y = game.frames[i + 5].player.position_y
                    current_y = player.position_y
                    if future_y - current_y < 15:  # Short hop height
                        metrics.short_hops += 1
                    else:
                        metrics.full_hops += 1

            # Detect double jumps
            if state == ActionState.JUMP_AERIAL_F or state == ActionState.JUMP_AERIAL_B:
                metrics.double_jumps_used += 1

            prev_state = state
            prev_facing = facing

        # Calculate movement scores
        total_frames = len(game.frames)
        if total_frames > 0:
            # Ground movement score based on dash dance frequency
            metrics.ground_movement_score = min(1.0, metrics.dash_dances / (total_frames / 300))
            # Platform score based on platform usage + wavelands
            platform_ratio = result.stage_control.platform_frames / total_frames
            metrics.platform_movement_score = min(1.0, platform_ratio * 2)

    def _analyze_approaches(self, game: ParsedGame, neutral_phases: list[tuple[int, int]],
                           result: NeutralAnalysisResult):
        """Analyze approach patterns."""
        approaches = []
        approach_stats: dict[ApproachType, dict] = {}

        for start, end in neutral_phases:
            # Find approach attempts in this neutral phase
            i = 0
            while i < len(game.frames):
                frame = game.frames[i]
                if frame.frame < start or frame.frame > end:
                    i += 1
                    continue

                player = frame.player
                opponent = frame.opponent
                distance = ((player.position_x - opponent.position_x) ** 2 +
                           (player.position_y - opponent.position_y) ** 2) ** 0.5

                # Detect approach attempt (moving toward opponent with attack)
                approach = self._detect_approach(game, i, distance)
                if approach:
                    approaches.append(approach)

                    # Track stats by type
                    if approach.approach_type not in approach_stats:
                        approach_stats[approach.approach_type] = {"attempts": 0, "successes": 0}
                    approach_stats[approach.approach_type]["attempts"] += 1
                    if approach.result == ApproachResult.HIT:
                        approach_stats[approach.approach_type]["successes"] += 1
                        result.neutral_wins += 1
                    elif approach.result == ApproachResult.GOT_HIT:
                        result.neutral_losses += 1

                    i += self.APPROACH_WINDOW
                else:
                    i += 1

        result.approaches = approaches

        # Calculate success rate
        if approaches:
            successful = sum(1 for a in approaches if a.result == ApproachResult.HIT)
            result.approach_success_rate = successful / len(approaches)

            # Find best/worst approach options
            if approach_stats:
                best_rate = -1
                worst_rate = 2
                for atype, stats in approach_stats.items():
                    if stats["attempts"] >= 3:  # Minimum sample size
                        rate = stats["successes"] / stats["attempts"]
                        if rate > best_rate:
                            best_rate = rate
                            result.best_approach_option = atype
                        if rate < worst_rate:
                            worst_rate = rate
                            result.worst_approach_option = atype

    def _detect_approach(self, game: ParsedGame, frame_idx: int,
                        initial_distance: float) -> Optional[ApproachEvent]:
        """Detect if an approach attempt is happening at this frame."""
        if frame_idx >= len(game.frames) - self.APPROACH_WINDOW:
            return None

        frame = game.frames[frame_idx]
        player = frame.player

        # Check for approach indicators
        approach_type = None

        if player.action_state == ActionState.ATTACK_DASH:
            approach_type = ApproachType.DASH_ATTACK
        elif player.action_state in AERIAL_ATTACK_STATES and initial_distance > 30:
            # Moving aerial
            if "ATTACK_AIR_N" in str(player.action_state):
                approach_type = ApproachType.NAIR_APPROACH
            elif "ATTACK_AIR_D" in str(player.action_state):
                approach_type = ApproachType.DAIR_APPROACH
            else:
                approach_type = ApproachType.OTHER
        elif player.action_state == ActionState.CATCH:
            approach_type = ApproachType.GRAB_APPROACH

        if not approach_type:
            return None

        # Determine result by looking ahead
        result = ApproachResult.WHIFFED
        damage_dealt = 0.0
        damage_taken = 0.0

        initial_opponent_percent = frame.opponent.percent
        initial_player_percent = frame.player.percent

        for i in range(frame_idx, min(frame_idx + self.APPROACH_WINDOW, len(game.frames))):
            future = game.frames[i]

            # Check for hit
            if future.opponent.percent > initial_opponent_percent:
                result = ApproachResult.HIT
                damage_dealt = future.opponent.percent - initial_opponent_percent
                break

            # Check for getting hit
            if future.player.percent > initial_player_percent:
                result = ApproachResult.GOT_HIT
                damage_taken = future.player.percent - initial_player_percent
                break

            # Check for shield
            if future.opponent.action_state in SHIELD_STATES:
                result = ApproachResult.SHIELDED
                break

        return ApproachEvent(
            frame=frame.frame,
            approach_type=approach_type,
            result=result,
            damage_dealt=damage_dealt,
            damage_taken=damage_taken,
            led_to_combo=damage_dealt > 20,
            from_position=(player.position_x, player.position_y),
            distance_traveled=initial_distance,
        )

    def _analyze_whiff_punishes(self, game: ParsedGame, result: NeutralAnalysisResult):
        """Analyze whiff punish opportunities and success."""
        whiff_punishes = []
        opportunities = 0
        successes = 0

        for i, frame in enumerate(game.frames):
            opponent = frame.opponent
            player = frame.player

            # Check if opponent is in endlag of an attack
            if opponent.action_state in GROUNDED_ATTACK_STATES or opponent.action_state in AERIAL_ATTACK_STATES:
                # Check if we can punish
                distance = abs(player.position_x - opponent.position_x)
                if distance < self.MID_RANGE and not is_in_hitstun(player.action_state):
                    opportunities += 1

                    # Look ahead for punish
                    punish_successful = False
                    damage_dealt = 0.0
                    punish_starter = None
                    initial_percent = opponent.percent

                    for j in range(i, min(i + self.WHIFF_WINDOW, len(game.frames))):
                        future = game.frames[j]
                        if future.opponent.percent > initial_percent:
                            punish_successful = True
                            damage_dealt = future.opponent.percent - initial_percent
                            punish_starter = str(game.frames[j-1].player.action_state) if j > i else None
                            break

                    if punish_successful:
                        successes += 1

                    whiff_punishes.append(WhiffPunish(
                        frame=frame.frame,
                        opponent_whiffed_move=str(opponent.action_state),
                        punish_successful=punish_successful,
                        damage_dealt=damage_dealt,
                        frames_to_react=self.WHIFF_WINDOW,
                        punish_starter=punish_starter,
                    ))

        result.whiff_punishes = whiff_punishes
        if opportunities > 0:
            result.whiff_punish_rate = successes / opportunities

    def _analyze_spacing(self, game: ParsedGame, result: NeutralAnalysisResult):
        """Analyze spacing patterns."""
        metrics = result.spacing
        engagement_distances = []
        whiffs = 0
        hits = 0
        max_range_hits = 0
        close_range_hits = 0

        prev_opponent_percent = 0

        for i, frame in enumerate(game.frames):
            player = frame.player
            opponent = frame.opponent

            distance = ((player.position_x - opponent.position_x) ** 2 +
                       (player.position_y - opponent.position_y) ** 2) ** 0.5

            # Check for attacks
            if player.action_state in GROUNDED_ATTACK_STATES or player.action_state in AERIAL_ATTACK_STATES:
                engagement_distances.append(distance)

                # Check if it hit
                if opponent.percent > prev_opponent_percent:
                    hits += 1
                    if distance > self.MID_RANGE:
                        max_range_hits += 1
                    elif distance < self.CLOSE_RANGE:
                        close_range_hits += 1
                else:
                    whiffs += 1

            prev_opponent_percent = opponent.percent

        if engagement_distances:
            metrics.average_engagement_distance = sum(engagement_distances) / len(engagement_distances)

        total_attacks = hits + whiffs
        if total_attacks > 0:
            metrics.whiff_rate = whiffs / total_attacks

        metrics.hits_at_max_range = max_range_hits
        metrics.hits_at_close_range = close_range_hits
        metrics.whiff_punished_opponent = len([wp for wp in result.whiff_punishes if wp.punish_successful])


def analyze_neutral(game: ParsedGame, stage_geometry: Optional[dict] = None) -> NeutralAnalysisResult:
    """Convenience function for neutral analysis.

    Args:
        game: Parsed game data
        stage_geometry: Optional stage geometry overrides

    Returns:
        NeutralAnalysisResult
    """
    analyzer = NeutralAnalyzer(stage_geometry)
    return analyzer.analyze(game)
