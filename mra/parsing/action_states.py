"""Melee action state constants and categorization.

Action states are the internal game states that describe what a character
is currently doing. These IDs are used by the game engine and exposed in
Slippi replay data.

Sources:
- https://github.com/project-slippi/slippi-wiki/blob/master/SPEC.md
- libmelee documentation
"""

from enum import IntEnum
from typing import Set


class ActionState(IntEnum):
    """Melee action state IDs.

    This is not exhaustive - only states relevant for analysis are included.
    States are grouped by category in comments.
    """

    # === DEAD / RESPAWN ===
    DEAD_DOWN = 0
    DEAD_LEFT = 1
    DEAD_RIGHT = 2
    DEAD_UP = 3
    DEAD_UP_STAR = 4
    DEAD_UP_STAR_ICE = 5
    DEAD_UP_FALL = 6
    DEAD_UP_FALL_HIT_CAMERA = 7
    DEAD_UP_FALL_HIT_CAMERA_FLAT = 8
    DEAD_UP_FALL_ICE = 9
    DEAD_UP_FALL_HIT_CAMERA_ICE = 10

    # === RESPAWN ===
    REBIRTH = 11
    REBIRTH_WAIT = 12

    # === WAIT / IDLE ===
    WAIT = 14

    # === WALK ===
    WALK_SLOW = 15
    WALK_MIDDLE = 16
    WALK_FAST = 17

    # === TURN ===
    TURN = 18
    TURN_RUN = 19

    # === DASH / RUN ===
    DASH = 20
    RUN = 21
    RUN_DIRECT = 22
    RUN_BRAKE = 23

    # === JUMPSQUAT / JUMP ===
    KNEE_BEND = 24  # Jumpsquat
    JUMP_F = 25
    JUMP_B = 26
    JUMP_AERIAL_F = 27
    JUMP_AERIAL_B = 28

    # === FALL ===
    FALL = 29
    FALL_F = 30
    FALL_B = 31
    FALL_AERIAL = 32
    FALL_AERIAL_F = 33
    FALL_AERIAL_B = 34
    FALL_SPECIAL = 35
    FALL_SPECIAL_F = 36
    FALL_SPECIAL_B = 37

    # === SQUAT / CROUCH ===
    SQUAT = 38
    SQUAT_WAIT = 39
    SQUAT_RV = 40

    # === LAND ===
    LANDING = 41
    LANDING_FALL_SPECIAL = 42

    # === ATTACK - JAB ===
    ATTACK_11 = 43  # Jab 1
    ATTACK_12 = 44  # Jab 2
    ATTACK_13 = 45  # Jab 3
    ATTACK_100_START = 46
    ATTACK_100_LOOP = 47
    ATTACK_100_END = 48

    # === ATTACK - DASH ATTACK ===
    ATTACK_DASH = 49

    # === ATTACK - TILTS ===
    ATTACK_S3_HI = 50  # Ftilt angled up
    ATTACK_S3_HI_S = 51
    ATTACK_S3_S = 52  # Ftilt
    ATTACK_S3_LW_S = 53
    ATTACK_S3_LW = 54  # Ftilt angled down
    ATTACK_HI3 = 55  # Utilt
    ATTACK_LW3 = 56  # Dtilt

    # === ATTACK - SMASHES ===
    ATTACK_S4_HI = 57  # Fsmash angled up
    ATTACK_S4_HI_S = 58
    ATTACK_S4_S = 59  # Fsmash
    ATTACK_S4_LW_S = 60
    ATTACK_S4_LW = 61  # Fsmash angled down
    ATTACK_HI4 = 62  # Usmash
    ATTACK_LW4 = 63  # Dsmash

    # === ATTACK - AERIALS ===
    ATTACK_AIR_N = 64  # Nair
    ATTACK_AIR_F = 65  # Fair
    ATTACK_AIR_B = 66  # Bair
    ATTACK_AIR_HI = 67  # Uair
    ATTACK_AIR_LW = 68  # Dair

    # === LANDING LAG ===
    LANDING_AIR_N = 69
    LANDING_AIR_F = 70
    LANDING_AIR_B = 71
    LANDING_AIR_HI = 72
    LANDING_AIR_LW = 73

    # === DAMAGE / HITSTUN ===
    DAMAGE_HI_1 = 74
    DAMAGE_HI_2 = 75
    DAMAGE_HI_3 = 76
    DAMAGE_N_1 = 77
    DAMAGE_N_2 = 78
    DAMAGE_N_3 = 79
    DAMAGE_LW_1 = 80
    DAMAGE_LW_2 = 81
    DAMAGE_LW_3 = 82
    DAMAGE_AIR_1 = 83
    DAMAGE_AIR_2 = 84
    DAMAGE_AIR_3 = 85
    DAMAGE_FLY_HI = 86
    DAMAGE_FLY_N = 87
    DAMAGE_FLY_LW = 88
    DAMAGE_FLY_TOP = 89
    DAMAGE_FLY_ROLL = 90

    # === TUMBLE / KNOCKDOWN ===
    DAMAGE_FALL = 91  # Tumble

    # === WALL/CEILING BOUNCE ===
    WALL_DAMAGE = 92
    CLIFF_DAMAGE = 93

    # === DOWNED STATES ===
    DOWN_BOUND_U = 94
    DOWN_WAIT_U = 95  # Lying face up
    DOWN_DAMAGE_U = 96
    DOWN_STAND_U = 97
    DOWN_ATTACK_U = 98
    DOWN_FOWARD_U = 99
    DOWN_BACK_U = 100
    DOWN_SPOT_U = 101  # Getup attack
    DOWN_BOUND_D = 102
    DOWN_WAIT_D = 103  # Lying face down
    DOWN_DAMAGE_D = 104
    DOWN_STAND_D = 105
    DOWN_ATTACK_D = 106
    DOWN_FOWARD_D = 107
    DOWN_BACK_D = 108
    DOWN_SPOT_D = 109

    # === TECH ===
    PASSIVE = 110  # Neutral tech
    PASSIVE_STAND_F = 111  # Tech roll forward
    PASSIVE_STAND_B = 112  # Tech roll backward
    PASSIVE_WALL = 113  # Wall tech
    PASSIVE_WALL_JUMP = 114  # Wall tech jump
    PASSIVE_CEIL = 115  # Ceiling tech

    # === SHIELD ===
    GUARD_ON = 178
    GUARD = 179  # Shielding
    GUARD_OFF = 180
    GUARD_SET_OFF = 181  # Shield poke?
    GUARD_DAMAGE = 182  # Shieldstun

    # === SHIELD BROKEN ===
    SHIELD_BREAK_FLY = 183
    SHIELD_BREAK_FALL = 184
    SHIELD_BREAK_DOWN_U = 185
    SHIELD_BREAK_DOWN_D = 186
    SHIELD_BREAK_STAND_U = 187
    SHIELD_BREAK_STAND_D = 188
    SHIELD_BREAK_TEETER = 189

    # === DODGE / ROLL ===
    ESCAPE_F = 190  # Roll forward
    ESCAPE_B = 191  # Roll backward
    ESCAPE = 192  # Spot dodge
    ESCAPE_AIR = 193  # Airdodge

    # === GRAB ===
    CATCH = 212  # Grab
    CATCH_PULL = 213
    CATCH_DASH = 214  # Dash grab
    CATCH_DASH_PULL = 215
    CATCH_WAIT = 216  # Holding opponent
    CATCH_ATTACK = 217  # Pummel
    CATCH_CUT = 218  # Grab release

    # === THROW ===
    THROW_F = 219  # Fthrow
    THROW_B = 220  # Bthrow
    THROW_HI = 221  # Uthrow
    THROW_LW = 222  # Dthrow

    # === GRABBED ===
    CAPTURE_PULLED_HI = 223
    CAPTURE_WAIT_HI = 224
    CAPTURE_DAMAGE_HI = 225
    CAPTURE_PULLED_LW = 226
    CAPTURE_WAIT_LW = 227
    CAPTURE_DAMAGE_LW = 228
    CAPTURE_CUT = 229  # Grab break
    CAPTURE_JUMP = 230

    # === LEDGE ===
    CLIFF_CATCH = 252  # Grabbing ledge
    CLIFF_WAIT = 253  # Hanging on ledge
    CLIFF_CLIMB_SLOW = 254  # Slow getup (>100%)
    CLIFF_CLIMB_QUICK = 255  # Fast getup
    CLIFF_ATTACK_SLOW = 256  # Ledge attack slow
    CLIFF_ATTACK_QUICK = 257  # Ledge attack fast
    CLIFF_ESCAPE_SLOW = 258  # Ledge roll slow
    CLIFF_ESCAPE_QUICK = 259  # Ledge roll fast
    CLIFF_JUMP_SLOW_1 = 260  # Ledge jump slow
    CLIFF_JUMP_SLOW_2 = 261
    CLIFF_JUMP_QUICK_1 = 262  # Ledge jump fast
    CLIFF_JUMP_QUICK_2 = 263

    # === SPECIAL FALL (after up-b, etc) ===
    # Covered by FALL_SPECIAL above

    # === ENTRY / STAGE ENTRY ===
    ENTRY = 322
    ENTRY_START = 323
    ENTRY_END = 324

    # === TECH MISSED ===
    PASSIVE_STAND_F_FAIL = 111  # Actually just tech roll, need different detection
    PASSIVE_STAND_B_FAIL = 112

    # Note: Missed tech goes to DOWN_BOUND_U/D -> DOWN_WAIT_U/D


