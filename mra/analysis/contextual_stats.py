"""Contextual statistics tracking with maximum granularity.

Tracks statistics broken down by:
- Move type
- Opponent state (shield/hit/whiff)
- Stage position (center/corner/platform/ledge)
- Percent ranges (low/mid/high/kill)
- Game phase (early/mid/late)

Provides comparison against top-level baselines and generates
actionable feedback insights.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Any
from collections import defaultdict

from mra.parsing.types import PlayerState
from mra.parsing.action_states import ActionState, SHIELD_STATES, is_in_hitstun


class OpponentState(str, Enum):
    """State of opponent when action occurred."""
    SHIELDING = "shielding"
    IN_HITSTUN = "in_hitstun"
    ACTIONABLE = "actionable"
    ATTACKING = "attacking"
    OFFSTAGE = "offstage"
    ON_LEDGE = "on_ledge"


class StagePosition(str, Enum):
    """Position on stage."""
    CENTER = "center"
    NEAR_CORNER = "near_corner"
    CORNER = "corner"
    PLATFORM = "platform"
    LEDGE = "ledge"
    OFFSTAGE = "offstage"


class PercentRange(str, Enum):
    """Percent range categories."""
    LOW = "low"  # 0-40%
    MID = "mid"  # 40-80%
    HIGH = "high"  # 80-120%
    KILL = "kill"  # 120%+


class GamePhase(str, Enum):
    """Phase of the game."""
    EARLY = "early"  # First third
    MID = "mid"  # Middle third
    LATE = "late"  # Final third


class HitResult(str, Enum):
    """Result of an attack."""
    HIT = "hit"
    SHIELDED = "shielded"
    WHIFFED = "whiffed"
    TRADED = "traded"


@dataclass
class ContextualKey:
    """Full context key for a statistic."""
    move: str
    opponent_state: OpponentState
    stage_position: StagePosition
    percent_range: PercentRange
    game_phase: GamePhase
    hit_result: Optional[HitResult] = None

    def to_tuple(self) -> tuple:
        return (self.move, self.opponent_state, self.stage_position,
                self.percent_range, self.game_phase, self.hit_result)

    def __hash__(self):
        return hash(self.to_tuple())


@dataclass
class ContextualStat:
    """A statistic with full context."""
    successes: int = 0
    attempts: int = 0
    total_value: float = 0.0  # For averaging (e.g., damage)

    @property
    def rate(self) -> float:
        return self.successes / self.attempts if self.attempts > 0 else 0.0

    @property
    def average(self) -> float:
        return self.total_value / self.attempts if self.attempts > 0 else 0.0


# ============================================================================
# TOP-LEVEL BASELINES
# ============================================================================
# These represent expected performance at top level (based on analysis of
# tournament gameplay). Used for comparison to give context to player stats.

TOP_LEVEL_BASELINES = {
    # L-Cancel baselines by context
    "lcancel": {
        "overall": 0.95,  # 95% overall
        "by_move": {
            "nair": 0.97,
            "fair": 0.94,
            "bair": 0.93,
            "uair": 0.95,
            "dair": 0.90,  # Dair often harder due to timing
        },
        "by_opponent_state": {
            OpponentState.SHIELDING: 0.92,  # Slightly harder on shield
            OpponentState.IN_HITSTUN: 0.96,
            OpponentState.ACTIONABLE: 0.94,
        },
        "by_position": {
            StagePosition.CENTER: 0.96,
            StagePosition.PLATFORM: 0.93,  # Platform L-cancels harder
            StagePosition.CORNER: 0.94,
        },
        "by_game_phase": {
            GamePhase.EARLY: 0.96,
            GamePhase.MID: 0.95,
            GamePhase.LATE: 0.92,  # Pressure affects consistency
        },
    },

    # Tech baselines
    "tech": {
        "overall": 0.85,
        "by_situation": {
            "grounded": 0.88,
            "platform": 0.82,
            "wall": 0.70,
        },
        "by_percent": {
            PercentRange.LOW: 0.90,
            PercentRange.MID: 0.85,
            PercentRange.HIGH: 0.80,
            PercentRange.KILL: 0.75,
        },
    },

    # DI baselines
    "di": {
        "optimal_rate": 0.70,  # 70% optimal DI
        "good_rate": 0.90,  # 90% at least good DI
        "by_situation": {
            "combo": 0.85,  # DI during combos
            "kill_move": 0.95,  # DI on kill moves is critical
            "edgeguard": 0.80,
        },
    },

    # Punish baselines (character dependent, using Fox as default)
    "punish": {
        "avg_damage_per_opening": 35.0,
        "openings_per_kill": 3.5,
        "conversion_rate": 0.75,  # % of openings that lead to 20%+
    },

    # Neutral baselines
    "neutral": {
        "approach_success_rate": 0.40,  # 40% of approaches hit
        "whiff_punish_rate": 0.60,  # 60% of whiff punishes converted
    },
}


@dataclass
class ContextualStatsTracker:
    """Tracks statistics with full contextual breakdown."""

    # L-cancel tracking
    lcancel_stats: dict[ContextualKey, ContextualStat] = field(
        default_factory=lambda: defaultdict(ContextualStat)
    )

    # Tech tracking
    tech_stats: dict[ContextualKey, ContextualStat] = field(
        default_factory=lambda: defaultdict(ContextualStat)
    )

    # DI tracking
    di_stats: dict[ContextualKey, ContextualStat] = field(
        default_factory=lambda: defaultdict(ContextualStat)
    )

    # Punish tracking
    punish_stats: dict[ContextualKey, ContextualStat] = field(
        default_factory=lambda: defaultdict(ContextualStat)
    )

    # Stage geometry for position detection
    stage_geometry: Optional[dict] = None

    def get_stage_position(self, x: float, y: float) -> StagePosition:
        """Determine stage position from coordinates."""
        # Default thresholds (Battlefield-ish)
        center_x = 25.0
        corner_x = 50.0
        ledge_x = 68.0
        platform_y = 15.0

        if self.stage_geometry:
            center_x = self.stage_geometry.get("center_threshold", center_x)
            corner_x = self.stage_geometry.get("corner_threshold", corner_x)
            ledge_x = self.stage_geometry.get("ledge_x", ledge_x)

        abs_x = abs(x)

        if abs_x > ledge_x or y < -20:
            return StagePosition.OFFSTAGE
        if y > platform_y and abs_x < ledge_x:
            return StagePosition.PLATFORM
        if abs_x < center_x:
            return StagePosition.CENTER
        if abs_x < corner_x:
            return StagePosition.NEAR_CORNER
        return StagePosition.CORNER

    def get_percent_range(self, percent: float) -> PercentRange:
        """Categorize percent."""
        if percent < 40:
            return PercentRange.LOW
        elif percent < 80:
            return PercentRange.MID
        elif percent < 120:
            return PercentRange.HIGH
        return PercentRange.KILL

    def get_game_phase(self, frame: int, total_frames: int) -> GamePhase:
        """Determine game phase."""
        progress = frame / total_frames if total_frames > 0 else 0
        if progress < 0.33:
            return GamePhase.EARLY
        elif progress < 0.67:
            return GamePhase.MID
        return GamePhase.LATE

    def get_opponent_state(self, opponent: PlayerState) -> OpponentState:
        """Determine opponent's state."""
        state = opponent.action_state

        if state in SHIELD_STATES:
            return OpponentState.SHIELDING
        if is_in_hitstun(state):
            return OpponentState.IN_HITSTUN
        if abs(opponent.position_x) > 68 or opponent.position_y < -20:
            return OpponentState.OFFSTAGE
        if state in {ActionState.CLIFF_CATCH, ActionState.CLIFF_WAIT}:
            return OpponentState.ON_LEDGE

        return OpponentState.ACTIONABLE

    def record_lcancel(self, move: str, success: bool, player: PlayerState,
                      opponent: PlayerState, frame: int, total_frames: int,
                      hit_result: HitResult):
        """Record an L-cancel attempt with full context."""
        key = ContextualKey(
            move=move,
            opponent_state=self.get_opponent_state(opponent),
            stage_position=self.get_stage_position(player.position_x, player.position_y),
            percent_range=self.get_percent_range(player.percent),
            game_phase=self.get_game_phase(frame, total_frames),
            hit_result=hit_result,
        )

        stat = self.lcancel_stats[key]
        stat.attempts += 1
        if success:
            stat.successes += 1

    def record_tech(self, tech_type: str, success: bool, player: PlayerState,
                   frame: int, total_frames: int):
        """Record a tech attempt with context."""
        key = ContextualKey(
            move=tech_type,
            opponent_state=OpponentState.ACTIONABLE,  # Not relevant for tech
            stage_position=self.get_stage_position(player.position_x, player.position_y),
            percent_range=self.get_percent_range(player.percent),
            game_phase=self.get_game_phase(frame, total_frames),
        )

        stat = self.tech_stats[key]
        stat.attempts += 1
        if success:
            stat.successes += 1

    def record_di(self, quality: str, magnitude: float, player: PlayerState,
                 frame: int, total_frames: int, was_kill_move: bool = False):
        """Record DI with context."""
        key = ContextualKey(
            move="kill_move" if was_kill_move else "combo",
            opponent_state=OpponentState.ATTACKING,
            stage_position=self.get_stage_position(player.position_x, player.position_y),
            percent_range=self.get_percent_range(player.percent),
            game_phase=self.get_game_phase(frame, total_frames),
        )

        stat = self.di_stats[key]
        stat.attempts += 1
        stat.total_value += magnitude
        if quality in ("optimal", "good"):
            stat.successes += 1

    def record_punish(self, opener: str, damage: float, player: PlayerState,
                     opponent: PlayerState, frame: int, total_frames: int,
                     resulted_in_kill: bool = False):
        """Record a punish with context."""
        key = ContextualKey(
            move=opener,
            opponent_state=self.get_opponent_state(opponent),
            stage_position=self.get_stage_position(player.position_x, player.position_y),
            percent_range=self.get_percent_range(opponent.percent),
            game_phase=self.get_game_phase(frame, total_frames),
        )

        stat = self.punish_stats[key]
        stat.attempts += 1
        stat.total_value += damage
        if resulted_in_kill or damage >= 20:
            stat.successes += 1


