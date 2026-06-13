"""Analysis engine - orchestrates all analysis components.

The AnalysisEngine coordinates:
1. Frame analysis (transitions, aerials, combos)
2. Situation classification
3. Mistake detection
4. AI divergence analysis
5. Input quality analysis
6. Statistics computation
7. Calculator-enhanced analysis (optional)

It produces a comprehensive AnalysisResult that can be used
for report generation.
"""

import logging
from dataclasses import dataclass, field

from mra.calculator import CalculatorInterface, create_calculator_backend, get_calculator
from mra.calculator.models import Character as CalcCharacter
from mra.calculator.models import Stage as CalcStage

logger = logging.getLogger(__name__)

from mra.analysis.cc_analysis import (
    CCAnalysisResult,
    CCAnalyzer,
    get_cc_grade,
)
from mra.analysis.vcancel_analysis import (
    VCancelAnalysisResult,
    VCancelAnalyzer,
    get_vcancel_grade,
)
from mra.analysis.smash_charge import (
    SmashChargeAnalysisResult,
    SmashChargeAnalyzer,
)
from mra.analysis.contextual_stats import (
    ContextualInsight,
    ContextualStatsTracker,
    HitResult,
    generate_contextual_feedback,
)
from mra.analysis.divergence import (
    DivergenceAnalyzer,
)
from mra.analysis.frame_utils import (
    AerialEvent,
    ComboSequence,
    FrameAnalyzer,
)
from mra.analysis.input_quality import (
    DIQuality,
    InputQualityAnalyzer,
    InputQualityStats,
)
from mra.analysis.mistakes import (
    DetectorRegistry,
    MistakeEvent,
    MistakeType,
    create_default_registry,
)
from mra.analysis.neutral import (
    NeutralAnalysisResult,
    NeutralAnalyzer,
)
from mra.analysis.situations import (
    Situation,
    SituationClassifier,
    SituationFrame,
    SituationTransition,
)
from mra.inference.model import BaseModel, MockModel
from mra.inference.types import DivergenceEvent
from mra.knowledge.loader import KnowledgeBase
from mra.parsing.action_states import SHIELD_STATES, is_in_hitstun
from mra.parsing.stages import STAGE_GEOMETRY
from mra.parsing.types import Character, ParsedGame, Stage
from mra.scouting.edgeguard import (
    EdgeguardAdvisor,
    EdgeguardRecommendation,
    EdgeguardScenario,
    RecoveryHeight,
    create_edgeguard_advisor,
)
from mra.scouting.generator import ScoutingReportGenerator
from mra.scouting.milestones import (
    MilestoneEvent,
    MilestoneTracker,
    MilestoneType,
)


@dataclass
class LCancelStats:
    """L-cancel statistics."""

    total_aerials: int = 0
    successful_lcancels: int = 0
    missed_lcancels: int = 0
    rate: float = 0.0

    # Per-aerial breakdown
    by_aerial: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def rate_percent(self) -> float:
        """L-cancel rate as percentage."""
        return self.rate


@dataclass
class TechStats:
    """Tech statistics."""

    total_tech_situations: int = 0
    successful_techs: int = 0
    missed_techs: int = 0
    rate: float = 0.0

    # Damage taken from missed techs
    damage_from_missed_techs: float = 0.0


@dataclass
class PunishStats:
    """Punish/combo statistics."""

    total_openings: int = 0
    total_damage: float = 0.0
    average_damage_per_opening: float = 0.0
    kills: int = 0
    openings_per_kill: float = 0.0


@dataclass
class InputStats:
    """Input quality statistics."""

    # DI quality distribution
    di_quality_rates: dict[str, float] = field(default_factory=dict)
    avg_di_magnitude: float = 0.0

    # SDI stats
    total_sdi_inputs: int = 0
    avg_sdi_per_hitstun: float = 0.0

    # Movement stats
    dash_dance_instances: int = 0


@dataclass
class CCStats:
    """Crouch cancel statistics."""

    total_opportunities: int = 0
    successful_ccs: int = 0
    missed_ccs: int = 0
    rate: float = 0.0
    grade: str = "N/A"
    grade_explanation: str = ""

    # Calculator-enhanced data
    total_hitstun_saved: int = 0
    calculator_verified: bool = False

    # Per-move breakdown
    missed_by_move: dict[str, int] = field(default_factory=dict)


@dataclass
class VCancelStats:
    """V-Cancel (velocity cancel) statistics."""

    total_opportunities: int = 0
    successful_vcancels: int = 0
    rate: float = 0.0
    grade: str = "N/A"
    grade_explanation: str = ""

    # Context
    survival_relevant_vcancels: int = 0
    calculator_verified: bool = False


@dataclass
class AnalysisStats:
    """Aggregate analysis statistics."""

    lcancel: LCancelStats = field(default_factory=LCancelStats)
    tech: TechStats = field(default_factory=TechStats)
    punish: PunishStats = field(default_factory=PunishStats)
    input_quality: InputStats = field(default_factory=InputStats)
    crouch_cancel: CCStats = field(default_factory=CCStats)
    v_cancel: VCancelStats = field(default_factory=VCancelStats)

    # Time spent in situations (frames)
    situation_frames: dict[Situation, int] = field(default_factory=dict)

    # Mistake counts by type
    mistake_counts: dict[MistakeType, int] = field(default_factory=dict)


@dataclass
class EdgeguardSituation:
    """An edgeguard situation that occurred during the game."""

    frame: int
    opponent_percent: float
    opponent_x: float
    opponent_y: float
    recovery_height: RecoveryHeight
    player_went_offstage: bool
    opponent_recovered: bool
    recommendations: list[EdgeguardRecommendation] = field(default_factory=list)

    @property
    def was_successful(self) -> bool:
        """Whether the edgeguard was successful (opponent didn't recover)."""
        return not self.opponent_recovered


