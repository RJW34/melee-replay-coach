"""
CSS selectors and constants for iKneeData calculator.
Based on page discovery of https://ikneedata.com/calculator.html
"""

# =============================================================================
# CHARACTER SELECTION
# =============================================================================

# Map MRA character values to iKneeData 2-letter codes
CHARACTER_CODES = {
    "fox": "Fx",
    "falco": "Fc",
    "marth": "Ms",
    "sheik": "Sh",
    "puff": "Jp",
    "peach": "Pc",
    "ics": "Po",     # Popo (Ice Climbers leader)
    "falcon": "CF",
    "pika": "Pk",
    "samus": "Sm",
    "doc": "DM",
    "yoshi": "Ys",
    "luigi": "Lg",
    "ganon": "Gn",
    "mario": "Ma",
    "ylink": "YL",
    "dk": "DK",
    "link": "Lk",
    "gnw": "GW",
    "roy": "Ry",
    "mewtwo": "Mw",
    "zelda": "Zd",
    "ness": "Ns",
    "pichu": "Pi",
    "bowser": "Bw",
    "kirby": "Kb",
    "nana": "Na",
    "popo": "Po",
}

# Reverse mapping
CODE_TO_CHARACTER = {v: k for k, v in CHARACTER_CODES.items()}

# Character display names on the page
CHARACTER_DISPLAY_NAMES = {
    "fox": "Fox",
    "falco": "Falco",
    "marth": "Marth",
    "sheik": "Sheik",
    "puff": "Puff",
    "peach": "Peach",
    "ics": "ICs",
    "falcon": "Falcon",
    "pika": "Pika",
    "samus": "Samus",
    "doc": "Doc",
    "yoshi": "Yoshi",
    "luigi": "Luigi",
    "ganon": "Ganon",
    "mario": "Mario",
    "ylink": "Y.Link",
    "dk": "DK",
    "link": "Link",
    "gnw": "MrG&W",
    "roy": "Roy",
    "mewtwo": "Mewtwo",
    "zelda": "Zelda",
    "ness": "Ness",
    "pichu": "Pichu",
    "bowser": "Bowser",
    "kirby": "Kirby",
    "nana": "Nana",
    "popo": "Popo",
}

# Attacker panel
ATTACKER_SCROLL = "#attackscroll"
ATTACKER_TITLE = "#attackertitle"

# Selector template for character by ID
def character_selector(char_code: str) -> str:
    """Get CSS selector for a character element."""
    return f"#{char_code}"


# =============================================================================
# ATTACK/MOVE SELECTION
# =============================================================================

# Attack elements have class "attack {char_code}"
# e.g., <div id="usmash" class="attack Fx">usmash</div>

def attack_selector(attack_id: str) -> str:
    """Get CSS selector for an attack element by ID."""
    return f"#{attack_id}"


