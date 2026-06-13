"""Character-specific skill tier benchmarks.

Defines what metrics are expected at each skill tier for different characters.
Used to:
- Classify player skill level
- Identify what's holding them back from next tier
- Provide character-specific improvement targets
"""

import logging
from typing import Optional

from mra.parsing.types import Character
from mra.tracking.models import (
    CharacterBenchmarks,
    SkillSnapshot,
    SkillTier,
    TierRequirements,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Universal benchmark thresholds (min, max for tier)
# =============================================================================

UNIVERSAL_TIERS = {
    SkillTier.BEGINNER: TierRequirements(
        lcancel_rate=(0.0, 0.50),
        tech_rate=(0.0, 0.40),
        avg_punish_damage=(0.0, 20.0),
        openings_per_kill=(8.0, 999.0),
        neutral_win_rate=(0.0, 0.40),
        adaptation_score=(0.0, 0.30),
    ),
    SkillTier.INTERMEDIATE: TierRequirements(
        lcancel_rate=(0.50, 0.75),
        tech_rate=(0.40, 0.60),
        avg_punish_damage=(20.0, 35.0),
        openings_per_kill=(5.0, 8.0),
        neutral_win_rate=(0.40, 0.50),
        adaptation_score=(0.30, 0.50),
    ),
    SkillTier.COMPETITIVE: TierRequirements(
        lcancel_rate=(0.75, 0.90),
        tech_rate=(0.60, 0.80),
        avg_punish_damage=(35.0, 50.0),
        openings_per_kill=(3.5, 5.0),
        neutral_win_rate=(0.50, 0.55),
        adaptation_score=(0.50, 0.70),
    ),
    SkillTier.HIGH_LEVEL: TierRequirements(
        lcancel_rate=(0.90, 0.97),
        tech_rate=(0.80, 0.90),
        avg_punish_damage=(50.0, 70.0),
        openings_per_kill=(2.5, 3.5),
        neutral_win_rate=(0.55, 0.60),
        adaptation_score=(0.70, 0.85),
    ),
    SkillTier.TOP_LEVEL: TierRequirements(
        lcancel_rate=(0.97, 1.0),
        tech_rate=(0.90, 1.0),
        avg_punish_damage=(70.0, 100.0),
        openings_per_kill=(1.5, 2.5),
        neutral_win_rate=(0.60, 1.0),
        adaptation_score=(0.85, 1.0),
    ),
}


# =============================================================================
# Character-specific adjustments
# =============================================================================

def _create_fox_benchmarks() -> CharacterBenchmarks:
    """Create Fox-specific benchmarks.

    Fox requires:
    - Near-perfect L-cancels (shine timing)
    - High tech rate for shield pressure
    - Higher punish damage (waveshine combos)
    - Tight openings per kill (he kills early)
    """
    benchmarks = CharacterBenchmarks(character=Character.FOX)

    # Fox has stricter requirements due to his combo potential
    benchmarks.beginner = TierRequirements(
        lcancel_rate=(0.0, 0.55),
        tech_rate=(0.0, 0.45),
        avg_punish_damage=(0.0, 25.0),
        openings_per_kill=(7.0, 999.0),
        character_specific={
            "shine_followups": (0.0, 0.2),  # Shine -> followup rate
            "upsmash_confirms": (0.0, 0.3),  # Raw upsmash vs confirm
        }
    )

    benchmarks.intermediate = TierRequirements(
        lcancel_rate=(0.55, 0.80),
        tech_rate=(0.45, 0.65),
        avg_punish_damage=(25.0, 45.0),
        openings_per_kill=(4.5, 7.0),
        character_specific={
            "shine_followups": (0.2, 0.5),
            "upsmash_confirms": (0.3, 0.5),
            "drill_shine_rate": (0.0, 0.4),  # Drill -> shine rate
        }
    )

    benchmarks.competitive = TierRequirements(
        lcancel_rate=(0.80, 0.92),
        tech_rate=(0.65, 0.82),
        avg_punish_damage=(45.0, 65.0),
        openings_per_kill=(3.0, 4.5),
        character_specific={
            "shine_followups": (0.5, 0.7),
            "waveshine_rate": (0.3, 0.6),
            "upthrow_upair": (0.4, 0.7),
        }
    )

    benchmarks.high_level = TierRequirements(
        lcancel_rate=(0.92, 0.98),
        tech_rate=(0.82, 0.92),
        avg_punish_damage=(65.0, 85.0),
        openings_per_kill=(2.0, 3.0),
        character_specific={
            "shine_followups": (0.7, 0.85),
            "waveshine_rate": (0.6, 0.8),
            "multishine_rate": (0.0, 0.3),
        }
    )

    benchmarks.top_level = TierRequirements(
        lcancel_rate=(0.98, 1.0),
        tech_rate=(0.92, 1.0),
        avg_punish_damage=(85.0, 120.0),
        openings_per_kill=(1.5, 2.0),
        character_specific={
            "shine_followups": (0.85, 1.0),
            "waveshine_rate": (0.8, 1.0),
            "multishine_rate": (0.3, 1.0),
        }
    )

    return benchmarks


def _create_marth_benchmarks() -> CharacterBenchmarks:
    """Create Marth-specific benchmarks.

    Marth requires:
    - Consistent L-cancels for aerial spacing
    - Good tech for dash dance game
    - Moderate punish damage (tipper chains)
    - Focus on conversion rate (grab -> kill)
    """
    benchmarks = CharacterBenchmarks(character=Character.MARTH)

    benchmarks.beginner = TierRequirements(
        lcancel_rate=(0.0, 0.50),
        tech_rate=(0.0, 0.40),
        avg_punish_damage=(0.0, 20.0),
        openings_per_kill=(8.0, 999.0),
        character_specific={
            "tipper_rate": (0.0, 0.20),
            "grab_conversion": (0.0, 0.25),
        }
    )

    benchmarks.intermediate = TierRequirements(
        lcancel_rate=(0.50, 0.75),
        tech_rate=(0.40, 0.60),
        avg_punish_damage=(20.0, 35.0),
        openings_per_kill=(5.0, 8.0),
        character_specific={
            "tipper_rate": (0.20, 0.35),
            "grab_conversion": (0.25, 0.45),
            "chaingrab_length": (0.0, 3.0),
        }
    )

    benchmarks.competitive = TierRequirements(
        lcancel_rate=(0.75, 0.88),
        tech_rate=(0.60, 0.78),
        avg_punish_damage=(35.0, 50.0),
        openings_per_kill=(3.5, 5.0),
        character_specific={
            "tipper_rate": (0.35, 0.50),
            "grab_conversion": (0.45, 0.65),
            "chaingrab_length": (3.0, 4.0),
            "edgeguard_success": (0.4, 0.6),
        }
    )

    benchmarks.high_level = TierRequirements(
        lcancel_rate=(0.88, 0.96),
        tech_rate=(0.78, 0.88),
        avg_punish_damage=(50.0, 70.0),
        openings_per_kill=(2.5, 3.5),
        character_specific={
            "tipper_rate": (0.50, 0.65),
            "grab_conversion": (0.65, 0.80),
            "chaingrab_length": (4.0, 5.0),
            "edgeguard_success": (0.6, 0.75),
        }
    )

    benchmarks.top_level = TierRequirements(
        lcancel_rate=(0.96, 1.0),
        tech_rate=(0.88, 1.0),
        avg_punish_damage=(70.0, 100.0),
        openings_per_kill=(1.5, 2.5),
        character_specific={
            "tipper_rate": (0.65, 1.0),
            "grab_conversion": (0.80, 1.0),
            "chaingrab_length": (5.0, 999.0),
            "edgeguard_success": (0.75, 1.0),
        }
    )

    return benchmarks


def _create_falco_benchmarks() -> CharacterBenchmarks:
    """Create Falco-specific benchmarks.

    Falco requires:
    - Perfect L-cancels for pillar combos
    - High tech rate for pressure
    - High punish damage (pillar combos)
    - Laser integration
    """
    benchmarks = CharacterBenchmarks(character=Character.FALCO)

    benchmarks.beginner = TierRequirements(
        lcancel_rate=(0.0, 0.55),
        tech_rate=(0.0, 0.45),
        avg_punish_damage=(0.0, 25.0),
        openings_per_kill=(7.0, 999.0),
        character_specific={
            "pillar_success": (0.0, 0.20),
            "laser_frequency": (0.0, 0.10),
        }
    )

    benchmarks.intermediate = TierRequirements(
        lcancel_rate=(0.55, 0.80),
        tech_rate=(0.45, 0.65),
        avg_punish_damage=(25.0, 45.0),
        openings_per_kill=(4.5, 7.0),
        character_specific={
            "pillar_success": (0.20, 0.45),
            "laser_frequency": (0.10, 0.25),
            "shine_spike_rate": (0.0, 0.3),
        }
    )

    benchmarks.competitive = TierRequirements(
        lcancel_rate=(0.80, 0.92),
        tech_rate=(0.65, 0.82),
        avg_punish_damage=(45.0, 70.0),
        openings_per_kill=(3.0, 4.5),
        character_specific={
            "pillar_success": (0.45, 0.65),
            "laser_frequency": (0.25, 0.40),
            "shine_spike_rate": (0.3, 0.5),
        }
    )

    benchmarks.high_level = TierRequirements(
        lcancel_rate=(0.92, 0.98),
        tech_rate=(0.82, 0.92),
        avg_punish_damage=(70.0, 95.0),
        openings_per_kill=(2.0, 3.0),
        character_specific={
            "pillar_success": (0.65, 0.80),
            "laser_frequency": (0.40, 0.55),
            "shine_spike_rate": (0.5, 0.7),
        }
    )

    benchmarks.top_level = TierRequirements(
        lcancel_rate=(0.98, 1.0),
        tech_rate=(0.92, 1.0),
        avg_punish_damage=(95.0, 140.0),
        openings_per_kill=(1.5, 2.0),
        character_specific={
            "pillar_success": (0.80, 1.0),
            "laser_frequency": (0.55, 1.0),
            "shine_spike_rate": (0.7, 1.0),
        }
    )

    return benchmarks


def _create_sheik_benchmarks() -> CharacterBenchmarks:
    """Create Sheik-specific benchmarks.

    Sheik requires:
    - Solid L-cancels for tilts/aerials
    - Good tech rate
    - Lower avg punish damage (tech chases)
    - Very tight openings per kill
    """
    benchmarks = CharacterBenchmarks(character=Character.SHEIK)

    benchmarks.beginner = TierRequirements(
        lcancel_rate=(0.0, 0.50),
        tech_rate=(0.0, 0.40),
        avg_punish_damage=(0.0, 18.0),
        openings_per_kill=(10.0, 999.0),
        character_specific={
            "tech_chase_success": (0.0, 0.25),
            "needle_usage": (0.0, 0.15),
        }
    )

    benchmarks.intermediate = TierRequirements(
        lcancel_rate=(0.50, 0.72),
        tech_rate=(0.40, 0.58),
        avg_punish_damage=(18.0, 30.0),
        openings_per_kill=(6.0, 10.0),
        character_specific={
            "tech_chase_success": (0.25, 0.45),
            "needle_usage": (0.15, 0.30),
            "dthrow_techchase": (0.2, 0.45),
        }
    )

    benchmarks.competitive = TierRequirements(
        lcancel_rate=(0.72, 0.88),
        tech_rate=(0.58, 0.75),
        avg_punish_damage=(30.0, 45.0),
        openings_per_kill=(4.0, 6.0),
        character_specific={
            "tech_chase_success": (0.45, 0.65),
            "needle_usage": (0.30, 0.45),
            "dthrow_techchase": (0.45, 0.65),
        }
    )

    benchmarks.high_level = TierRequirements(
        lcancel_rate=(0.88, 0.95),
        tech_rate=(0.75, 0.87),
        avg_punish_damage=(45.0, 60.0),
        openings_per_kill=(3.0, 4.0),
        character_specific={
            "tech_chase_success": (0.65, 0.80),
            "needle_usage": (0.45, 0.60),
            "dthrow_techchase": (0.65, 0.80),
        }
    )

    benchmarks.top_level = TierRequirements(
        lcancel_rate=(0.95, 1.0),
        tech_rate=(0.87, 1.0),
        avg_punish_damage=(60.0, 80.0),
        openings_per_kill=(2.0, 3.0),
        character_specific={
            "tech_chase_success": (0.80, 1.0),
            "needle_usage": (0.60, 1.0),
            "dthrow_techchase": (0.80, 1.0),
        }
    )

    return benchmarks


def _create_jigglypuff_benchmarks() -> CharacterBenchmarks:
    """Create Jigglypuff-specific benchmarks.

    Jigglypuff requires:
    - Moderate L-cancel rate (fewer aerials land)
    - Lower tech rate (floaty)
    - Focus on aerial spacing
    - Rest conversion rate
    """
    benchmarks = CharacterBenchmarks(character=Character.JIGGLYPUFF)

    # Puff has different requirements due to playstyle
    benchmarks.beginner = TierRequirements(
        lcancel_rate=(0.0, 0.40),  # Lower bar
        tech_rate=(0.0, 0.30),    # Lower bar
        avg_punish_damage=(0.0, 15.0),
        openings_per_kill=(10.0, 999.0),
        character_specific={
            "rest_hit_rate": (0.0, 0.10),
            "edgeguard_success": (0.0, 0.25),
        }
    )

    benchmarks.intermediate = TierRequirements(
        lcancel_rate=(0.40, 0.65),
        tech_rate=(0.30, 0.50),
        avg_punish_damage=(15.0, 28.0),
        openings_per_kill=(6.0, 10.0),
        character_specific={
            "rest_hit_rate": (0.10, 0.30),
            "edgeguard_success": (0.25, 0.45),
            "bair_walls": (0.0, 0.25),
        }
    )

    benchmarks.competitive = TierRequirements(
        lcancel_rate=(0.65, 0.82),
        tech_rate=(0.50, 0.68),
        avg_punish_damage=(28.0, 45.0),
        openings_per_kill=(4.0, 6.0),
        character_specific={
            "rest_hit_rate": (0.30, 0.50),
            "edgeguard_success": (0.45, 0.65),
            "bair_walls": (0.25, 0.45),
        }
    )

    benchmarks.high_level = TierRequirements(
        lcancel_rate=(0.82, 0.92),
        tech_rate=(0.68, 0.82),
        avg_punish_damage=(45.0, 65.0),
        openings_per_kill=(2.5, 4.0),
        character_specific={
            "rest_hit_rate": (0.50, 0.70),
            "edgeguard_success": (0.65, 0.80),
            "bair_walls": (0.45, 0.65),
        }
    )

    benchmarks.top_level = TierRequirements(
        lcancel_rate=(0.92, 1.0),
        tech_rate=(0.82, 1.0),
        avg_punish_damage=(65.0, 100.0),
        openings_per_kill=(1.5, 2.5),
        character_specific={
            "rest_hit_rate": (0.70, 1.0),
            "edgeguard_success": (0.80, 1.0),
            "bair_walls": (0.65, 1.0),
        }
    )

    return benchmarks


# =============================================================================
# Benchmark Registry
# =============================================================================

# Pre-build character benchmarks
_CHARACTER_BENCHMARKS: dict[Character, CharacterBenchmarks] = {
    Character.FOX: _create_fox_benchmarks(),
    Character.MARTH: _create_marth_benchmarks(),
    Character.FALCO: _create_falco_benchmarks(),
    Character.SHEIK: _create_sheik_benchmarks(),
    Character.JIGGLYPUFF: _create_jigglypuff_benchmarks(),
}


def get_benchmarks(character: Character) -> CharacterBenchmarks:
    """Get benchmarks for a character.

    Args:
        character: Character to get benchmarks for

    Returns:
        Character-specific benchmarks, or universal if not defined
    """
    if character in _CHARACTER_BENCHMARKS:
        return _CHARACTER_BENCHMARKS[character]

    # Return universal benchmarks wrapped in CharacterBenchmarks
    benchmarks = CharacterBenchmarks(character=character)
    benchmarks.beginner = UNIVERSAL_TIERS[SkillTier.BEGINNER]
    benchmarks.intermediate = UNIVERSAL_TIERS[SkillTier.INTERMEDIATE]
    benchmarks.competitive = UNIVERSAL_TIERS[SkillTier.COMPETITIVE]
    benchmarks.high_level = UNIVERSAL_TIERS[SkillTier.HIGH_LEVEL]
    benchmarks.top_level = UNIVERSAL_TIERS[SkillTier.TOP_LEVEL]
    return benchmarks


def classify_skill_tier(
    snapshot: SkillSnapshot,
) -> tuple[SkillTier, list[str]]:
    """Classify player's skill tier and identify blockers.

    Args:
        snapshot: Current skill metrics

    Returns:
        (Skill tier, list of things blocking next tier)
    """
    benchmarks = get_benchmarks(snapshot.character) if snapshot.character else None

    # Check from highest tier down
    tier_order = [
        SkillTier.TOP_LEVEL,
        SkillTier.HIGH_LEVEL,
        SkillTier.COMPETITIVE,
        SkillTier.INTERMEDIATE,
        SkillTier.BEGINNER,
    ]

    for tier in tier_order:
        if benchmarks:
            requirements = benchmarks.get_tier_requirements(tier)
        else:
            requirements = UNIVERSAL_TIERS[tier]

        if _meets_requirements(snapshot, requirements):
            # Find blockers for next tier
            blockers = []
            tier_idx = tier_order.index(tier)
            if tier_idx > 0:
                next_tier = tier_order[tier_idx - 1]
                if benchmarks:
                    next_reqs = benchmarks.get_tier_requirements(next_tier)
                else:
                    next_reqs = UNIVERSAL_TIERS[next_tier]
                blockers = _find_blockers(snapshot, next_reqs)

            return tier, blockers

    return SkillTier.BEGINNER, []


def _meets_requirements(snapshot: SkillSnapshot, reqs: TierRequirements) -> bool:
    """Check if snapshot meets tier requirements."""
    # Check core metrics
    if not (reqs.lcancel_rate[0] <= snapshot.lcancel_rate <= reqs.lcancel_rate[1]):
        return False
    if not (reqs.tech_rate[0] <= snapshot.tech_rate <= reqs.tech_rate[1]):
        return False
    if not (reqs.avg_punish_damage[0] <= snapshot.avg_punish_damage <= reqs.avg_punish_damage[1]):
        return False

    # Openings per kill (lower is better, so check max)
    if snapshot.openings_per_kill > reqs.openings_per_kill[1]:
        return False

    return True


def _find_blockers(snapshot: SkillSnapshot, reqs: TierRequirements) -> list[str]:
    """Find what metrics are blocking advancement to a tier."""
    blockers = []

    if snapshot.lcancel_rate < reqs.lcancel_rate[0]:
        diff = reqs.lcancel_rate[0] - snapshot.lcancel_rate
        blockers.append(f"L-cancel rate: need {reqs.lcancel_rate[0]:.0%}, have {snapshot.lcancel_rate:.0%} (+{diff:.0%} needed)")

    if snapshot.tech_rate < reqs.tech_rate[0]:
        diff = reqs.tech_rate[0] - snapshot.tech_rate
        blockers.append(f"Tech rate: need {reqs.tech_rate[0]:.0%}, have {snapshot.tech_rate:.0%} (+{diff:.0%} needed)")

    if snapshot.avg_punish_damage < reqs.avg_punish_damage[0]:
        diff = reqs.avg_punish_damage[0] - snapshot.avg_punish_damage
        blockers.append(f"Avg punish: need {reqs.avg_punish_damage[0]:.0f}%, have {snapshot.avg_punish_damage:.0f}% (+{diff:.0f}% needed)")

    if snapshot.openings_per_kill > reqs.openings_per_kill[1]:
        blockers.append(f"Openings/kill: need ≤{reqs.openings_per_kill[1]:.1f}, have {snapshot.openings_per_kill:.1f}")

    if snapshot.neutral_win_rate < reqs.neutral_win_rate[0]:
        blockers.append(f"Neutral win rate: need {reqs.neutral_win_rate[0]:.0%}, have {snapshot.neutral_win_rate:.0%}")

    if snapshot.adaptation_score < reqs.adaptation_score[0]:
        blockers.append(f"Adaptation: need {reqs.adaptation_score[0]:.0%}, have {snapshot.adaptation_score:.0%}")

    # Check character-specific metrics if available
    for metric, (min_val, max_val) in reqs.character_specific.items():
        if metric in snapshot.character_metrics:
            val = snapshot.character_metrics[metric]
            if val < min_val:
                blockers.append(f"{metric.replace('_', ' ').title()}: need {min_val:.0%}, have {val:.0%}")

    return blockers


def create_skill_snapshot(
    character: Optional[Character],
    lcancel_rate: float,
    tech_rate: float,
    avg_punish_damage: float,
    openings_per_kill: float,
    neutral_win_rate: float = 0.5,
    adaptation_score: float = 0.5,
    character_metrics: Optional[dict[str, float]] = None,
    games_analyzed: int = 0,
) -> SkillSnapshot:
    """Create a skill snapshot and classify tier.

    Args:
        character: Character played
        lcancel_rate: L-cancel success rate
        tech_rate: Tech success rate
        avg_punish_damage: Average damage per opening
        openings_per_kill: Average openings to take a stock
        neutral_win_rate: Neutral exchange win rate
        adaptation_score: Adaptation ability score
        character_metrics: Character-specific metrics
        games_analyzed: Number of games in this sample

    Returns:
        Complete SkillSnapshot with tier classification
    """
    from datetime import datetime
    from uuid import uuid4

    snapshot = SkillSnapshot(
        snapshot_id=str(uuid4())[:8],
        date=datetime.now(),
        character=character,
        lcancel_rate=lcancel_rate,
        tech_rate=tech_rate,
        avg_punish_damage=avg_punish_damage,
        openings_per_kill=openings_per_kill,
        neutral_win_rate=neutral_win_rate,
        adaptation_score=adaptation_score,
        character_metrics=character_metrics or {},
        games_analyzed=games_analyzed,
    )

    # Classify tier
    tier, blockers = classify_skill_tier(snapshot)
    snapshot.tier = tier
    snapshot.tier_blockers = blockers

    return snapshot
