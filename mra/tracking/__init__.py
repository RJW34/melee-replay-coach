"""Multi-game session pattern tracking.

This module provides:
- Player profile management with auto-detection
- Session and game tracking
- Habit pattern detection with exploitability scoring
- Mental state inference
- Adaptation tracking
- Character-specific skill tier benchmarks
"""

from mra.tracking.models import (
    # Enums
    PercentState,
    GamePhase,
    StageRegion,
    Platform,
    Distance,
    AdvantageState,
    PressureContext,
    ActionCategory,
    Outcome,
    Trend,
    Exploitability,
    MentalState,
    Grade,
    SkillTier,
    # Core models
    SituationalContext,
    ActionWithRate,
    HabitPattern,
    MentalStateSnapshot,
    AdaptationEvent,
    GameRecord,
    SessionPatterns,
    SessionSummary,
    TierRequirements,
    CharacterBenchmarks,
    SkillSnapshot,
    SkillProgression,
    CareerPatterns,
    PlayerProfile,
)
from mra.tracking.storage import TrackingStorage, get_storage
from mra.tracking.profile import (
    ProfileManager,
    get_profile_manager,
    get_or_create_profile,
    record_session,
)
from mra.tracking.context import (
    ContextExtractor,
    get_extractor,
    extract_context,
)
from mra.tracking.patterns import (
    PatternDetector,
    get_detector,
    detect_patterns,
)
from mra.tracking.mental import (
    MentalStateAnalyzer,
    analyze_game_mental_state,
    get_average_mental_state,
)
from mra.tracking.adaptation import (
    AdaptationTracker,
    track_adaptation,
)
from mra.tracking.benchmarks import (
    get_benchmarks,
    classify_skill_tier,
    create_skill_snapshot,
)

__all__ = [
    # Enums
    "PercentState",
    "GamePhase",
    "StageRegion",
    "Platform",
    "Distance",
    "AdvantageState",
    "PressureContext",
    "ActionCategory",
    "Outcome",
    "Trend",
    "Exploitability",
    "MentalState",
    "Grade",
    "SkillTier",
    # Core models
    "SituationalContext",
    "ActionWithRate",
    "HabitPattern",
    "MentalStateSnapshot",
    "AdaptationEvent",
    "GameRecord",
    "SessionPatterns",
    "SessionSummary",
    "TierRequirements",
    "CharacterBenchmarks",
    "SkillSnapshot",
    "SkillProgression",
    "CareerPatterns",
    "PlayerProfile",
    # Storage
    "TrackingStorage",
    "get_storage",
    # Profile management
    "ProfileManager",
    "get_profile_manager",
    "get_or_create_profile",
    "record_session",
    # Context extraction
    "ContextExtractor",
    "get_extractor",
    "extract_context",
    # Pattern detection
    "PatternDetector",
    "get_detector",
    "detect_patterns",
    # Mental state
    "MentalStateAnalyzer",
    "analyze_game_mental_state",
    "get_average_mental_state",
    # Adaptation
    "AdaptationTracker",
    "track_adaptation",
    # Benchmarks
    "get_benchmarks",
    "classify_skill_tier",
    "create_skill_snapshot",
]