@dataclass
class EdgeguardStats:
    """Statistics about edgeguard situations."""

    total_situations: int = 0
    successful_edgeguards: int = 0
    passive_edgeguards: int = 0  # Didn't go offstage
    failed_edgeguards: int = 0
    success_rate: float = 0.0

    # By recovery height
    high_recovery_situations: int = 0
    mid_recovery_situations: int = 0
    low_recovery_situations: int = 0


@dataclass
class GameSummary:
    """High-level game summary."""

    player_character: Character
    opponent_character: Character
    stage: Stage
    duration_frames: int
    duration_seconds: float
    player_won: bool
    player_stocks_remaining: int
    opponent_stocks_remaining: int


@dataclass
class AnalysisResult:
    """Complete analysis result for a game."""

    # Game info
    summary: GameSummary

    # Statistics
    stats: AnalysisStats

    # Raw data
    situations: list[SituationFrame]
    situation_transitions: list[SituationTransition]
    mistakes: list[MistakeEvent]
    combos: list[ComboSequence]  # Offensive combos (player hitting opponent)
    combo_defense: list[ComboSequence]  # Defensive combos (opponent hitting player)
    aerials: list[AerialEvent]

    # AI divergence analysis
    divergences: list[DivergenceEvent] = field(default_factory=list)

    # Timestamps for replay review
    key_moments: list[int] = field(default_factory=list)

    # Neutral game analysis
    neutral: NeutralAnalysisResult | None = None

    # Contextual insights (actionable feedback)
    insights: list[ContextualInsight] = field(default_factory=list)

    # Contextual stats tracker (for detailed breakdowns)
    contextual_stats: ContextualStatsTracker | None = None

    # Milestone tracking (percent thresholds)
    milestones: list[MilestoneEvent] = field(default_factory=list)
    milestone_tracker: MilestoneTracker | None = None

    # Edgeguard analysis
    edgeguard_situations: list[EdgeguardSituation] = field(default_factory=list)
    edgeguard_stats: EdgeguardStats = field(default_factory=EdgeguardStats)
    edgeguard_advisor: EdgeguardAdvisor | None = None

    # Crouch cancel analysis
    cc_analysis: CCAnalysisResult | None = None

    # V-Cancel analysis
    vcancel_analysis: VCancelAnalysisResult | None = None

    # Smash charge analysis
    smash_charge_analysis: SmashChargeAnalysisResult | None = None

    def get_mistakes_by_type(self, mistake_type: MistakeType) -> list[MistakeEvent]:
        """Get mistakes filtered by type."""
        return [m for m in self.mistakes if m.type == mistake_type]

    def get_mistakes_by_severity(
        self, min_severity: float = 0.0
    ) -> list[MistakeEvent]:
        """Get mistakes at or above a severity threshold."""
        return [m for m in self.mistakes if m.severity >= min_severity]

    def get_frames_for_review(self, max_count: int = 20) -> list[int]:
        """Get most important frames for replay review.

        Prioritizes:
        1. High-severity mistakes
        2. Situation transitions
        3. Combo starters
        """
        frames: list[tuple[int, float]] = []  # (frame, priority)

        # Add mistake frames with priority based on severity
        for mistake in self.mistakes:
            frames.append((mistake.frame, mistake.severity * 10))

        # Add situation transitions
        for transition in self.situation_transitions:
            # Prioritize disadvantage transitions
            priority = 3.0
            if transition.to_situation in [
                Situation.DISADVANTAGE_HITSTUN,
                Situation.DISADVANTAGE_OFFSTAGE,
            ]:
                priority = 5.0
            frames.append((transition.frame, priority))

        # Add combo starters
        for combo in self.combos:
            if combo.total_damage >= 20:
                frames.append((combo.start_frame, combo.total_damage / 10))

        # Sort by priority, take top N, return sorted by frame
        frames.sort(key=lambda x: x[1], reverse=True)
        top_frames = [f[0] for f in frames[:max_count]]
        return sorted(set(top_frames))