# === ACTION STATE CATEGORIES ===
# These sets allow quick checking of state categories

DEAD_STATES: Set[int] = {
    ActionState.DEAD_DOWN,
    ActionState.DEAD_LEFT,
    ActionState.DEAD_RIGHT,
    ActionState.DEAD_UP,
    ActionState.DEAD_UP_STAR,
    ActionState.DEAD_UP_STAR_ICE,
    ActionState.DEAD_UP_FALL,
    ActionState.DEAD_UP_FALL_HIT_CAMERA,
    ActionState.DEAD_UP_FALL_HIT_CAMERA_FLAT,
    ActionState.DEAD_UP_FALL_ICE,
    ActionState.DEAD_UP_FALL_HIT_CAMERA_ICE,
}

RESPAWN_STATES: Set[int] = {
    ActionState.REBIRTH,
    ActionState.REBIRTH_WAIT,
}

WAIT_STATES: Set[int] = {
    ActionState.WAIT,
    ActionState.SQUAT_WAIT,
}

CROUCH_STATES: Set[int] = {
    ActionState.SQUAT,       # Entering crouch
    ActionState.SQUAT_WAIT,  # Crouching/waiting
    ActionState.SQUAT_RV,    # Crouch recovery
}

WALK_STATES: Set[int] = {
    ActionState.WALK_SLOW,
    ActionState.WALK_MIDDLE,
    ActionState.WALK_FAST,
}

