"""Character attributes for Melee physics calculations.

Data extracted from iKneeData charAttributes.js and libmelee.

Weight affects knockback scaling.
Gravity and terminal velocity affect trajectory simulation.
"""

from dataclasses import dataclass
from typing import Optional

from mra.calculator.models import Character


@dataclass(frozen=True)
class CharacterAttributes:
    """Physics attributes for a character."""
    weight: int  # NTSC weight
    weight_pal: Optional[int]  # PAL weight (if different)
    gravity: float
    terminal_velocity: float
    air_drift_accel: float
    air_drift_max: float
    double_jump_height: float
    air_friction: float
    traction: float

    def get_weight(self, pal: bool = False) -> int:
        """Get weight for NTSC or PAL version."""
        if pal and self.weight_pal is not None:
            return self.weight_pal
        return self.weight


# NTSC weights for quick lookup
NTSC_WEIGHTS: dict[Character, int] = {
    Character.BOWSER: 117,
    Character.DONKEY_KONG: 114,
    Character.SAMUS: 110,
    Character.GANONDORF: 109,
    Character.YOSHI: 108,
    Character.CAPTAIN_FALCON: 104,
    Character.LINK: 104,
    Character.DR_MARIO: 100,
    Character.LUIGI: 100,
    Character.MARIO: 100,
    Character.NESS: 94,
    Character.PEACH: 90,
    Character.SHEIK: 90,
    Character.ZELDA: 90,
    Character.ICE_CLIMBERS: 88,
    Character.POPO: 88,
    Character.NANA: 88,
    Character.MARTH: 87,
    Character.MEWTWO: 85,
    Character.ROY: 85,
    Character.YOUNG_LINK: 85,
    Character.FALCO: 80,
    Character.PIKACHU: 80,
    Character.FOX: 75,
    Character.KIRBY: 70,
    Character.JIGGLYPUFF: 60,
    Character.MR_GAME_AND_WATCH: 60,
    Character.PICHU: 55,
}

