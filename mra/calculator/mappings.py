"""Move name mappings between MRA internal format and iKneeData display names.

This module provides bidirectional translation between MRA's internal move names
and the iKneeData calculator's attack IDs.
"""
from typing import Dict

from .page_selectors import (
    ATTACK_ID_TO_MOVE,
    get_attack_id,
)


# Universal move mappings (character-independent)
# These work for all characters' basic moves
UNIVERSAL_MOVE_MAP: Dict[str, str] = {
    # Throws
    "down_throw": "dthrow",
    "up_throw": "uthrow",
    "back_throw": "bthrow",
    "forward_throw": "fthrow",
    "pummel": "pummel",

    # Get-up attacks
    "edge_attack": "edge",
    "floor_attack": "floor",

    # Aerials
    "down_air": "dair",
    "up_air": "uair",
    "back_air": "bair",
    "forward_air": "fair",
    "neutral_air": "nair",

    # Smashes
    "down_smash": "dsmash",
    "up_smash": "usmash",
    "forward_smash": "fsmash",

    # Tilts
    "down_tilt": "dtilt",
    "up_tilt": "utilt",
    "forward_tilt": "ftilt",

    # Other grounded
    "dash_attack": "dash",
    "jab": "jab",

    # Specials
    "side_special": "sideSpecial",
    "neutral_special": "neutralSpecial",
    "down_special": "downSpecial",
    "up_special": "upSpecial",
}

# Reverse mapping
UNIVERSAL_REVERSE_MAP: Dict[str, str] = {v: k for k, v in UNIVERSAL_MOVE_MAP.items()}


# Character-specific move mappings (for moves with unique names)
# Map: character -> {mra_name -> ikneedata_attack_id}
MOVE_TO_DISPLAY: Dict[str, Dict[str, str]] = {
    "fox": {
        "shine": "downSpecial",
        "laser": "neutralSpecial",
        "firefox": "upSpecial",
        "phantasm": "sideSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "falco": {
        "shine": "downSpecial",
        "laser": "neutralSpecial",
        "firebird": "upSpecial",
        "phantasm": "sideSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "marth": {
        "dancing_blade": "sideSpecial",
        "counter": "downSpecial",
        "dolphin_slash": "upSpecial",
        "shield_breaker": "neutralSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "falcon": {
        "knee": "fair",
        "falcon_punch": "neutralSpecial",
        "raptor_boost": "sideSpecial",
        "falcon_dive": "upSpecial",
        "falcon_kick": "downSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "puff": {
        "rest": "downSpecial",
        "pound": "sideSpecial",
        "sing": "upSpecial",
        "rollout": "neutralSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "sheik": {
        "needles": "neutralSpecial",
        "chain": "sideSpecial",
        "vanish": "upSpecial",
        "transform": "downSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
    "peach": {
        "toad": "neutralSpecial",
        "peach_bomber": "sideSpecial",
        "parasol": "upSpecial",
        "turnip": "downSpecial",
        **UNIVERSAL_MOVE_MAP,
    },
}

# Reverse map: character -> {ikneedata_attack_id -> mra_name}
DISPLAY_TO_MOVE: Dict[str, Dict[str, str]] = {
    char: {v: k for k, v in moves.items()}
    for char, moves in MOVE_TO_DISPLAY.items()
}


def to_display_name(character: str, move: str) -> str:
    """Convert MRA move name to iKneeData attack ID.

    Args:
        character: Character identifier (e.g., 'fox', 'marth')
        move: MRA internal move name (e.g., 'up_smash', 'shine')

    Returns:
        iKneeData attack ID (e.g., 'usmash', 'downSpecial')
    """
    char_lower = character.lower()

    # Check character-specific mapping first
    if char_lower in MOVE_TO_DISPLAY:
        char_map = MOVE_TO_DISPLAY[char_lower]
        if move in char_map:
            return char_map[move]

    # Fall back to universal mapping
    if move in UNIVERSAL_MOVE_MAP:
        return UNIVERSAL_MOVE_MAP[move]

    # Use page_selectors get_attack_id as final fallback
    return get_attack_id(move)


def from_display_name(character: str, display_name: str) -> str:
    """Convert iKneeData attack ID to MRA move name.

    Args:
        character: Character identifier (e.g., 'fox', 'marth')
        display_name: iKneeData attack ID (e.g., 'usmash', 'downSpecial')

    Returns:
        MRA internal move name (e.g., 'up_smash', 'down_special')
    """
    char_lower = character.lower()

    # Check character-specific mapping first
    if char_lower in DISPLAY_TO_MOVE:
        char_map = DISPLAY_TO_MOVE[char_lower]
        if display_name in char_map:
            return char_map[display_name]

    # Fall back to universal reverse mapping
    if display_name in UNIVERSAL_REVERSE_MAP:
        return UNIVERSAL_REVERSE_MAP[display_name]

    # Fall back to ATTACK_ID_TO_MOVE from page_selectors
    if display_name in ATTACK_ID_TO_MOVE:
        return ATTACK_ID_TO_MOVE[display_name]

    # Default: convert to snake_case
    return display_name.lower().replace(" ", "_")