DASH_RUN_STATES: Set[int] = {
    ActionState.DASH,
    ActionState.RUN,
    ActionState.RUN_DIRECT,
    ActionState.RUN_BRAKE,
    ActionState.TURN_RUN,
}

JUMPSQUAT_STATES: Set[int] = {
    ActionState.KNEE_BEND,
}

JUMP_STATES: Set[int] = {
    ActionState.JUMP_F,
    ActionState.JUMP_B,
    ActionState.JUMP_AERIAL_F,
    ActionState.JUMP_AERIAL_B,
}

FALL_STATES: Set[int] = {
    ActionState.FALL,
    ActionState.FALL_F,
    ActionState.FALL_B,
    ActionState.FALL_AERIAL,
    ActionState.FALL_AERIAL_F,
    ActionState.FALL_AERIAL_B,
    ActionState.FALL_SPECIAL,
    ActionState.FALL_SPECIAL_F,
    ActionState.FALL_SPECIAL_B,
}

AERIAL_ATTACK_STATES: Set[int] = {
    ActionState.ATTACK_AIR_N,
    ActionState.ATTACK_AIR_F,
    ActionState.ATTACK_AIR_B,
    ActionState.ATTACK_AIR_HI,
    ActionState.ATTACK_AIR_LW,
}

LANDING_LAG_STATES: Set[int] = {
    ActionState.LANDING_AIR_N,
    ActionState.LANDING_AIR_F,
    ActionState.LANDING_AIR_B,
    ActionState.LANDING_AIR_HI,
    ActionState.LANDING_AIR_LW,
}

NORMAL_LANDING_STATES: Set[int] = {
    ActionState.LANDING,
    ActionState.LANDING_FALL_SPECIAL,
}

ALL_LANDING_STATES: Set[int] = LANDING_LAG_STATES | NORMAL_LANDING_STATES