# Map MRA internal move names to iKneeData attack IDs
MOVE_TO_ATTACK_ID = {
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
ATTACK_ID_TO_MOVE = {v: k for k, v in MOVE_TO_ATTACK_ID.items()}

# Alternative move name mappings (aliases)
MOVE_ALIASES = {
    "dthrow": "down_throw",
    "uthrow": "up_throw",
    "bthrow": "back_throw",
    "fthrow": "forward_throw",
    "dair": "down_air",
    "uair": "up_air",
    "bair": "back_air",
    "fair": "forward_air",
    "nair": "neutral_air",
    "dsmash": "down_smash",
    "usmash": "up_smash",
    "fsmash": "forward_smash",
    "dtilt": "down_tilt",
    "utilt": "up_tilt",
    "ftilt": "forward_tilt",
    "dash": "dash_attack",
    "side_b": "side_special",
    "neutral_b": "neutral_special",
    "down_b": "down_special",
    "up_b": "up_special",
}


def get_attack_id(move_name: str) -> str:
    """Convert MRA move name to iKneeData attack ID."""
    # Check direct mapping first
    if move_name in MOVE_TO_ATTACK_ID:
        return MOVE_TO_ATTACK_ID[move_name]

    # Check if it's already an attack ID
    if move_name in ATTACK_ID_TO_MOVE:
        return move_name

    # Check aliases
    normalized = move_name.lower().replace(" ", "_").replace("-", "_")
    if normalized in MOVE_ALIASES:
        return MOVE_TO_ATTACK_ID.get(MOVE_ALIASES[normalized], normalized)

    if normalized in MOVE_TO_ATTACK_ID:
        return MOVE_TO_ATTACK_ID[normalized]

    # Return as-is (might be a character-specific attack ID)
    return move_name


# =============================================================================
# PERCENT INPUT
# =============================================================================

PERCENT_INPUT = "#percentNumberEdit"
PERCENT_PLUS = "#percentPlus"
PERCENT_MINUS = "#percentMinus"
PERCENT_CONTAINER = "#percent"


# =============================================================================
# STAGE SELECTION
# =============================================================================

# Stage selectors use format: #{stage_code}stageselect
STAGE_CODES = {
    "bf": "bf",      # Battlefield
    "fd": "fd",      # Final Destination
    "ys": "ys",      # Yoshi's Story
    "fod": "fo",     # Fountain of Dreams (uses "fo" not "fod")
    "dl": "dl",      # Dreamland
    "ps": "ps",      # Pokemon Stadium
}


def stage_selector(stage: str) -> str:
    """Get CSS selector for a stage button."""
    code = STAGE_CODES.get(stage, stage)
    return f"#{code}stageselect"


# Blastzone text elements
BLASTZONE_TOP = "#bzTopText"
BLASTZONE_BOTTOM = "#bzBottomText"
BLASTZONE_LEFT = "#bzLeftText"
BLASTZONE_RIGHT = "#bzRightText"


# =============================================================================
# DI CONTROLS
# =============================================================================

# Trajectory DI controls
TDI_BOX = "#tdiBox"
TDI_CIRCLE = "#tdiCircle"
TDI_ANGLE = "#tdiDiAngle"         # Displays current DI angle
TDI_STRENGTH = "#tdiOffsetPercent"  # Displays DI strength percentage
TDI_X_INPUT = "#tdiXInput"
TDI_Y_INPUT = "#tdiYInput"
TDI_SVG_POINTER = "#tdiSvgPointer"  # The draggable DI pointer

# DI control buttons
TDI_CLOCKWISE = "#tdiClock"
TDI_CENTER = "#tdiCentre"
TDI_ANTICLOCKWISE = "#tdiAnti"


# =============================================================================
# RESULT DISPLAY
# =============================================================================

# Damage output
DAMAGE_DISPLAY = "#newDamageEdit"

# Victim info
VICTIM_CHAR_NAME = "#victimcharname"
VICTIM_CHAR = "#victim-char"

# Trajectory visualization
TRAJECTORY_SVG = "#trajectory"
TRAJECTORY_LINE = "#trajLine1"
TRAJECTORY_START = "#start1"
TRAJECTORY_CANVAS = "#trajCanvas"

# Kill indicators
KNOCKDOWN_BOX = "#knockdownBox"  # Visible when knockdown occurs
GROUNDED_BOX = "#groundedBox"    # Visible when grounded

# Mouse position (for reading trajectory endpoints)
MOUSE_POS_X = "#mPosX"
MOUSE_POS_Y = "#mPosY"


# =============================================================================
# TOGGLE SWITCHES
# =============================================================================

# Each toggle has a visual container and a real button
# Pattern: #{prefix}RealButton clicks, #{prefix}Switch shows state

CROUCH_CANCEL_BUTTON = "#cRealButton"
CROUCH_CANCEL_SWITCH = "#cSwitch"

V_CANCEL_BUTTON = "#vcRealButton"
V_CANCEL_SWITCH = "#vcSwitch"

METEOR_CANCEL_BUTTON = "#mcRealButton"
METEOR_CANCEL_SWITCH = "#mcSwitch"

CROUCHING_BUTTON = "#cRealButton"
CROUCHING_SWITCH = "#cSwitch"


# =============================================================================
# SMASH CHARGE
# =============================================================================

CHARGE_FRAMES_INPUT = "#chargingNumberEdit"
CHARGE_PLUS = "#chargingPlus"
CHARGE_MINUS = "#chargingMinus"


# =============================================================================
# STALE QUEUE
# =============================================================================

# Stale move queue buttons (1-9)
def stale_queue_button(position: int) -> str:
    """Get selector for stale queue position button (1-9)."""
    return f"#staleQ{position}"


# =============================================================================
# MAIN CONTAINERS
# =============================================================================

MAIN_CONTAINER = "#main"
LEFT_CONTROLS = "#lcontrols"
MIDDLE_CONTROLS = "#middlecontrols"
RIGHT_CONTROLS = "#rcontrols"
DISPLAY = "#display"