class AnalysisEngine:
    """Orchestrates game analysis.

    The engine coordinates all analysis components:
    - Frame analysis
    - Situation classification
    - Mistake detection
    - AI divergence analysis
    - Input quality analysis
    - Statistics computation
    - Calculator-enhanced analysis (optional)
    """

    def __init__(
        self,
        knowledge_base: KnowledgeBase | None = None,
        detector_registry: DetectorRegistry | None = None,
        ai_model: BaseModel | None = None,
        enable_ai_analysis: bool = False,
        calculator_enhanced: bool = False,
        calculator_backend: str = "browser",
        native_pal_version: bool = False,
        player_character: str | None = None,
        opponent_character: str | None = None,
        stage: str | None = None,
    ):
        """Initialize analysis engine.

        Args:
            knowledge_base: Knowledge base with character data, etc.
            detector_registry: Registry of mistake detectors
            ai_model: AI model for divergence analysis (uses MockModel if not provided)
            enable_ai_analysis: Whether to run AI divergence analysis
            calculator_enhanced: Whether to use iKneeData calculator for precise analysis
            calculator_backend: Backend to use when calculator_enhanced is enabled
            native_pal_version: Use PAL weights for the experimental native backend
            player_character: Player character for calculator queries
                (auto-detected if not provided)
            opponent_character: Opponent character for calculator queries
                (auto-detected if not provided)
            stage: Stage for calculator queries (auto-detected if not provided)
        """
        self.knowledge_base = knowledge_base
        self.ai_model = ai_model or MockModel()
        self.enable_ai_analysis = enable_ai_analysis
        self.calculator_enhanced = calculator_enhanced
        self._calculator: CalculatorInterface | None = None
        self._player_character = player_character
        self._opponent_character = opponent_character
        self._stage = stage

        if calculator_enhanced:
            self._calculator = create_calculator_backend(
                calculator_backend,
                pal_version=native_pal_version,
            )
            # Use can_be_used() to check if playwright is installed (browser not running yet)
            if not self._calculator.can_be_used():
                # Fall back to get_calculator() in case a custom one was set
                self._calculator = get_calculator()
                if not (hasattr(self._calculator, 'can_be_used') and
                        self._calculator.can_be_used()):
                    # Log warning but continue - will use static data
                    logger.warning(
                        "Calculator enhancement requested but calculator unavailable. "
                        "Install browser support with: playwright install chromium, "
                        "or select the experimental native backend."
                    )

        # Create detector registry with calculator if available
        # Note: Registry will be recreated in analyze() if character/stage info changes
        self.detector_registry = detector_registry or self._create_detector_registry()

    @property
    def calculator(self) -> CalculatorInterface | None:
        """Get calculator if available and enabled."""
        if self._calculator:
            # Check can_be_used() for lazy initialization support
            if hasattr(self._calculator, 'can_be_used'):
                if self._calculator.can_be_used():
                    return self._calculator
            elif self._calculator.is_available():
                return self._calculator
        return None

    def _create_detector_registry(
        self,
        player_character: str | None = None,
        opponent_character: str | None = None,
        stage: str | None = None,
    ) -> DetectorRegistry:
        """Create detector registry with calculator integration.

        Args:
            player_character: Override player character
            opponent_character: Override opponent character
            stage: Override stage

        Returns:
            DetectorRegistry configured with calculator if available
        """
        # Get punish trees from knowledge base if available
        punish_trees = None
        if self.knowledge_base:
            char = player_character or self._player_character or "fox"
            char_config = self.knowledge_base.get_character(char)
            if char_config and hasattr(char_config, 'punish_trees'):
                punish_trees = char_config.punish_trees

        return create_default_registry(
            calculator=self.calculator,
            player_character=player_character or self._player_character,
            opponent_character=opponent_character or self._opponent_character,
            stage=stage or self._stage,
            punish_trees=punish_trees,
        )

    def analyze(self, game: ParsedGame) -> AnalysisResult:
        """Run complete analysis on a game.

        Args:
            game: Parsed game data

        Returns:
            Complete analysis result

        Raises:
            ValueError: If game has no frames or invalid data
        """
        # Validate input
        if not game.frames:
            raise ValueError("Game has no frames to analyze")

        if len(game.frames) < 60:  # Less than 1 second
            raise ValueError(f"Game too short ({len(game.frames)} frames). Minimum is 60 frames.")

        # Get stage geometry (graceful fallback to None if unknown stage)
        stage_geometry = STAGE_GEOMETRY.get(game.metadata.stage)

        # Run frame analysis
        analyzer = FrameAnalyzer(game)
        try:
            analyzer.analyze()
        except Exception as e:
            raise ValueError(f"Frame analysis failed: {e}") from e

        # Classify situations
        classifier = SituationClassifier(stage_geometry)
        situations = classifier.classify_game(game)
        situation_transitions = classifier.get_transitions(situations)

        # Get character data if available
        character_data = None
        player_char_name = self._get_character_name(game.metadata.player_character)
        opponent_char_name = self._get_character_name(game.metadata.opponent_character)
        if hasattr(game.metadata.stage, 'name'):
            stage_name = game.metadata.stage.name.lower()
        else:
            stage_name = str(game.metadata.stage).lower()

        if self.knowledge_base:
            char_config = self.knowledge_base.get_character(player_char_name)
            if char_config:
                character_data = char_config.model_dump()

        # Recreate detector registry with game-specific info if calculator is enabled
        # This ensures detectors have accurate character/stage context
        if self.calculator_enhanced and self.calculator is not None:
            self.detector_registry = self._create_detector_registry(
                player_character=player_char_name,
                opponent_character=opponent_char_name,
                stage=stage_name,
            )

        # Detect mistakes
        mistakes = self.detector_registry.detect_all(
            game, analyzer, situations, character_data
        )

        # Run input quality analysis
        input_quality_analyzer = InputQualityAnalyzer()
        input_stats = input_quality_analyzer.analyze(game)
        di_events = input_quality_analyzer.di_events  # Keep reference to DI events

        # Run neutral game analysis
        neutral_analyzer = NeutralAnalyzer(stage_geometry)
        neutral_result = neutral_analyzer.analyze(game)

        # Run milestone tracking if calculator enhanced
        milestone_tracker: MilestoneTracker | None = None
        milestones: list[MilestoneEvent] = []
        if self.calculator_enhanced:
            milestone_tracker, milestones = self._track_milestones(
                game, player_char_name, opponent_char_name, stage_name
            )

        # Run edgeguard analysis if calculator enhanced
        edgeguard_situations: list[EdgeguardSituation] = []
        edgeguard_stats = EdgeguardStats()
        edgeguard_advisor: EdgeguardAdvisor | None = None
        if self.calculator_enhanced:
            edgeguard_advisor, edgeguard_situations, edgeguard_stats = (
                self._analyze_edgeguards(
                    game, situations, player_char_name, opponent_char_name, stage_name
                )
            )

        # Run crouch cancel analysis
        cc_analysis: CCAnalysisResult | None = None
        cc_analyzer = CCAnalyzer(
            calculator=self.calculator,
            player_character=player_char_name,
            opponent_character=opponent_char_name,
            stage=stage_name,
        )
        cc_analysis = cc_analyzer.analyze(game)
        if cc_analysis.total_opportunities > 0:
            logger.info(
                f"CC analysis complete: {cc_analysis.successful_ccs}/"
                f"{cc_analysis.total_opportunities} successful "
                f"({cc_analysis.cc_rate:.0%})"
            )

        # Run V-Cancel analysis
        vcancel_analysis: VCancelAnalysisResult | None = None
        vcancel_analyzer = VCancelAnalyzer(
            calculator=self.calculator,
            player_character=player_char_name,
            opponent_character=opponent_char_name,
            stage=stage_name,
        )
        vcancel_analysis = vcancel_analyzer.analyze(game)
        if vcancel_analysis.total_opportunities > 0:
            logger.info(
                f"V-Cancel analysis complete: {vcancel_analysis.successful_vcancels}/"
                f"{vcancel_analysis.total_opportunities} successful "
                f"({vcancel_analysis.vcancel_rate:.0%})"
            )

        # Run smash charge analysis (for the player's smashes)
        smash_charge_analysis: SmashChargeAnalysisResult | None = None
        smash_analyzer = SmashChargeAnalyzer(
            calculator=self.calculator,
            player_character=player_char_name,
            opponent_character=opponent_char_name,
            stage=stage_name,
        )
        smash_charge_analysis = smash_analyzer.analyze(game)
        if smash_charge_analysis.total_smash_attacks > 0:
            logger.info(
                f"Smash charge analysis: {smash_charge_analysis.charged_smashes}/"
                f"{smash_charge_analysis.total_smash_attacks} smashes charged "
                f"(avg {smash_charge_analysis.average_charge:.1f} frames)"
            )

        # Build contextual stats tracker for detailed insights
        contextual_tracker = self._build_contextual_stats(
            game, analyzer, situations, mistakes, di_events
        )

        # Generate contextual insights
        insights = generate_contextual_feedback(contextual_tracker)

        # Add milestone-based insights
        if milestones:
            milestone_insights = self._generate_milestone_insights(milestones, milestone_tracker)
            insights.extend(milestone_insights)

        # Add edgeguard insights
        if edgeguard_situations:
            edgeguard_insights = self._generate_edgeguard_insights(
                edgeguard_situations, edgeguard_stats, edgeguard_advisor
            )
            insights.extend(edgeguard_insights)

        # Run AI divergence analysis if enabled
        divergences: list[DivergenceEvent] = []
        if self.enable_ai_analysis:
            divergence_analyzer = DivergenceAnalyzer(self.ai_model)
            divergences = divergence_analyzer.analyze(game, situations)

        # Compute statistics (including input quality, CC, and V-Cancel analysis)
        stats = self._compute_stats(
            game, analyzer, situations, mistakes, input_stats, cc_analysis,
            vcancel_analysis
        )

        # Create summary
        summary = self._create_summary(game)

        # Build result
        result = AnalysisResult(
            summary=summary,
            stats=stats,
            situations=situations,
            situation_transitions=situation_transitions,
            mistakes=mistakes,
            combos=analyzer.combos,
            combo_defense=analyzer.combo_defense,
            aerials=analyzer.aerial_events,
            divergences=divergences,
            neutral=neutral_result,
            insights=insights,
            contextual_stats=contextual_tracker,
            milestones=milestones,
            milestone_tracker=milestone_tracker,
            edgeguard_situations=edgeguard_situations,
            edgeguard_stats=edgeguard_stats,
            edgeguard_advisor=edgeguard_advisor,
            cc_analysis=cc_analysis,
            vcancel_analysis=vcancel_analysis,
            smash_charge_analysis=smash_charge_analysis,
        )

        # Add key moments (including divergence and milestone frames)
        result.key_moments = result.get_frames_for_review()
        if divergences:
            divergence_frames = [d.frame for d in divergences[:10]]
            result.key_moments = sorted(set(result.key_moments + divergence_frames))
        if milestones:
            # Add high-priority milestone frames (danger/critical zone entries)
            important_milestones = [
                m for m in milestones
                if m.type in [
                    MilestoneType.ENTERED_DANGER_ZONE,
                    MilestoneType.ENTERED_CRITICAL_ZONE,
                ]
            ]
            milestone_frames = [m.frame for m in important_milestones[:5]]
            result.key_moments = sorted(set(result.key_moments + milestone_frames))

        return result

    def _get_character_name(self, character: Character) -> str:
        """Get character name string from enum."""
        names = {
            Character.FOX: "fox",
            Character.FALCO: "falco",
            Character.MARTH: "marth",
            Character.SHEIK: "sheik",
            Character.CAPTAIN_FALCON: "falcon",
            Character.JIGGLYPUFF: "puff",
            Character.PEACH: "peach",
            Character.ICE_CLIMBERS: "icies",
        }
        return names.get(character, character.name.lower())

    def _create_summary(self, game: ParsedGame) -> GameSummary:
        """Create game summary."""
        # Determine winner by checking final stocks
        last_frame = game.frames[-1] if game.frames else None

        player_stocks = 0
        opponent_stocks = 0
        if last_frame:
            player_stocks = last_frame.player.stock_count
            opponent_stocks = last_frame.opponent.stock_count

        player_won = player_stocks > opponent_stocks

        return GameSummary(
            player_character=game.metadata.player_character,
            opponent_character=game.metadata.opponent_character,
            stage=game.metadata.stage,
            duration_frames=game.metadata.duration_frames,
            duration_seconds=game.metadata.duration_frames / 60.0,
            player_won=player_won,
            player_stocks_remaining=player_stocks,
            opponent_stocks_remaining=opponent_stocks,
        )

    def _compute_stats(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame],
        mistakes: list[MistakeEvent],
        input_quality: InputQualityStats | None = None,
        cc_analysis: CCAnalysisResult | None = None,
        vcancel_analysis: VCancelAnalysisResult | None = None,
    ) -> AnalysisStats:
        """Compute analysis statistics."""
        stats = AnalysisStats()

        # L-cancel stats
        stats.lcancel = self._compute_lcancel_stats(analyzer, mistakes)

        # Tech stats
        stats.tech = self._compute_tech_stats(analyzer, mistakes)

        # Punish stats
        stats.punish = self._compute_punish_stats(analyzer, game)

        # Input quality stats
        if input_quality:
            stats.input_quality = InputStats(
                di_quality_rates={
                    q.value: input_quality.di_quality_rate(q)
                    for q in DIQuality
                },
                avg_di_magnitude=input_quality.avg_di_magnitude,
                total_sdi_inputs=input_quality.total_sdi_inputs,
                avg_sdi_per_hitstun=input_quality.avg_sdi_per_hitstun,
                dash_dance_instances=input_quality.dash_dance_instances,
            )

        # Crouch cancel stats
        if cc_analysis:
            grade, grade_explanation = get_cc_grade(cc_analysis.cc_rate)
            calculator_verified = any(
                o.calculator_verified for o in cc_analysis.opportunities
            )
            stats.crouch_cancel = CCStats(
                total_opportunities=cc_analysis.total_opportunities,
                successful_ccs=cc_analysis.successful_ccs,
                missed_ccs=cc_analysis.missed_ccs,
                rate=cc_analysis.cc_rate * 100,  # Convert to percentage
                grade=grade,
                grade_explanation=grade_explanation,
                total_hitstun_saved=cc_analysis.total_hitstun_saved,
                calculator_verified=calculator_verified,
                missed_by_move=cc_analysis.get_missed_by_move(),
            )

        # V-Cancel stats
        if vcancel_analysis:
            grade, grade_explanation = get_vcancel_grade(vcancel_analysis.vcancel_rate)
            calculator_verified = any(
                o.calculator_verified for o in vcancel_analysis.opportunities
            )
            stats.v_cancel = VCancelStats(
                total_opportunities=vcancel_analysis.total_opportunities,
                successful_vcancels=vcancel_analysis.successful_vcancels,
                rate=vcancel_analysis.vcancel_rate * 100,  # Convert to percentage
                grade=grade,
                grade_explanation=grade_explanation,
                survival_relevant_vcancels=vcancel_analysis.survival_relevant_vcancels,
                calculator_verified=calculator_verified,
            )

        # Situation frame counts
        stats.situation_frames = {}
        for sf in situations:
            stats.situation_frames[sf.situation] = (
                stats.situation_frames.get(sf.situation, 0) + 1
            )

        # Mistake counts
        stats.mistake_counts = {}
        for mistake in mistakes:
            stats.mistake_counts[mistake.type] = (
                stats.mistake_counts.get(mistake.type, 0) + 1
            )

        return stats

    def _compute_lcancel_stats(
        self,
        analyzer: FrameAnalyzer,
        mistakes: list[MistakeEvent],
    ) -> LCancelStats:
        """Compute L-cancel statistics."""
        stats = LCancelStats()

        # Count aerials that landed
        aerials_with_landing = [
            a for a in analyzer.aerial_events
            if a.landing_frame is not None
        ]
        stats.total_aerials = len(aerials_with_landing)

        # Count missed L-cancels from mistakes
        lcancel_mistakes = [
            m for m in mistakes
            if m.type == MistakeType.MISSED_LCANCEL
        ]
        stats.missed_lcancels = len(lcancel_mistakes)
        stats.successful_lcancels = stats.total_aerials - stats.missed_lcancels

        # Calculate rate
        if stats.total_aerials > 0:
            stats.rate = (stats.successful_lcancels / stats.total_aerials) * 100

        # Per-aerial breakdown
        for aerial in aerials_with_landing:
            name = aerial.aerial_name
            if name not in stats.by_aerial:
                stats.by_aerial[name] = {"total": 0, "missed": 0}
            stats.by_aerial[name]["total"] += 1

        for mistake in lcancel_mistakes:
            if mistake.aerial_name and mistake.aerial_name in stats.by_aerial:
                stats.by_aerial[mistake.aerial_name]["missed"] += 1

        return stats

    def _compute_tech_stats(
        self,
        analyzer: FrameAnalyzer,
        mistakes: list[MistakeEvent],
    ) -> TechStats:
        """Compute tech statistics."""
        stats = TechStats()

        stats.total_tech_situations = len(analyzer.tech_events)
        stats.missed_techs = len([
            t for t in analyzer.tech_events if not t.was_successful
        ])
        stats.successful_techs = stats.total_tech_situations - stats.missed_techs

        if stats.total_tech_situations > 0:
            stats.rate = (stats.successful_techs / stats.total_tech_situations) * 100

        # Calculate damage from missed techs
        tech_mistakes = [m for m in mistakes if m.type == MistakeType.MISSED_TECH]
        stats.damage_from_missed_techs = sum(
            m.details.get("followup_damage", 0) for m in tech_mistakes
        )

        return stats

    def _build_contextual_stats(
        self,
        game: ParsedGame,
        analyzer: FrameAnalyzer,
        situations: list[SituationFrame],
        mistakes: list[MistakeEvent],
        di_events: list,
    ) -> ContextualStatsTracker:
        """Build contextual statistics tracker with full game data."""
        from mra.analysis.input_quality import DIAnalysis

        tracker = ContextualStatsTracker()
        total_frames = len(game.frames)

        # Build situation lookup for quick access
        {sf.frame: sf.situation for sf in situations}

        # Track L-cancels with full context
        for aerial in analyzer.aerial_events:
            if aerial.landing_frame is None:
                continue

            frame_data = game.get_frame(aerial.landing_frame)
            if not frame_data:
                continue

            player = frame_data.player
            opponent = frame_data.opponent

            # Determine if L-cancel was successful
            was_missed = any(
                m.type == MistakeType.MISSED_LCANCEL and
                abs(m.frame - aerial.landing_frame) < 5
                for m in mistakes
            )

            # Determine hit result
            hit_result = HitResult.WHIFFED
            if opponent.action_state in SHIELD_STATES:
                hit_result = HitResult.SHIELDED
            elif is_in_hitstun(opponent.action_state):
                hit_result = HitResult.HIT

            tracker.record_lcancel(
                move=aerial.aerial_name,
                success=not was_missed,
                player=player,
                opponent=opponent,
                frame=aerial.landing_frame,
                total_frames=total_frames,
                hit_result=hit_result,
            )

        # Track techs with context
        for tech_event in analyzer.tech_events:
            frame_data = game.get_frame(tech_event.frame)
            if not frame_data:
                continue

            tracker.record_tech(
                tech_type=tech_event.tech_type or "grounded",
                success=tech_event.was_successful,
                player=frame_data.player,
                frame=tech_event.frame,
                total_frames=total_frames,
            )

        # Track DI from DI analysis events
        for di_event in di_events:
            if not isinstance(di_event, DIAnalysis):
                continue

            frame_data = game.get_frame(di_event.start_frame)
            if not frame_data:
                continue

            # Determine if this was a kill-percent hit
            was_kill_move = frame_data.player.percent > 80

            tracker.record_di(
                quality=di_event.quality.value,
                magnitude=di_event.max_magnitude,
                player=frame_data.player,
                frame=di_event.start_frame,
                total_frames=total_frames,
                was_kill_move=was_kill_move,
            )

        # Track punishes with context
        for combo in analyzer.combos:
            frame_data = game.get_frame(combo.start_frame)
            if not frame_data:
                continue

            tracker.record_punish(
                opener=combo.opener or "unknown",
                damage=combo.total_damage,
                player=frame_data.player,
                opponent=frame_data.opponent,
                frame=combo.start_frame,
                total_frames=total_frames,
                resulted_in_kill=combo.killed,
            )

        return tracker

    def _compute_punish_stats(
        self,
        analyzer: FrameAnalyzer,
        game: ParsedGame,
    ) -> PunishStats:
        """Compute punish statistics."""
        stats = PunishStats()

        stats.total_openings = len(analyzer.combos)

        if analyzer.combos:
            stats.total_damage = sum(c.total_damage for c in analyzer.combos)
            stats.average_damage_per_opening = (
                stats.total_damage / stats.total_openings
            )

            # Count kills (combos that ended with stock loss)
            # This is approximate - check if opponent stock changed
            for combo in analyzer.combos:
                if combo.killed:
                    stats.kills += 1

            if stats.kills > 0:
                stats.openings_per_kill = stats.total_openings / stats.kills

        return stats

    def _track_milestones(
        self,
        game: ParsedGame,
        player_char_name: str,
        opponent_char_name: str,
        stage_name: str,
    ) -> tuple[MilestoneTracker | None, list[MilestoneEvent]]:
        """Track percent milestones during the game.

        Args:
            game: Parsed game data
            player_char_name: Player character name
            opponent_char_name: Opponent character name
            stage_name: Stage name

        Returns:
            Tuple of (MilestoneTracker, list of MilestoneEvents)
        """
        # Convert names to calculator enums
        try:
            player_calc = CalcCharacter(player_char_name)
            opponent_calc = CalcCharacter(opponent_char_name)

            # Map stage names to calculator enum values
            stage_mapping = {
                "battlefield": "bf",
                "final_destination": "fd",
                "yoshis_story": "ys",
                "dream_land": "dl",
                "dreamland": "dl",
                "fountain_of_dreams": "fod",
                "pokemon_stadium": "ps",
            }
            stage_value = stage_mapping.get(stage_name, stage_name)
            stage_calc = CalcStage(stage_value)
        except (ValueError, KeyError) as e:
            logger.warning(f"Could not map characters/stage for milestone tracking: {e}")
            return None, []

        # Create milestone tracker with calculator-enabled generator
        generator = ScoutingReportGenerator(calculator=self._calculator)
        tracker = MilestoneTracker(generator=generator)
        if not tracker.load_report(player_calc, opponent_calc, stage_calc):
            logger.info("Milestone tracking disabled - no scouting report available")
            return None, []

        # Process each frame
        for frame in game.frames:
            tracker.process_frame(
                frame=frame.frame,
                player_percent=frame.player.percent,
                opponent_percent=frame.opponent.percent,
                player_stocks=frame.player.stock_count,
                opponent_stocks=frame.opponent.stock_count,
            )

        logger.info(
            f"Milestone tracking complete: {len(tracker.events)} events detected"
        )
        return tracker, tracker.events

    def _generate_milestone_insights(
        self,
        milestones: list[MilestoneEvent],
        tracker: MilestoneTracker | None,
    ) -> list[ContextualInsight]:
        """Generate insights from milestone events.

        Args:
            milestones: List of milestone events
            tracker: MilestoneTracker with summary data

        Returns:
            List of ContextualInsight objects
        """
        from mra.analysis.contextual_stats import InsightSeverity

        insights: list[ContextualInsight] = []

        if not milestones or not tracker:
            return insights

        # Get summary data
        summary = tracker.get_summary()

        # Insight: How many kill options unlocked during the game
        kill_options = summary.get("kill_options_unlocked", 0)
        if kill_options > 0:
            insights.append(
                ContextualInsight(
                    category="milestones",
                    severity=InsightSeverity.MINOR,
                    title="Kill Options Awareness",
                    description=(
                        f"You had {kill_options} kill moves become active during the game. "
                        f"Being aware of when moves start killing helps optimize punishes."
                    ),
                    your_stat=float(kill_options),
                    baseline_stat=0.0,
                    context={"kill_options": kill_options},
                    actionable_tip=(
                        "Look for opportunities to land kill moves "
                        "once opponent exceeds threshold percent."
                    ),
                )
            )

        # Insight: Danger zone entries (defensive awareness)
        danger_entries = summary.get("danger_zone_entries", 0)
        if danger_entries > 0:
            danger_events = summary.get("key_defensive_events", [])
            first_danger = danger_events[0] if danger_events else None

            insights.append(
                ContextualInsight(
                    category="milestones",
                    severity=InsightSeverity.IMPORTANT,
                    title="Survival Awareness",
                    description=(
                        f"You entered the danger zone {danger_entries} time(s) this game. "
                        f"{'First at ' + first_danger.to_timestamp() if first_danger else ''}"
                    ),
                    your_stat=float(danger_entries),
                    baseline_stat=0.0,
                    context={
                        "danger_entries": danger_entries,
                        "first_danger_frame": first_danger.frame if first_danger else None,
                    },
                    actionable_tip="When in danger zone, prioritize safe options and optimal DI.",
                )
            )

        # Insight: Critical zone entries (high priority)
        critical_entries = summary.get("critical_zone_entries", 0)
        if critical_entries > 0:
            insights.append(
                ContextualInsight(
                    category="milestones",
                    severity=InsightSeverity.CRITICAL,
                    title="Critical Percent Awareness",
                    description=(
                        f"You reached critical percent {critical_entries} time(s) where "
                        f"opponent's moves kill even with optimal DI."
                    ),
                    your_stat=float(critical_entries),
                    baseline_stat=0.0,
                    context={"critical_entries": critical_entries},
                    actionable_tip=(
                        "At critical percent, focus on not getting hit. "
                        "Consider camping or playing defensive."
                    ),
                )
            )

        # Insight: Guaranteed kills available
        guaranteed_kills = summary.get("guaranteed_kills_unlocked", 0)
        if guaranteed_kills > 0:
            insights.append(
                ContextualInsight(
                    category="milestones",
                    severity=InsightSeverity.MINOR,
                    title="Guaranteed Kill Opportunities",
                    description=(
                        f"{guaranteed_kills} of your moves became guaranteed kills "
                        f"(work with any DI) during the game."
                    ),
                    your_stat=float(guaranteed_kills),
                    baseline_stat=0.0,
                    context={"guaranteed_kills": guaranteed_kills},
                    actionable_tip=(
                        "Guaranteed kills are safe to go for - "
                        "opponent cannot survive with DI."
                    ),
                )
            )

        return insights

    def _analyze_edgeguards(
        self,
        game: ParsedGame,
        situations: list[SituationFrame],
        player_char_name: str,
        opponent_char_name: str,
        stage_name: str,
    ) -> tuple[EdgeguardAdvisor | None, list[EdgeguardSituation], EdgeguardStats]:
        """Analyze edgeguard situations during the game.

        Args:
            game: Parsed game data
            situations: Classified situations
            player_char_name: Player character name
            opponent_char_name: Opponent character name
            stage_name: Stage name

        Returns:
            Tuple of (advisor, situations, stats)
        """
        # Convert names to calculator enums
        try:
            player_calc = CalcCharacter(player_char_name)
            opponent_calc = CalcCharacter(opponent_char_name)

            # Map stage names to calculator enum values
            stage_mapping = {
                "battlefield": "bf",
                "final_destination": "fd",
                "yoshis_story": "ys",
                "dream_land": "dl",
                "dreamland": "dl",
                "fountain_of_dreams": "fod",
                "pokemon_stadium": "ps",
            }
            stage_value = stage_mapping.get(stage_name, stage_name)
            stage_calc = CalcStage(stage_value)
        except (ValueError, KeyError) as e:
            logger.warning(f"Could not map characters/stage for edgeguard analysis: {e}")
            return None, [], EdgeguardStats()

        # Create edgeguard advisor
        advisor = create_edgeguard_advisor(player_calc, opponent_calc, stage_calc)

        # Track edgeguard situations
        edgeguard_situations: list[EdgeguardSituation] = []
        stats = EdgeguardStats()

        # State tracking for detecting edgeguard sequences
        opponent_offstage = False
        opponent_offstage_start = 0
        opponent_min_y = 0.0
        opponent_x_at_start = 0.0
        player_went_offstage = False

        stage_geometry = STAGE_GEOMETRY.get(game.metadata.stage)
        ledge_y = 0.0  # Default
        stage_left = -70.0
        stage_right = 70.0
        if stage_geometry:
            ledge_y = stage_geometry.ledge_left_y  # Use ledge y position
            stage_left = stage_geometry.ground_left
            stage_right = stage_geometry.ground_right

        for frame in game.frames:
            opponent = frame.opponent
            player = frame.player

            # Check if opponent goes offstage
            is_offstage = (
                opponent.position_x < stage_left - 5 or
                opponent.position_x > stage_right + 5 or
                opponent.position_y < ledge_y - 10
            )

            if is_offstage and not opponent_offstage:
                # Opponent just went offstage
                opponent_offstage = True
                opponent_offstage_start = frame.frame
                opponent_min_y = opponent.position_y
                opponent_x_at_start = opponent.position_x
                player_went_offstage = False
            elif is_offstage and opponent_offstage:
                # Track lowest point and player behavior
                opponent_min_y = min(opponent_min_y, opponent.position_y)
                player_is_offstage = (
                    player.position_x < stage_left - 5 or
                    player.position_x > stage_right + 5 or
                    player.position_y < ledge_y - 10
                )
                if player_is_offstage:
                    player_went_offstage = True
            elif not is_offstage and opponent_offstage:
                # Opponent recovered - analyze the situation
                opponent_offstage = False

                # Determine if recovery was successful
                opponent_recovered = opponent.stock_count == game.get_frame(
                    opponent_offstage_start
                ).opponent.stock_count if game.get_frame(opponent_offstage_start) else True

                # Create edgeguard scenario
                scenario = EdgeguardScenario(
                    opponent_x=opponent_x_at_start,
                    opponent_y=opponent_min_y,
                    opponent_percent=opponent.percent,
                    has_double_jump=True,  # Assume true (hard to detect)
                )

                # Get recommendations
                recommendations = advisor.analyze_scenario(scenario)

                situation = EdgeguardSituation(
                    frame=opponent_offstage_start,
                    opponent_percent=opponent.percent,
                    opponent_x=opponent_x_at_start,
                    opponent_y=opponent_min_y,
                    recovery_height=scenario.height_category,
                    player_went_offstage=player_went_offstage,
                    opponent_recovered=opponent_recovered,
                    recommendations=recommendations,
                )
                edgeguard_situations.append(situation)

                # Update stats
                stats.total_situations += 1
                if situation.recovery_height == RecoveryHeight.HIGH:
                    stats.high_recovery_situations += 1
                elif situation.recovery_height == RecoveryHeight.LOW:
                    stats.low_recovery_situations += 1
                else:
                    stats.mid_recovery_situations += 1

                if not opponent_recovered:
                    stats.successful_edgeguards += 1
                elif not player_went_offstage:
                    stats.passive_edgeguards += 1
                else:
                    stats.failed_edgeguards += 1

        # Calculate success rate
        if stats.total_situations > 0:
            stats.success_rate = (
                stats.successful_edgeguards / stats.total_situations
            ) * 100

        logger.info(
            f"Edgeguard analysis complete: {stats.total_situations} situations, "
            f"{stats.success_rate:.1f}% success rate"
        )
        return advisor, edgeguard_situations, stats

    def _generate_edgeguard_insights(
        self,
        situations: list[EdgeguardSituation],
        stats: EdgeguardStats,
        advisor: EdgeguardAdvisor | None,
    ) -> list[ContextualInsight]:
        """Generate insights from edgeguard analysis.

        Args:
            situations: List of edgeguard situations
            stats: Edgeguard statistics
            advisor: Edgeguard advisor

        Returns:
            List of ContextualInsight objects
        """
        from mra.analysis.contextual_stats import InsightSeverity

        insights: list[ContextualInsight] = []

        if not situations:
            return insights

        # Insight: Overall edgeguard success rate
        if stats.total_situations >= 3:
            severity = InsightSeverity.MINOR
            if stats.success_rate < 30:
                severity = InsightSeverity.IMPORTANT
            elif stats.success_rate < 50:
                severity = InsightSeverity.IMPORTANT

            insights.append(
                ContextualInsight(
                    category="edgeguard",
                    severity=severity,
                    title="Edgeguard Success Rate",
                    description=(
                        f"You successfully edgeguarded {stats.successful_edgeguards}/"
                        f"{stats.total_situations} times ({stats.success_rate:.0f}%)."
                    ),
                    your_stat=stats.success_rate,
                    baseline_stat=50.0,  # Target 50% success rate
                    context={
                        "successful": stats.successful_edgeguards,
                        "total": stats.total_situations,
                    },
                    actionable_tip=(
                        "Study your opponent's recovery patterns and "
                        "position to cover their options."
                    ),
                )
            )

        # Insight: Passive edgeguarding
        if stats.passive_edgeguards >= 2:
            passive_rate = (stats.passive_edgeguards / stats.total_situations) * 100
            if passive_rate >= 40:
                insights.append(
                    ContextualInsight(
                        category="edgeguard",
                        severity=InsightSeverity.IMPORTANT,
                        title="Passive Edgeguarding",
                        description=(
                            f"You stayed on stage during {stats.passive_edgeguards} "
                            f"edgeguard opportunities ({passive_rate:.0f}%)."
                        ),
                        your_stat=passive_rate,
                        baseline_stat=20.0,
                        context={"passive": stats.passive_edgeguards},
                        actionable_tip=(
                            "Consider going offstage more often to contest recovery. "
                            "Even covering ledge is better than waiting center stage."
                        ),
                    )
                )

        # Insight: Recovery height patterns
        if stats.low_recovery_situations >= 2 and advisor:
            opp_recovery = advisor.opponent_recovery
            if opp_recovery.up_b_sweetspot_only:
                insights.append(
                    ContextualInsight(
                        category="edgeguard",
                        severity=InsightSeverity.MINOR,
                        title="Low Recovery Exploitation",
                        description=(
                            f"{advisor.opponent.value} was forced to recover low "
                            f"{stats.low_recovery_situations} times. "
                            f"Their up-B must sweetspot the ledge."
                        ),
                        your_stat=float(stats.low_recovery_situations),
                        baseline_stat=0.0,
                        context={"low_recoveries": stats.low_recovery_situations},
                        actionable_tip=(
                            "Hold ledge to deny their up-B sweetspot, "
                            "or time a ledge drop aerial to intercept."
                        ),
                    )
                )

        return insights


