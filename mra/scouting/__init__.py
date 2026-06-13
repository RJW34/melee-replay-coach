"""Scouting module for matchup analysis.

Provides pre-game knowledge about character matchups including:
- Kill thresholds for all relevant moves
- Crouch cancel windows
- Kill confirm routes
- Strategic recommendations

Usage:
    from mra.scouting import get_scouting_report, ScoutingReportGenerator
    from mra.calculator.models import Character, Stage

    # Quick access (uses cache if available)
    report = get_scouting_report(Character.FOX, Character.MARTH, Stage.BATTLEFIELD)
    print(report.to_markdown())

    # Or use generator directly for more control
    generator = ScoutingReportGenerator()
    report = generator.generate_sync(
        player=Character.FOX,
        opponent=Character.MARTH,
        stage=Stage.BATTLEFIELD,
        progress_callback=lambda cur, tot, desc: print(f"{cur}/{tot}: {desc}"),
    )
"""
from mra.scouting.cache import ScoutingCache
from mra.scouting.edgeguard import (
    CHARACTER_RECOVERY,
    EdgeguardAdvisor,
    EdgeguardOption,
    EdgeguardRecommendation,
    EdgeguardRisk,
    EdgeguardScenario,
    RecoveryHeight,
    RecoveryProfile,
    RecoveryResource,
    create_edgeguard_advisor,
    get_recovery_profile,
)
from mra.scouting.generator import (
    ProgressCallback,
    ScoutingReportGenerator,
    get_scouting_generator,
    get_scouting_report,
)
from mra.scouting.milestones import (
    MilestoneEvent,
    MilestoneTracker,
    MilestoneTrackerState,
    MilestoneType,
    create_milestone_tracker,
    get_milestone_tracker,
)
from mra.scouting.report import (
    CCWindow,
    KillConfirmRoute,
    KillThreshold,
    MatchupScoutingReport,
)

__all__ = [
    # Data structures
    "KillThreshold",
    "CCWindow",
    "KillConfirmRoute",
    "MatchupScoutingReport",
    # Cache
    "ScoutingCache",
    # Generator
    "ScoutingReportGenerator",
    "ProgressCallback",
    # Milestone tracking
    "MilestoneType",
    "MilestoneEvent",
    "MilestoneTracker",
    "MilestoneTrackerState",
    # Edgeguard advisor
    "RecoveryResource",
    "RecoveryHeight",
    "EdgeguardOption",
    "EdgeguardRisk",
    "RecoveryProfile",
    "CHARACTER_RECOVERY",
    "EdgeguardScenario",
    "EdgeguardRecommendation",
    "EdgeguardAdvisor",
    # Convenience functions
    "get_scouting_generator",
    "get_scouting_report",
    "get_milestone_tracker",
    "create_milestone_tracker",
    "get_recovery_profile",
    "create_edgeguard_advisor",
]