GROUNDED_ATTACK_STATES: Set[int] = {
    ActionState.ATTACK_11,
    ActionState.ATTACK_12,
    ActionState.ATTACK_13,
    ActionState.ATTACK_100_START,
    ActionState.ATTACK_100_LOOP,
    ActionState.ATTACK_100_END,
    ActionState.ATTACK_DASH,
    ActionState.ATTACK_S3_HI,
    ActionState.ATTACK_S3_HI_S,
    ActionState.ATTACK_S3_S,
    ActionState.ATTACK_S3_LW_S,
    ActionState.ATTACK_S3_LW,
    ActionState.ATTACK_HI3,
    ActionState.ATTACK_LW3,
    ActionState.ATTACK_S4_HI,
    ActionState.ATTACK_S4_HI_S,
    ActionState.ATTACK_S4_S,
    ActionState.ATTACK_S4_LW_S,
    ActionState.ATTACK_S4_LW,
    ActionState.ATTACK_HI4,
    ActionState.ATTACK_LW4,
}

ALL_ATTACK_STATES: Set[int] = GROUNDED_ATTACK_STATES | AERIAL_ATTACK_STATES

DAMAGE_STATES: Set[int] = {
    ActionState.DAMAGE_HI_1,
    ActionState.DAMAGE_HI_2,
    ActionState.DAMAGE_HI_3,
    ActionState.DAMAGE_N_1,
    ActionState.DAMAGE_N_2,
    ActionState.DAMAGE_N_3,
    ActionState.DAMAGE_LW_1,
    ActionState.DAMAGE_LW_2,
    ActionState.DAMAGE_LW_3,
    ActionState.DAMAGE_AIR_1,
    ActionState.DAMAGE_AIR_2,
    ActionState.DAMAGE_AIR_3,
    ActionState.DAMAGE_FLY_HI,
    ActionState.DAMAGE_FLY_N,
    ActionState.DAMAGE_FLY_LW,
    ActionState.DAMAGE_FLY_TOP,
    ActionState.DAMAGE_FLY_ROLL,
}

TUMBLE_STATES: Set[int] = {
    ActionState.DAMAGE_FALL,
}

HITSTUN_STATES: Set[int] = DAMAGE_STATES | TUMBLE_STATES

DOWN_STATES: Set[int] = {
    ActionState.DOWN_BOUND_U,
    ActionState.DOWN_WAIT_U,
    ActionState.DOWN_DAMAGE_U,
    ActionState.DOWN_STAND_U,
    ActionState.DOWN_ATTACK_U,
    ActionState.DOWN_FOWARD_U,
    ActionState.DOWN_BACK_U,
    ActionState.DOWN_SPOT_U,
    ActionState.DOWN_BOUND_D,
    ActionState.DOWN_WAIT_D,
    ActionState.DOWN_DAMAGE_D,
    ActionState.DOWN_STAND_D,
    ActionState.DOWN_ATTACK_D,
    ActionState.DOWN_FOWARD_D,
    ActionState.DOWN_BACK_D,
    ActionState.DOWN_SPOT_D,
}

TECH_STATES: Set[int] = {
    ActionState.PASSIVE,
    ActionState.PASSIVE_STAND_F,
    ActionState.PASSIVE_STAND_B,
    ActionState.PASSIVE_WALL,
    ActionState.PASSIVE_WALL_JUMP,
    ActionState.PASSIVE_CEIL,
}

MISSED_TECH_STATES: Set[int] = {
    ActionState.DOWN_BOUND_U,
    ActionState.DOWN_BOUND_D,
}

LYING_DOWN_STATES: Set[int] = {
    ActionState.DOWN_WAIT_U,
    ActionState.DOWN_WAIT_D,
}

SHIELD_STATES: Set[int] = {
    ActionState.GUARD_ON,
    ActionState.GUARD,
    ActionState.GUARD_OFF,
    ActionState.GUARD_SET_OFF,
    ActionState.GUARD_DAMAGE,
}

ROLL_STATES: Set[int] = {
    ActionState.ESCAPE_F,
    ActionState.ESCAPE_B,
}

SPOTDODGE_STATES: Set[int] = {
    ActionState.ESCAPE,
}

AIRDODGE_STATES: Set[int] = {
    ActionState.ESCAPE_AIR,
}

DODGE_STATES: Set[int] = ROLL_STATES | SPOTDODGE_STATES | AIRDODGE_STATES

GRAB_STATES: Set[int] = {
    ActionState.CATCH,
    ActionState.CATCH_PULL,
    ActionState.CATCH_DASH,
    ActionState.CATCH_DASH_PULL,
    ActionState.CATCH_WAIT,
    ActionState.CATCH_ATTACK,
    ActionState.CATCH_CUT,
}

THROW_STATES: Set[int] = {
    ActionState.THROW_F,
    ActionState.THROW_B,
    ActionState.THROW_HI,
    ActionState.THROW_LW,
}