class InsightSeverity(str, Enum):
    """How significant an insight is."""
    CRITICAL = "critical"  # Major issue, focus on this
    IMPORTANT = "important"  # Notable pattern
    MINOR = "minor"  # Small optimization
    POSITIVE = "positive"  # Something done well


@dataclass
class ContextualInsight:
    """A specific insight from contextual analysis."""
    category: str  # "lcancel", "tech", "di", "punish", etc.
    severity: InsightSeverity
    title: str
    description: str
    your_stat: float
    baseline_stat: float
    context: dict[str, Any] = field(default_factory=dict)
    actionable_tip: str = ""
    sample_size: int = 0


class InsightGenerator:
    """Generates actionable insights from contextual statistics."""

    # Minimum sample sizes for reliable insights
    MIN_SAMPLES = {
        "lcancel": 5,
        "tech": 3,
        "di": 5,
        "punish": 3,
    }

    def generate_insights(self, tracker: ContextualStatsTracker) -> list[ContextualInsight]:
        """Generate all insights from tracked statistics."""
        insights = []

        insights.extend(self._analyze_lcancels(tracker))
        insights.extend(self._analyze_techs(tracker))
        insights.extend(self._analyze_di(tracker))
        insights.extend(self._analyze_punishes(tracker))

        # Sort by severity
        severity_order = {
            InsightSeverity.CRITICAL: 0,
            InsightSeverity.IMPORTANT: 1,
            InsightSeverity.MINOR: 2,
            InsightSeverity.POSITIVE: 3,
        }
        insights.sort(key=lambda i: severity_order.get(i.severity, 99))

        return insights

    def _analyze_lcancels(self, tracker: ContextualStatsTracker) -> list[ContextualInsight]:
        """Generate L-cancel insights."""
        insights = []
        baselines = TOP_LEVEL_BASELINES["lcancel"]

        # Aggregate by different dimensions
        by_move: dict[str, ContextualStat] = defaultdict(ContextualStat)
        by_opponent_state: dict[OpponentState, ContextualStat] = defaultdict(ContextualStat)
        by_position: dict[StagePosition, ContextualStat] = defaultdict(ContextualStat)
        by_phase: dict[GamePhase, ContextualStat] = defaultdict(ContextualStat)
        by_hit_result: dict[HitResult, ContextualStat] = defaultdict(ContextualStat)
        overall = ContextualStat()

        for key, stat in tracker.lcancel_stats.items():
            by_move[key.move].attempts += stat.attempts
            by_move[key.move].successes += stat.successes

            by_opponent_state[key.opponent_state].attempts += stat.attempts
            by_opponent_state[key.opponent_state].successes += stat.successes

            by_position[key.stage_position].attempts += stat.attempts
            by_position[key.stage_position].successes += stat.successes

            by_phase[key.game_phase].attempts += stat.attempts
            by_phase[key.game_phase].successes += stat.successes

            if key.hit_result:
                by_hit_result[key.hit_result].attempts += stat.attempts
                by_hit_result[key.hit_result].successes += stat.successes

            overall.attempts += stat.attempts
            overall.successes += stat.successes

        # Overall comparison
        if overall.attempts >= self.MIN_SAMPLES["lcancel"]:
            baseline = baselines["overall"]
            diff = overall.rate - baseline

            if diff < -0.15:  # More than 15% below
                insights.append(ContextualInsight(
                    category="lcancel",
                    severity=InsightSeverity.CRITICAL,
                    title="L-Cancel Rate Below Top Level",
                    description=f"Your overall L-cancel rate ({overall.rate:.1%}) is significantly below top-level ({baseline:.0%}).",
                    your_stat=overall.rate,
                    baseline_stat=baseline,
                    actionable_tip="Practice L-canceling in training mode until it becomes muscle memory.",
                    sample_size=overall.attempts,
                ))
            elif diff < -0.05:
                insights.append(ContextualInsight(
                    category="lcancel",
                    severity=InsightSeverity.IMPORTANT,
                    title="L-Cancel Rate Could Improve",
                    description=f"Your L-cancel rate ({overall.rate:.1%}) is below top-level standard ({baseline:.0%}).",
                    your_stat=overall.rate,
                    baseline_stat=baseline,
                    actionable_tip="Focus on L-cancel timing, especially in pressure situations.",
                    sample_size=overall.attempts,
                ))

        # Find worst move
        worst_move = None
        worst_diff = 0
        for move, stat in by_move.items():
            if stat.attempts >= self.MIN_SAMPLES["lcancel"]:
                baseline = baselines["by_move"].get(move, baselines["overall"])
                diff = stat.rate - baseline
                if diff < worst_diff:
                    worst_diff = diff
                    worst_move = (move, stat, baseline)

        if worst_move and worst_diff < -0.10:
            move, stat, baseline = worst_move
            insights.append(ContextualInsight(
                category="lcancel",
                severity=InsightSeverity.IMPORTANT,
                title=f"Weak L-Cancel on {move.upper()}",
                description=f"Your {move} L-cancel rate ({stat.rate:.1%}) is notably lower than expected ({baseline:.0%}).",
                your_stat=stat.rate,
                baseline_stat=baseline,
                context={"move": move},
                actionable_tip=f"Specifically practice L-canceling {move} - the timing may feel different.",
                sample_size=stat.attempts,
            ))

        # Find contextual patterns
        # Check if shield L-cancels are worse
        if HitResult.SHIELDED in by_hit_result and HitResult.HIT in by_hit_result:
            shield_stat = by_hit_result[HitResult.SHIELDED]
            hit_stat = by_hit_result[HitResult.HIT]

            if shield_stat.attempts >= 3 and hit_stat.attempts >= 3:
                if shield_stat.rate < hit_stat.rate - 0.10:
                    insights.append(ContextualInsight(
                        category="lcancel",
                        severity=InsightSeverity.IMPORTANT,
                        title="L-Cancels Worse on Shield",
                        description=f"Your L-cancel rate when hitting shield ({shield_stat.rate:.1%}) is worse than when hitting ({hit_stat.rate:.1%}).",
                        your_stat=shield_stat.rate,
                        baseline_stat=hit_stat.rate,
                        context={"on_shield": True},
                        actionable_tip="The shieldstun timing can throw off L-cancels. Practice aerials on shield specifically.",
                        sample_size=shield_stat.attempts,
                    ))

        # Check late game drop-off
        if GamePhase.EARLY in by_phase and GamePhase.LATE in by_phase:
            early = by_phase[GamePhase.EARLY]
            late = by_phase[GamePhase.LATE]

            if early.attempts >= 3 and late.attempts >= 3:
                if late.rate < early.rate - 0.10:
                    insights.append(ContextualInsight(
                        category="lcancel",
                        severity=InsightSeverity.IMPORTANT,
                        title="L-Cancels Drop Off Late Game",
                        description=f"Your L-cancel rate drops from {early.rate:.1%} early game to {late.rate:.1%} late game.",
                        your_stat=late.rate,
                        baseline_stat=early.rate,
                        context={"phase_comparison": True},
                        actionable_tip="Pressure may be affecting your consistency. Practice staying calm in clutch situations.",
                        sample_size=late.attempts,
                    ))

        return insights

    def _analyze_techs(self, tracker: ContextualStatsTracker) -> list[ContextualInsight]:
        """Generate tech insights."""
        insights = []
        baselines = TOP_LEVEL_BASELINES["tech"]

        overall = ContextualStat()
        by_percent: dict[PercentRange, ContextualStat] = defaultdict(ContextualStat)

        for key, stat in tracker.tech_stats.items():
            overall.attempts += stat.attempts
            overall.successes += stat.successes
            by_percent[key.percent_range].attempts += stat.attempts
            by_percent[key.percent_range].successes += stat.successes

        if overall.attempts >= self.MIN_SAMPLES["tech"]:
            baseline = baselines["overall"]
            if overall.rate < baseline - 0.15:
                insights.append(ContextualInsight(
                    category="tech",
                    severity=InsightSeverity.CRITICAL,
                    title="Tech Rate Needs Work",
                    description=f"Your tech rate ({overall.rate:.1%}) is well below expected ({baseline:.0%}).",
                    your_stat=overall.rate,
                    baseline_stat=baseline,
                    actionable_tip="Practice the 20-frame tech window. Press L/R before hitting the ground.",
                    sample_size=overall.attempts,
                ))

            # Check if high percent techs are worse
            if PercentRange.HIGH in by_percent:
                high_stat = by_percent[PercentRange.HIGH]
                baseline_high = baselines["by_percent"].get(PercentRange.HIGH, 0.80)

                if high_stat.attempts >= 3 and high_stat.rate < baseline_high - 0.15:
                    insights.append(ContextualInsight(
                        category="tech",
                        severity=InsightSeverity.IMPORTANT,
                        title="Techs Worse at High Percent",
                        description=f"At high percent, your tech rate drops to {high_stat.rate:.1%}.",
                        your_stat=high_stat.rate,
                        baseline_stat=baseline_high,
                        context={"high_percent": True},
                        actionable_tip="High percent knockback is faster - you may need to tech earlier.",
                        sample_size=high_stat.attempts,
                    ))

        return insights

    def _analyze_di(self, tracker: ContextualStatsTracker) -> list[ContextualInsight]:
        """Generate DI insights."""
        insights = []
        baselines = TOP_LEVEL_BASELINES["di"]

        overall = ContextualStat()
        kill_move = ContextualStat()
        combo = ContextualStat()

        for key, stat in tracker.di_stats.items():
            overall.attempts += stat.attempts
            overall.successes += stat.successes
            overall.total_value += stat.total_value

            if key.move == "kill_move":
                kill_move.attempts += stat.attempts
                kill_move.successes += stat.successes
            else:
                combo.attempts += stat.attempts
                combo.successes += stat.successes

        if overall.attempts >= self.MIN_SAMPLES["di"]:
            good_rate = overall.rate
            baseline = baselines["good_rate"]

            if good_rate < baseline - 0.20:
                insights.append(ContextualInsight(
                    category="di",
                    severity=InsightSeverity.CRITICAL,
                    title="DI Needs Significant Improvement",
                    description=f"Only {good_rate:.1%} of your DI inputs were effective (expected {baseline:.0%}+).",
                    your_stat=good_rate,
                    baseline_stat=baseline,
                    actionable_tip="Focus on holding a direction during hitstun. Any DI is better than none.",
                    sample_size=overall.attempts,
                ))

            # Check magnitude
            avg_magnitude = overall.average
            if avg_magnitude < 0.5:
                insights.append(ContextualInsight(
                    category="di",
                    severity=InsightSeverity.IMPORTANT,
                    title="DI Inputs Too Weak",
                    description=f"Your average DI magnitude is {avg_magnitude:.2f} (should be closer to 1.0).",
                    your_stat=avg_magnitude,
                    baseline_stat=1.0,
                    actionable_tip="Push the stick all the way to the edge for maximum DI effect.",
                    sample_size=overall.attempts,
                ))

        return insights

    def _analyze_punishes(self, tracker: ContextualStatsTracker) -> list[ContextualInsight]:
        """Generate punish insights."""
        insights = []
        baselines = TOP_LEVEL_BASELINES["punish"]

        overall = ContextualStat()
        by_opener: dict[str, ContextualStat] = defaultdict(ContextualStat)

        for key, stat in tracker.punish_stats.items():
            overall.attempts += stat.attempts
            overall.successes += stat.successes
            overall.total_value += stat.total_value

            by_opener[key.move].attempts += stat.attempts
            by_opener[key.move].successes += stat.successes
            by_opener[key.move].total_value += stat.total_value

        if overall.attempts >= self.MIN_SAMPLES["punish"]:
            avg_damage = overall.average
            baseline = baselines["avg_damage_per_opening"]

            if avg_damage < baseline - 10:
                insights.append(ContextualInsight(
                    category="punish",
                    severity=InsightSeverity.IMPORTANT,
                    title="Punish Damage Below Optimal",
                    description=f"Your average punish damage ({avg_damage:.1f}%) is below top-level ({baseline:.0f}%).",
                    your_stat=avg_damage,
                    baseline_stat=baseline,
                    actionable_tip="Learn optimal followups from common starters like grab and shine.",
                    sample_size=overall.attempts,
                ))

            # Find best/worst openers
            if len(by_opener) >= 2:
                sorted_openers = sorted(by_opener.items(), key=lambda x: x[1].average)
                worst = sorted_openers[0]
                best = sorted_openers[-1]

                if best[1].average > worst[1].average + 15:
                    insights.append(ContextualInsight(
                        category="punish",
                        severity=InsightSeverity.IMPORTANT,
                        title=f"Weak Followups from {worst[0].upper()}",
                        description=f"Your {worst[0]} punishes average {worst[1].average:.1f}%, but {best[0]} averages {best[1].average:.1f}%.",
                        your_stat=worst[1].average,
                        baseline_stat=best[1].average,
                        context={"weak_opener": worst[0], "strong_opener": best[0]},
                        actionable_tip=f"Practice optimal followups from {worst[0]} at various percents.",
                        sample_size=worst[1].attempts,
                    ))

        return insights


def generate_contextual_feedback(tracker: ContextualStatsTracker) -> list[ContextualInsight]:
    """Generate feedback from contextual statistics.

    Args:
        tracker: Populated stats tracker

    Returns:
        List of actionable insights sorted by importance
    """
    generator = InsightGenerator()
    return generator.generate_insights(tracker)