# Full character attributes
CHARACTER_ATTRIBUTES: dict[Character, CharacterAttributes] = {
    Character.BOWSER: CharacterAttributes(
        weight=117, weight_pal=118,
        gravity=0.13, terminal_velocity=1.9,
        air_drift_accel=0.05, air_drift_max=0.8,
        double_jump_height=2.8, air_friction=0.01, traction=0.06,
    ),
    Character.DONKEY_KONG: CharacterAttributes(
        weight=114, weight_pal=None,
        gravity=0.1, terminal_velocity=2.4,
        air_drift_accel=0.04, air_drift_max=1.0,
        double_jump_height=2.457, air_friction=0.02, traction=0.08,
    ),
    Character.SAMUS: CharacterAttributes(
        weight=110, weight_pal=None,
        gravity=0.066, terminal_velocity=1.4,
        air_drift_accel=0.0325, air_drift_max=0.89,
        double_jump_height=1.89, air_friction=0.01, traction=0.06,
    ),
    Character.GANONDORF: CharacterAttributes(
        weight=109, weight_pal=None,
        gravity=0.13, terminal_velocity=2.0,
        air_drift_accel=0.06, air_drift_max=0.78,
        double_jump_height=2.47, air_friction=0.02, traction=0.07,
    ),
    Character.YOSHI: CharacterAttributes(
        weight=108, weight_pal=111,
        gravity=0.093, terminal_velocity=1.93,
        air_drift_accel=0.048, air_drift_max=1.2,
        double_jump_height=2.0,  # Variable in practice
        air_friction=0.013, traction=0.06,
    ),
    Character.CAPTAIN_FALCON: CharacterAttributes(
        weight=104, weight_pal=None,
        gravity=0.13, terminal_velocity=2.9,
        air_drift_accel=0.06, air_drift_max=1.12,
        double_jump_height=2.79, air_friction=0.01, traction=0.08,
    ),
    Character.LINK: CharacterAttributes(
        weight=104, weight_pal=None,
        gravity=0.11, terminal_velocity=2.13,
        air_drift_accel=0.06, air_drift_max=1.0,
        double_jump_height=2.2, air_friction=0.005, traction=0.10,
    ),
    Character.DR_MARIO: CharacterAttributes(
        weight=100, weight_pal=None,
        gravity=0.095, terminal_velocity=1.7,
        air_drift_accel=0.044, air_drift_max=0.9,
        double_jump_height=2.3, air_friction=0.016, traction=0.06,
    ),
    Character.LUIGI: CharacterAttributes(
        weight=100, weight_pal=None,
        gravity=0.069, terminal_velocity=1.6,
        air_drift_accel=0.04, air_drift_max=0.68,
        double_jump_height=2.16, air_friction=0.01, traction=0.025,
    ),
    Character.MARIO: CharacterAttributes(
        weight=100, weight_pal=98,
        gravity=0.095, terminal_velocity=1.7,
        air_drift_accel=0.045, air_drift_max=0.86,
        double_jump_height=2.3, air_friction=0.016, traction=0.06,
    ),
    Character.NESS: CharacterAttributes(
        weight=94, weight_pal=None,
        gravity=0.09, terminal_velocity=1.83,
        air_drift_accel=0.06, air_drift_max=0.93,
        double_jump_height=2.0,  # Variable
        air_friction=0.03, traction=0.06,
    ),
    Character.PEACH: CharacterAttributes(
        weight=90, weight_pal=None,
        gravity=0.08, terminal_velocity=1.5,
        air_drift_accel=0.07, air_drift_max=1.1,
        double_jump_height=2.0,  # Variable (float)
        air_friction=0.005, traction=0.10,
    ),
    Character.SHEIK: CharacterAttributes(
        weight=90, weight_pal=None,
        gravity=0.12, terminal_velocity=2.13,
        air_drift_accel=0.06, air_drift_max=0.8,
        double_jump_height=3.08, air_friction=0.04, traction=0.08,
    ),
    Character.ZELDA: CharacterAttributes(
        weight=90, weight_pal=None,
        gravity=0.073, terminal_velocity=1.4,
        air_drift_accel=0.048, air_drift_max=0.95,
        double_jump_height=1.806, air_friction=0.005, traction=0.10,
    ),
    Character.ICE_CLIMBERS: CharacterAttributes(
        weight=88, weight_pal=None,
        gravity=0.1, terminal_velocity=1.6,
        air_drift_accel=0.047, air_drift_max=0.7,
        double_jump_height=2.6, air_friction=0.02, traction=0.035,
    ),
    Character.POPO: CharacterAttributes(
        weight=88, weight_pal=None,
        gravity=0.1, terminal_velocity=1.6,
        air_drift_accel=0.047, air_drift_max=0.7,
        double_jump_height=2.6, air_friction=0.02, traction=0.035,
    ),
    Character.NANA: CharacterAttributes(
        weight=88, weight_pal=None,
        gravity=0.1, terminal_velocity=1.6,
        air_drift_accel=0.047, air_drift_max=0.7,
        double_jump_height=2.6, air_friction=0.02, traction=0.035,
    ),
    Character.MARTH: CharacterAttributes(
        weight=87, weight_pal=85,
        gravity=0.085, terminal_velocity=2.2,
        air_drift_accel=0.05, air_drift_max=0.9,
        double_jump_height=2.112, air_friction=0.005, traction=0.06,
    ),
    Character.MEWTWO: CharacterAttributes(
        weight=85, weight_pal=None,
        gravity=0.082, terminal_velocity=1.5,
        air_drift_accel=0.05, air_drift_max=1.2,
        double_jump_height=2.0,  # Variable (float/teleport)
        air_friction=0.016, traction=0.04,
    ),
    Character.ROY: CharacterAttributes(
        weight=85, weight_pal=None,
        gravity=0.114, terminal_velocity=2.4,
        air_drift_accel=0.05, air_drift_max=0.9,
        double_jump_height=2.288, air_friction=0.005, traction=0.06,
    ),
    Character.YOUNG_LINK: CharacterAttributes(
        weight=85, weight_pal=None,
        gravity=0.11, terminal_velocity=2.13,
        air_drift_accel=0.06, air_drift_max=1.0,
        double_jump_height=2.3056, air_friction=0.005, traction=0.08,
    ),
    Character.FALCO: CharacterAttributes(
        weight=80, weight_pal=None,
        gravity=0.17, terminal_velocity=3.1,
        air_drift_accel=0.07, air_drift_max=0.83,
        double_jump_height=3.854, air_friction=0.02, traction=0.08,
    ),
    Character.PIKACHU: CharacterAttributes(
        weight=80, weight_pal=None,
        gravity=0.11, terminal_velocity=1.9,
        air_drift_accel=0.05, air_drift_max=0.85,
        double_jump_height=2.6, air_friction=0.01, traction=0.09,
    ),
    Character.FOX: CharacterAttributes(
        weight=75, weight_pal=73,
        gravity=0.23, terminal_velocity=2.8,
        air_drift_accel=0.08, air_drift_max=0.83,
        double_jump_height=4.416, air_friction=0.02, traction=0.08,
    ),
    Character.KIRBY: CharacterAttributes(
        weight=70, weight_pal=74,
        gravity=0.08, terminal_velocity=1.6,
        air_drift_accel=0.06, air_drift_max=0.78,
        double_jump_height=2.0, air_friction=0.02, traction=0.08,
    ),
    Character.JIGGLYPUFF: CharacterAttributes(
        weight=60, weight_pal=None,
        gravity=0.064, terminal_velocity=1.3,
        air_drift_accel=0.28, air_drift_max=1.35,
        double_jump_height=1.65, air_friction=0.05, traction=0.09,
    ),
    Character.MR_GAME_AND_WATCH: CharacterAttributes(
        weight=60, weight_pal=None,
        gravity=0.095, terminal_velocity=1.7,
        air_drift_accel=0.05, air_drift_max=1.0,
        double_jump_height=2.23, air_friction=0.016, traction=0.06,
    ),
    Character.PICHU: CharacterAttributes(
        weight=55, weight_pal=None,
        gravity=0.11, terminal_velocity=1.9,
        air_drift_accel=0.05, air_drift_max=0.85,
        double_jump_height=2.6, air_friction=0.01, traction=0.10,
    ),
}


def get_character_weight(character: Character, pal: bool = False) -> int:
    """Get character weight.

    Args:
        character: The character
        pal: Whether to use PAL version weights

    Returns:
        Weight value
    """
    if character in CHARACTER_ATTRIBUTES:
        return CHARACTER_ATTRIBUTES[character].get_weight(pal)
    # Fallback to NTSC weights dict
    return NTSC_WEIGHTS.get(character, 100)


def get_character_attributes(character: Character) -> CharacterAttributes:
    """Get full character attributes.

    Args:
        character: The character

    Returns:
        CharacterAttributes for physics simulation

    Raises:
        KeyError: If character not found
    """
    if character not in CHARACTER_ATTRIBUTES:
        raise KeyError(f"Unknown character: {character}")
    return CHARACTER_ATTRIBUTES[character]