GRABBED_STATES: Set[int] = {
    ActionState.CAPTURE_PULLED_HI,
    ActionState.CAPTURE_WAIT_HI,
    ActionState.CAPTURE_DAMAGE_HI,
    ActionState.CAPTURE_PULLED_LW,
    ActionState.CAPTURE_WAIT_LW,
    ActionState.CAPTURE_DAMAGE_LW,
    ActionState.CAPTURE_CUT,
    ActionState.CAPTURE_JUMP,
}

LEDGE_STATES: Set[int] = {
    ActionState.CLIFF_CATCH,
    ActionState.CLIFF_WAIT,
    ActionState.CLIFF_CLIMB_SLOW,
    ActionState.CLIFF_CLIMB_QUICK,
    ActionState.CLIFF_ATTACK_SLOW,
    ActionState.CLIFF_ATTACK_QUICK,
    ActionState.CLIFF_ESCAPE_SLOW,
    ActionState.CLIFF_ESCAPE_QUICK,
    ActionState.CLIFF_JUMP_SLOW_1,
    ActionState.CLIFF_JUMP_SLOW_2,
    ActionState.CLIFF_JUMP_QUICK_1,
    ActionState.CLIFF_JUMP_QUICK_2,
}

LEDGE_HANG_STATES: Set[int] = {
    ActionState.CLIFF_CATCH,
    ActionState.CLIFF_WAIT,
}

# States where a player can act
ACTIONABLE_STATES: Set[int] = (
    WAIT_STATES |
    WALK_STATES |
    DASH_RUN_STATES |
    {ActionState.SQUAT, ActionState.SQUAT_RV} |
    {ActionState.TURN} |
    FALL_STATES |
    {ActionState.LANDING}
)

# States where player is in the air
AIRBORNE_STATES: Set[int] = (
    JUMP_STATES |
    FALL_STATES |
    AERIAL_ATTACK_STATES |
    AIRDODGE_STATES |
    {ActionState.DAMAGE_AIR_1, ActionState.DAMAGE_AIR_2, ActionState.DAMAGE_AIR_3} |
    {ActionState.DAMAGE_FLY_HI, ActionState.DAMAGE_FLY_N, ActionState.DAMAGE_FLY_LW,
     ActionState.DAMAGE_FLY_TOP, ActionState.DAMAGE_FLY_ROLL} |
    {ActionState.DAMAGE_FALL}
)


# === UTILITY FUNCTIONS ===

def get_aerial_for_landing(landing_state: int) -> int | None:
    """Get the aerial attack state that corresponds to a landing lag state."""
    mapping = {
        ActionState.LANDING_AIR_N: ActionState.ATTACK_AIR_N,
        ActionState.LANDING_AIR_F: ActionState.ATTACK_AIR_F,
        ActionState.LANDING_AIR_B: ActionState.ATTACK_AIR_B,
        ActionState.LANDING_AIR_HI: ActionState.ATTACK_AIR_HI,
        ActionState.LANDING_AIR_LW: ActionState.ATTACK_AIR_LW,
    }
    return mapping.get(landing_state)


def get_aerial_name(state: int) -> str | None:
    """Get the name of an aerial from its state ID."""
    names = {
        ActionState.ATTACK_AIR_N: "nair",
        ActionState.ATTACK_AIR_F: "fair",
        ActionState.ATTACK_AIR_B: "bair",
        ActionState.ATTACK_AIR_HI: "uair",
        ActionState.ATTACK_AIR_LW: "dair",
    }
    return names.get(state)


def is_in_hitstun(state: int) -> bool:
    """Check if action state represents hitstun."""
    return state in HITSTUN_STATES


def is_actionable(state: int) -> bool:
    """Check if action state is actionable."""
    return state in ACTIONABLE_STATES


def is_attacking(state: int) -> bool:
    """Check if action state is an attack."""
    return state in ALL_ATTACK_STATES


def is_shielding(state: int) -> bool:
    """Check if action state is a shield state."""
    return state in SHIELD_STATES


def is_on_ledge(state: int) -> bool:
    """Check if action state is a ledge state."""
    return state in LEDGE_STATES


def is_grabbed(state: int) -> bool:
    """Check if action state is grabbed."""
    return state in GRABBED_STATES


def is_dead(state: int) -> bool:
    """Check if action state is dead."""
    return state in DEAD_STATES


def is_crouching(state: int) -> bool:
    """Check if action state is a crouch state."""
    return state in CROUCH_STATES