def analyze_game(
    game: ParsedGame,
    knowledge_base: KnowledgeBase | None = None,
    enable_ai_analysis: bool = False,
    ai_model: BaseModel | None = None,
    calculator_enhanced: bool = False,
    calculator_backend: str = "browser",
    native_pal_version: bool = False,
    player_character: str | None = None,
    opponent_character: str | None = None,
    stage: str | None = None,
) -> AnalysisResult:
    """Convenience function to analyze a game.

    Args:
        game: Parsed game data
        knowledge_base: Optional knowledge base for character data
        enable_ai_analysis: Whether to run AI divergence analysis
        ai_model: AI model for predictions (uses MockModel if not provided)
        calculator_enhanced: Whether to use iKneeData calculator for precise analysis
        calculator_backend: Backend to use when calculator_enhanced is enabled
        native_pal_version: Use PAL weights for the experimental native backend
        player_character: Player character for calculator queries
        opponent_character: Opponent character for calculator queries
        stage: Stage for calculator queries

    Returns:
        Complete analysis result
    """
    engine = AnalysisEngine(
        knowledge_base=knowledge_base,
        enable_ai_analysis=enable_ai_analysis,
        ai_model=ai_model,
        calculator_enhanced=calculator_enhanced,
        calculator_backend=calculator_backend,
        native_pal_version=native_pal_version,
        player_character=player_character,
        opponent_character=opponent_character,
        stage=stage,
    )
    return engine.analyze(game)
