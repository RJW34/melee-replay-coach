"""Native Melee physics simulator.

Implements knockback, trajectory, and DI calculations without browser automation.
Based on formulas from iKneeData (schmooblidon) and community research.
"""

from .formulas import (
    calculate_knockback,
    calculate_hitstun,
    calculate_launch_velocity,
    apply_di_to_angle,
    simulate_trajectory,
    KnockbackParams,
    TrajectoryPoint,
)
from .character_data import (
    get_character_weight,
    get_character_attributes,
    CharacterAttributes,
    NTSC_WEIGHTS,
)
from .move_data import (
    get_hitbox_data,
    HitboxData,
)

__all__ = [
    # Formulas
    "calculate_knockback",
    "calculate_hitstun",
    "calculate_launch_velocity",
    "apply_di_to_angle",
    "simulate_trajectory",
    "KnockbackParams",
    "TrajectoryPoint",
    # Character data
    "get_character_weight",
    "get_character_attributes",
    "CharacterAttributes",
    "NTSC_WEIGHTS",
    # Move data
    "get_hitbox_data",
    "HitboxData",
]
