"""Move hitbox data for Melee physics calculations.

Data sourced from FightCore (https://www.fightcore.gg/) and verified against
game data. Values are for NTSC v1.02 unless otherwise noted.

FightCore is the primary authoritative source for all hitbox data including:
- Damage values
- Launch angles
- Base Knockback (BKB)
- Knockback Growth (KBG)
- Set/Fixed Knockback values

Knockback formula reference:
- Standard: ((((damage * 10 + (damage * percent) / 20) * 200 / (weight + 100) + 18) * KBG / 100) + BKB) * 0.03
- Set knockback (WDSK): Uses fixed value regardless of percent

For moves with multiple hitboxes:
- Use get_strongest_hitbox() for kill calculations (returns highest knockback hitbox)
- Use get_hitbox_by_name() for specific hitbox (e.g., "tipper", "clean")
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

from mra.calculator.models import Character


class HitEffect(str, Enum):
    """Hit effect types."""
    NORMAL = "normal"
    SLASH = "slash"
    ELECTRIC = "electric"
    FLAME = "flame"
    COIN = "coin"
    ICE = "ice"
    SLEEP = "sleep"
    FLOWER = "flower"
    DARKNESS = "darkness"
    GRASS = "grass"
    WATER = "water"
    SCREW = "screw"


@dataclass(frozen=True)
class HitboxData:
    """Data for a single hitbox.

    Attributes:
        damage: Damage dealt by hitbox
        angle: Launch angle (361 = Sakurai angle, which varies by situation)
        knockback_growth: Knockback scaling (KBG/KS)
        base_knockback: Base knockback (BKB/BK)
        weight_knockback: Weight-dependent set knockback (WDSK), usually 0
        effect: Visual/audio effect type
        set_knockback: If non-None, uses fixed knockback (weight-independent)
        hitbox_id: Game's internal hitbox ID (0-3 typically)
        name: Human-readable name (e.g., "tipper", "clean", "sourspot")
    """
    damage: float
    angle: int  # 361 = Sakurai angle
    knockback_growth: int  # KBG/KS
    base_knockback: int  # BKB/BK
    weight_knockback: int = 0  # WDSK, usually 0
    effect: HitEffect = HitEffect.NORMAL
    set_knockback: Optional[int] = None  # For weight-independent set KB moves
    hitbox_id: int = 0  # Hitbox ID (0-3 typically)
    name: str = ""  # Hitbox name (e.g., "tipper", "sourspot")

    @property
    def is_set_knockback(self) -> bool:
        """Returns True if this hitbox uses set knockback (weight-independent)."""
        return self.set_knockback is not None or (
            self.knockback_growth == 0 and self.base_knockback > 0
        )


@dataclass
class MoveHitboxes:
    """Container for all hitboxes of a move.

    Many moves have multiple hitboxes with different properties:
    - Tipper vs sourspot (Marth)
    - Clean vs late hit (Falcon knee)
    - Different body parts (leg vs foot)
    """
    hitboxes: list[HitboxData] = field(default_factory=list)

    def get_strongest(self) -> HitboxData | None:
        """Get the hitbox with highest knockback potential for kill calculations."""
        if not self.hitboxes:
            return None
        # Prioritize by: set_knockback > (damage * KBG + BKB)
        return max(
            self.hitboxes,
            key=lambda h: (
                h.base_knockback * 10 if h.is_set_knockback
                else h.damage * h.knockback_growth + h.base_knockback
            )
        )

    def get_by_name(self, name: str) -> HitboxData | None:
        """Get hitbox by name (e.g., 'tipper', 'clean')."""
        name_lower = name.lower()
        for h in self.hitboxes:
            if h.name.lower() == name_lower:
                return h
        return None

    def get_by_id(self, hitbox_id: int) -> HitboxData | None:
        """Get hitbox by game's internal ID."""
        for h in self.hitboxes:
            if h.hitbox_id == hitbox_id:
                return h
        return None

    @property
    def primary(self) -> HitboxData | None:
        """Get the primary (first) hitbox."""
        return self.hitboxes[0] if self.hitboxes else None


# Move name aliases (user-friendly -> internal)
MOVE_ALIASES: dict[str, str] = {
    # Tilts
    "ftilt": "forward_tilt",
    "dtilt": "down_tilt",
    "utilt": "up_tilt",
    # Smashes
    "fsmash": "forward_smash",
    "dsmash": "down_smash",
    "usmash": "up_smash",
    # Aerials
    "nair": "neutral_air",
    "fair": "forward_air",
    "bair": "back_air",
    "uair": "up_air",
    "dair": "down_air",
    # Specials
    "neutral_b": "neutral_special",
    "side_b": "side_special",
    "up_b": "up_special",
    "down_b": "down_special",
    # Throws
    "fthrow": "forward_throw",
    "bthrow": "back_throw",
    "uthrow": "up_throw",
    "dthrow": "down_throw",
    # Common nicknames
    "knee": "forward_air",  # Falcon
    "shine": "down_special",  # Fox/Falco
    "rest": "down_special",  # Puff
    "stomp": "down_air",  # Falcon
    "upsmash": "up_smash",
    "downsmash": "down_smash",
    "forwardsmash": "forward_smash",
}


# =============================================================================
# Character Move Data - SmashWiki Verified (NTSC v1.02)
# =============================================================================
# Format: {Character: {move_name: HitboxData | MoveHitboxes}}
# - Single HitboxData: For moves where only strongest hitbox matters
# - MoveHitboxes: For moves with meaningfully different hitboxes (tipper, clean/late)

MOVE_DATA: dict[Character, dict[str, HitboxData | MoveHitboxes]] = {
    Character.FOX: {
        # Smashes (SmashWiki verified - NTSC)
        # BK=Base Knockback, KS=Knockback Scaling (Growth)
        "up_smash": MoveHitboxes([
            HitboxData(damage=18, angle=80, knockback_growth=112, base_knockback=30, name="clean", hitbox_id=0),
            HitboxData(damage=13, angle=361, knockback_growth=100, base_knockback=10, name="late", hitbox_id=1),
        ]),
        "forward_smash": HitboxData(damage=15, angle=361, knockback_growth=107, base_knockback=29),
        "down_smash": HitboxData(damage=15, angle=30, knockback_growth=85, base_knockback=40),
        # Aerials
        "neutral_air": MoveHitboxes([
            # SmashWiki: clean BK=10, KS=100; late BK=0, KS=100
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=10, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0, name="late"),
        ]),
        "forward_air": MoveHitboxes([
            # Multi-hit drill - all hits BK=10, KS=100
            HitboxData(damage=7, angle=45, knockback_growth=100, base_knockback=10, name="hit1"),
            HitboxData(damage=3, angle=361, knockback_growth=100, base_knockback=10, name="final"),
        ]),
        "back_air": MoveHitboxes([
            # FightCore: BKB=0, KBG=100 (scales from zero base, NOT set knockback)
            HitboxData(damage=15, angle=361, knockback_growth=100, base_knockback=0, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0, name="late"),
        ]),
        "up_air": MoveHitboxes([
            # FightCore: late (13%, 85, BKB=40, KBG=116)
            HitboxData(damage=13, angle=85, knockback_growth=116, base_knockback=40, name="late"),
            HitboxData(damage=5, angle=92, knockback_growth=120, base_knockback=0, set_knockback=30, name="early"),
        ]),
        "down_air": HitboxData(damage=3, angle=290, knockback_growth=100, base_knockback=0, name="drill"),  # Multi-hit (per hit)
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=12, angle=110, knockback_growth=140, base_knockback=18),
        "forward_tilt": HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0),  # FightCore
        "down_tilt": HitboxData(damage=10, angle=80, knockback_growth=125, base_knockback=25),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=3, angle=361, knockback_growth=0, base_knockback=0, name="blaster"),  # No KB
        "down_special": HitboxData(damage=5, angle=0, knockback_growth=100, base_knockback=0, set_knockback=80, effect=HitEffect.ELECTRIC, name="shine"),
        "up_special": HitboxData(damage=14, angle=70, knockback_growth=60, base_knockback=60, effect=HitEffect.FLAME, name="firefox"),
        "side_special": HitboxData(damage=7, angle=80, knockback_growth=50, base_knockback=68, name="illusion"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=2, angle=90, knockback_growth=110, base_knockback=75),
        "back_throw": HitboxData(damage=2, angle=124, knockback_growth=85, base_knockback=80),
        "forward_throw": HitboxData(damage=4, angle=55, knockback_growth=100, base_knockback=10),
        "down_throw": HitboxData(damage=1, angle=270, knockback_growth=40, base_knockback=150),
    },

    Character.FALCO: {
        # Smashes (FightCore verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=14, angle=95, knockback_growth=100, base_knockback=25, name="clean"),
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "forward_smash": HitboxData(damage=17, angle=361, knockback_growth=106, base_knockback=30),
        "down_smash": HitboxData(damage=16, angle=30, knockback_growth=85, base_knockback=38),
        # Aerials
        "neutral_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "forward_air": MoveHitboxes([
            HitboxData(damage=11, angle=45, knockback_growth=100, base_knockback=25, name="clean"),
            HitboxData(damage=6, angle=361, knockback_growth=100, base_knockback=15, name="late"),
        ]),
        "back_air": MoveHitboxes([
            # FightCore: BKB=0, KBG=100
            HitboxData(damage=15, angle=361, knockback_growth=100, base_knockback=0, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0, name="late"),
        ]),
        "up_air": MoveHitboxes([
            HitboxData(damage=10, angle=68, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=6, angle=68, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "down_air": HitboxData(damage=12, angle=290, knockback_growth=100, base_knockback=10, effect=HitEffect.ELECTRIC, name="spike"),
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=9, angle=97, knockback_growth=120, base_knockback=30),  # FightCore: angle=97
        "forward_tilt": HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0),  # FightCore
        "down_tilt": HitboxData(damage=13, angle=75, knockback_growth=125, base_knockback=25),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=3, angle=361, knockback_growth=100, base_knockback=0, set_knockback=5, name="blaster"),
        "down_special": HitboxData(damage=8, angle=84, knockback_growth=50, base_knockback=110, effect=HitEffect.ELECTRIC, name="shine"),
        "up_special": HitboxData(damage=16, angle=80, knockback_growth=60, base_knockback=80, effect=HitEffect.FLAME, name="firebird"),
        "side_special": HitboxData(damage=7, angle=65, knockback_growth=60, base_knockback=74, name="phantasm"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=2, angle=90, knockback_growth=110, base_knockback=75),
        "back_throw": HitboxData(damage=2, angle=124, knockback_growth=85, base_knockback=80),
        "forward_throw": HitboxData(damage=4, angle=60, knockback_growth=180, base_knockback=60),
        "down_throw": HitboxData(damage=1, angle=270, knockback_growth=40, base_knockback=150),
    },

    Character.MARTH: {
        # Smashes - tipper vs sourspot (FightCore verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=18, angle=90, knockback_growth=80, base_knockback=60, name="sweetspot", hitbox_id=3),
            HitboxData(damage=15, angle=90, knockback_growth=80, base_knockback=30, name="sourspot", hitbox_id=2),
        ]),
        "forward_smash": MoveHitboxes([
            HitboxData(damage=20, angle=361, knockback_growth=70, base_knockback=80, name="tipper", hitbox_id=3),
            HitboxData(damage=14, angle=361, knockback_growth=70, base_knockback=60, name="sourspot", hitbox_id=0),
        ]),
        "down_smash": MoveHitboxes([
            HitboxData(damage=17, angle=28, knockback_growth=70, base_knockback=50, name="tipper"),
            HitboxData(damage=13, angle=28, knockback_growth=70, base_knockback=50, name="sourspot"),
        ]),
        # Aerials - tipper vs sourspot
        "neutral_air": MoveHitboxes([
            HitboxData(damage=10, angle=70, knockback_growth=30, base_knockback=35, name="hit1"),
            HitboxData(damage=7, angle=70, knockback_growth=30, base_knockback=35, name="hit2"),
        ]),
        "forward_air": MoveHitboxes([
            HitboxData(damage=13, angle=361, knockback_growth=90, base_knockback=32, name="tipper"),
            HitboxData(damage=10, angle=361, knockback_growth=80, base_knockback=30, name="sourspot"),
        ]),
        "back_air": MoveHitboxes([
            HitboxData(damage=13, angle=361, knockback_growth=100, base_knockback=20, name="tipper"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=15, name="sourspot"),
        ]),
        "up_air": MoveHitboxes([
            HitboxData(damage=13, angle=80, knockback_growth=100, base_knockback=30, name="tipper"),
            HitboxData(damage=9, angle=80, knockback_growth=100, base_knockback=20, name="sourspot"),
        ]),
        "down_air": MoveHitboxes([
            HitboxData(damage=13, angle=290, knockback_growth=70, base_knockback=40, name="spike"),  # Spike (NTSC)
            HitboxData(damage=9, angle=361, knockback_growth=70, base_knockback=20, name="sourspot"),  # FightCore: BKB=20
        ]),
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=12, angle=110, knockback_growth=100, base_knockback=50, name="tipper"),
            HitboxData(damage=9, angle=85, knockback_growth=118, base_knockback=40, name="sourspot"),
        ]),
        "forward_tilt": MoveHitboxes([
            HitboxData(damage=13, angle=361, knockback_growth=70, base_knockback=60, name="tipper"),
            HitboxData(damage=9, angle=361, knockback_growth=70, base_knockback=30, name="sourspot"),
        ]),
        "down_tilt": HitboxData(damage=9, angle=30, knockback_growth=40, base_knockback=40),  # FightCore: angle=30
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=28, angle=361, knockback_growth=100, base_knockback=40, name="shield_breaker"),
        "up_special": HitboxData(damage=13, angle=74, knockback_growth=70, base_knockback=80, name="dolphin_slash"),
        "side_special": HitboxData(damage=14, angle=361, knockback_growth=120, base_knockback=15, name="dancing_blade"),
        "down_special": HitboxData(damage=7, angle=361, knockback_growth=35, base_knockback=90, name="counter"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=4, angle=93, knockback_growth=130, base_knockback=60),
        "back_throw": HitboxData(damage=4, angle=117, knockback_growth=60, base_knockback=70),
        "forward_throw": HitboxData(damage=4, angle=50, knockback_growth=45, base_knockback=70),
        "down_throw": HitboxData(damage=5, angle=135, knockback_growth=50, base_knockback=65),
    },

    Character.SHEIK: {
        # Smashes (SmashWiki verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=17, angle=90, knockback_growth=105, base_knockback=50, name="hit1"),
            HitboxData(damage=13, angle=88, knockback_growth=100, base_knockback=38, name="hit2"),
        ]),
        "forward_smash": HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=30),
        "down_smash": MoveHitboxes([
            HitboxData(damage=13, angle=30, knockback_growth=80, base_knockback=40, name="front"),
            HitboxData(damage=10, angle=30, knockback_growth=80, base_knockback=40, name="back"),
        ]),
        # Aerials (SmashWiki verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=14, angle=80, knockback_growth=80, base_knockback=25, name="clean"),
            HitboxData(damage=10, angle=80, knockback_growth=80, base_knockback=15, name="late"),
        ]),
        "forward_air": HitboxData(damage=13, angle=25, knockback_growth=100, base_knockback=0, name="fair"),  # FightCore: BKB=0, KBG=100
        "back_air": MoveHitboxes([
            HitboxData(damage=14, angle=40, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=10, angle=40, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "up_air": HitboxData(damage=11, angle=68, knockback_growth=100, base_knockback=20),
        "down_air": HitboxData(damage=11, angle=80, knockback_growth=90, base_knockback=30),  # Upward launcher, not spike
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=8, angle=80, knockback_growth=120, base_knockback=10, name="early"),
            HitboxData(damage=4, angle=80, knockback_growth=140, base_knockback=10, name="late"),
        ]),
        "forward_tilt": HitboxData(damage=7, angle=74, knockback_growth=100, base_knockback=40),  # FightCore
        "down_tilt": HitboxData(damage=8, angle=80, knockback_growth=80, base_knockback=35),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=3, angle=70, knockback_growth=34, base_knockback=24, name="needle"),  # Per needle
        "up_special": HitboxData(damage=12, angle=90, knockback_growth=60, base_knockback=80, name="vanish"),
        "side_special": HitboxData(damage=5, angle=60, knockback_growth=30, base_knockback=35, name="chain"),
        # Throws (FightCore: all use set knockback 80-90)
        "up_throw": HitboxData(damage=6, angle=361, knockback_growth=0, base_knockback=0, set_knockback=85),
        "back_throw": HitboxData(damage=5, angle=361, knockback_growth=0, base_knockback=0, set_knockback=85),
        "forward_throw": HitboxData(damage=6, angle=361, knockback_growth=0, base_knockback=0, set_knockback=80),
        "down_throw": HitboxData(damage=5, angle=361, knockback_growth=0, base_knockback=0, set_knockback=90),
    },

    Character.JIGGLYPUFF: {
        # Smashes (FightCore verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=15, angle=90, knockback_growth=110, base_knockback=20, name="early"),
            HitboxData(damage=14, angle=90, knockback_growth=110, base_knockback=20, name="late"),
        ]),
        "forward_smash": MoveHitboxes([
            HitboxData(damage=17, angle=361, knockback_growth=118, base_knockback=10, name="clean"),
            HitboxData(damage=13, angle=361, knockback_growth=105, base_knockback=6, name="late"),
        ]),
        "down_smash": HitboxData(damage=12, angle=0, knockback_growth=66, base_knockback=34),  # FightCore: angle=0
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=70, base_knockback=10, name="early"),
            HitboxData(damage=9, angle=361, knockback_growth=80, base_knockback=10, name="late"),
        ]),
        "forward_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=10, name="clean"),
            HitboxData(damage=10, angle=361, knockback_growth=80, base_knockback=10, name="late"),
        ]),
        "back_air": HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=10),
        "up_air": HitboxData(damage=12, angle=90, knockback_growth=100, base_knockback=30),  # FightCore: 12%, angle=90
        "down_air": HitboxData(damage=2, angle=30, knockback_growth=100, base_knockback=10, name="drill"),  # Multi-hit
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=9, angle=96, knockback_growth=120, base_knockback=40, name="early"),
            HitboxData(damage=8, angle=88, knockback_growth=120, base_knockback=40, name="late"),
        ]),
        "forward_tilt": HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=8),  # FightCore
        "down_tilt": HitboxData(damage=10, angle=20, knockback_growth=30, base_knockback=40),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=10, angle=20, knockback_growth=120, base_knockback=30, name="rollout"),
        "side_special": HitboxData(damage=13, angle=120, knockback_growth=75, base_knockback=52, name="pound"),
        "up_special": HitboxData(damage=0, angle=0, knockback_growth=0, base_knockback=0, name="sing"),  # Sleep, no KB
        "down_special": HitboxData(damage=28, angle=361, knockback_growth=120, base_knockback=78, name="rest"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=11, angle=90, knockback_growth=25, base_knockback=130),
        "back_throw": HitboxData(damage=10, angle=135, knockback_growth=25, base_knockback=90),
        "forward_throw": HitboxData(damage=7, angle=361, knockback_growth=110, base_knockback=40),
        "down_throw": HitboxData(damage=4, angle=40, knockback_growth=100, base_knockback=0),  # FightCore: multi-hit total
    },

    Character.CAPTAIN_FALCON: {
        # Smashes (SmashWiki verified)
        "up_smash": MoveHitboxes([
            # Two-hit move - hit1 combos into hit2
            HitboxData(damage=12, angle=80, knockback_growth=100, base_knockback=0, name="hit1"),
            HitboxData(damage=15, angle=80, knockback_growth=128, base_knockback=30, name="hit2"),
        ]),
        "forward_smash": MoveHitboxes([
            HitboxData(damage=20, angle=361, knockback_growth=83, base_knockback=30, name="high_angled"),
            HitboxData(damage=19, angle=361, knockback_growth=85, base_knockback=35, name="normal"),
        ]),
        "down_smash": MoveHitboxes([
            HitboxData(damage=18, angle=30, knockback_growth=80, base_knockback=30, name="front"),
            HitboxData(damage=16, angle=30, knockback_growth=80, base_knockback=30, name="back"),
        ]),
        # Aerials (SmashWiki verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "forward_air": MoveHitboxes([
            # Clean hit (KNEE!) - FightCore: 18%, angle=32, BKB=24, KBG=100
            HitboxData(damage=18, angle=32, knockback_growth=100, base_knockback=24, effect=HitEffect.ELECTRIC, name="clean"),
            # Late hit (sourspot) - FightCore: 6%, angle=361, BKB=35, KBG=80
            HitboxData(damage=6, angle=361, knockback_growth=80, base_knockback=35, name="late"),
        ]),
        "back_air": MoveHitboxes([
            HitboxData(damage=14, angle=40, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=8, angle=40, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "up_air": MoveHitboxes([
            HitboxData(damage=13, angle=65, knockback_growth=100, base_knockback=20, name="clean"),
            HitboxData(damage=10, angle=65, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "down_air": HitboxData(damage=16, angle=270, knockback_growth=100, base_knockback=40, name="stomp"),  # Spike
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=13, angle=361, knockback_growth=80, base_knockback=50),  # FightCore
        "forward_tilt": HitboxData(damage=11, angle=361, knockback_growth=100, base_knockback=10),  # FightCore
        "down_tilt": HitboxData(damage=12, angle=70, knockback_growth=75, base_knockback=25),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=27, angle=361, knockback_growth=102, base_knockback=30, effect=HitEffect.FLAME, name="falcon_punch"),
        "up_special": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=82, base_knockback=40, name="grab"),
            HitboxData(damage=6, angle=0, knockback_growth=10, base_knockback=100, name="release"),
        ]),
        "side_special": MoveHitboxes([
            HitboxData(damage=7, angle=90, knockback_growth=80, base_knockback=78, name="grounded"),
            HitboxData(damage=7, angle=270, knockback_growth=70, base_knockback=60, name="aerial"),  # Spike
        ]),
        "down_special": MoveHitboxes([
            HitboxData(damage=15, angle=361, knockback_growth=70, base_knockback=60, name="grounded"),
            HitboxData(damage=14, angle=80, knockback_growth=20, base_knockback=80, name="aerial"),
        ]),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=4, angle=80, knockback_growth=100, base_knockback=60),
        "back_throw": HitboxData(damage=5, angle=70, knockback_growth=100, base_knockback=70),
        "forward_throw": HitboxData(damage=5, angle=80, knockback_growth=100, base_knockback=70),
        "down_throw": HitboxData(damage=7, angle=65, knockback_growth=34, base_knockback=75),
    },

    Character.PEACH: {
        # Smashes (SmashWiki verified)
        "up_smash": HitboxData(damage=17, angle=74, knockback_growth=100, base_knockback=40),  # Heart attack (BK=40, KS=100)
        "forward_smash": MoveHitboxes([
            # SmashWiki verified - late hit values (strongest)
            HitboxData(damage=17, angle=361, knockback_growth=50, base_knockback=50, name="golf_club"),
            HitboxData(damage=17, angle=80, knockback_growth=50, base_knockback=60, name="frying_pan"),  # Angle 80 for early/mid
            HitboxData(damage=12, angle=75, knockback_growth=0, base_knockback=35, name="tennis_racket"),  # SET KNOCKBACK (KBG=0)
        ]),
        "down_smash": HitboxData(damage=14, angle=140, knockback_growth=80, base_knockback=40),  # Multi-hit spinner (each hit)
        # Aerials (SmashWiki verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=13, angle=361, knockback_growth=100, base_knockback=25, name="clean"),
            HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=15, name="late"),
        ]),
        "forward_air": HitboxData(damage=15, angle=361, knockback_growth=100, base_knockback=20),
        "back_air": MoveHitboxes([
            # FightCore: clean BKB=0, KBG=100; late BKB=10, KBG=90
            HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=0, name="clean"),
            HitboxData(damage=10, angle=361, knockback_growth=90, base_knockback=10, name="late"),
        ]),
        "up_air": HitboxData(damage=12, angle=70, knockback_growth=100, base_knockback=25),
        "down_air": HitboxData(damage=2, angle=80, knockback_growth=100, base_knockback=15, name="multi-hit"),
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=12, angle=80, knockback_growth=72, base_knockback=48),  # FightCore
        "forward_tilt": MoveHitboxes([
            HitboxData(damage=13, angle=90, knockback_growth=85, base_knockback=35, name="high"),
            HitboxData(damage=11, angle=100, knockback_growth=50, base_knockback=55, name="mid"),
            HitboxData(damage=10, angle=80, knockback_growth=50, base_knockback=35, name="low"),
        ]),
        "down_tilt": MoveHitboxes([
            HitboxData(damage=12, angle=270, knockback_growth=100, base_knockback=60, name="meteor"),
            HitboxData(damage=12, angle=80, knockback_growth=100, base_knockback=15, name="normal"),
        ]),
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=3, angle=80, knockback_growth=50, base_knockback=80, name="toad"),
        "up_special": HitboxData(damage=5, angle=70, knockback_growth=100, base_knockback=0, name="parasol"),
        "side_special": HitboxData(damage=16, angle=70, knockback_growth=40, base_knockback=80, name="peach_bomber"),
        "down_special": HitboxData(damage=2, angle=361, knockback_growth=60, base_knockback=25, name="turnip"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=2, angle=80, knockback_growth=100, base_knockback=0),
        "back_throw": HitboxData(damage=2, angle=70, knockback_growth=200, base_knockback=10),
        "forward_throw": HitboxData(damage=2, angle=80, knockback_growth=200, base_knockback=10),
        "down_throw": HitboxData(damage=0, angle=270, knockback_growth=100, base_knockback=0),
    },

    Character.ICE_CLIMBERS: {
        # Smashes (FightCore verified - Popo values)
        "up_smash": HitboxData(damage=11, angle=83, knockback_growth=128, base_knockback=50),  # FightCore: strong launcher
        "forward_smash": MoveHitboxes([
            HitboxData(damage=14, angle=361, knockback_growth=105, base_knockback=40, name="popo"),
            HitboxData(damage=10, angle=361, knockback_growth=105, base_knockback=40, name="nana"),
        ]),
        "down_smash": HitboxData(damage=12, angle=361, knockback_growth=110, base_knockback=50),  # FightCore: Sakurai angle
        # Aerials (FightCore verified)
        "neutral_air": HitboxData(damage=8, angle=361, knockback_growth=100, base_knockback=20),  # FightCore: 8%
        "forward_air": MoveHitboxes([
            HitboxData(damage=11, angle=70, knockback_growth=100, base_knockback=40, name="clean"),
            HitboxData(damage=9, angle=270, knockback_growth=100, base_knockback=40, name="spike"),  # Meteor hitbox
        ]),
        "back_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=110, base_knockback=30, name="clean"),
            HitboxData(damage=11, angle=361, knockback_growth=100, base_knockback=30, name="late"),
        ]),
        "up_air": MoveHitboxes([
            HitboxData(damage=9, angle=70, knockback_growth=140, base_knockback=10, name="clean"),
            HitboxData(damage=7, angle=70, knockback_growth=140, base_knockback=10, name="late"),
        ]),
        "down_air": HitboxData(damage=9, angle=361, knockback_growth=110, base_knockback=0, set_knockback=36),  # FightCore: set KB
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=1, angle=95, knockback_growth=20, base_knockback=15, name="early"),
            HitboxData(damage=7, angle=90, knockback_growth=100, base_knockback=40, name="late"),
        ]),
        "forward_tilt": HitboxData(damage=8, angle=361, knockback_growth=100, base_knockback=26),  # FightCore
        "down_tilt": HitboxData(damage=5, angle=70, knockback_growth=100, base_knockback=30),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=9, angle=80, knockback_growth=60, base_knockback=80, effect=HitEffect.ICE, name="ice_shot"),
        "up_special": HitboxData(damage=16, angle=80, knockback_growth=60, base_knockback=60, name="belay"),
        "side_special": HitboxData(damage=4, angle=70, knockback_growth=130, base_knockback=5, name="squall_hammer"),
        "down_special": HitboxData(damage=3, angle=70, knockback_growth=320, base_knockback=5, effect=HitEffect.ICE, name="blizzard"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=6, angle=361, knockback_growth=0, base_knockback=0, set_knockback=90),
        "back_throw": HitboxData(damage=7, angle=120, knockback_growth=30, base_knockback=80),
        "forward_throw": HitboxData(damage=6, angle=361, knockback_growth=0, base_knockback=0, set_knockback=90),
        "down_throw": HitboxData(damage=6, angle=80, knockback_growth=40, base_knockback=70),
    },

    Character.PIKACHU: {
        # Smashes (FightCore verified)
        "up_smash": HitboxData(damage=19, angle=85, knockback_growth=110, base_knockback=40, effect=HitEffect.ELECTRIC),
        "forward_smash": MoveHitboxes([
            HitboxData(damage=21, angle=361, knockback_growth=95, base_knockback=25, effect=HitEffect.ELECTRIC, name="clean"),
            HitboxData(damage=17, angle=361, knockback_growth=85, base_knockback=22, effect=HitEffect.ELECTRIC, name="late"),
        ]),
        "down_smash": HitboxData(damage=3, angle=170, knockback_growth=170, base_knockback=70, effect=HitEffect.ELECTRIC, name="multi-hit"),
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=18, effect=HitEffect.ELECTRIC, name="early"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=0, effect=HitEffect.ELECTRIC, name="late"),
        ]),
        "forward_air": HitboxData(damage=2, angle=361, knockback_growth=100, base_knockback=0, set_knockback=30, effect=HitEffect.ELECTRIC, name="multi-hit"),
        "back_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=20, effect=HitEffect.ELECTRIC, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=20, effect=HitEffect.ELECTRIC, name="late"),
        ]),
        "up_air": HitboxData(damage=4, angle=80, knockback_growth=60, base_knockback=60, name="multi-hit"),
        "down_air": HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=20, effect=HitEffect.ELECTRIC),  # FightCore: NOT a spike!
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=7, angle=96, knockback_growth=124, base_knockback=40, name="early"),
            HitboxData(damage=6, angle=88, knockback_growth=124, base_knockback=45, name="late"),
        ]),
        "forward_tilt": HitboxData(damage=8, angle=361, knockback_growth=100, base_knockback=10),  # FightCore
        "down_tilt": HitboxData(damage=7, angle=35, knockback_growth=100, base_knockback=12),  # FightCore
        "neutral_special": HitboxData(damage=7, angle=361, knockback_growth=20, base_knockback=10, effect=HitEffect.ELECTRIC, name="thunder_jolt"),
        "up_special": HitboxData(damage=3, angle=0, knockback_growth=40, base_knockback=5, effect=HitEffect.ELECTRIC, name="quick_attack"),
        "side_special": HitboxData(damage=29, angle=361, knockback_growth=90, base_knockback=15, effect=HitEffect.ELECTRIC, name="skull_bash"),  # Full charge
        "down_special": MoveHitboxes([
            HitboxData(damage=10, angle=70, knockback_growth=50, base_knockback=100, effect=HitEffect.ELECTRIC, name="lightning"),
            HitboxData(damage=17, angle=361, knockback_growth=60, base_knockback=100, effect=HitEffect.ELECTRIC, name="blast"),
        ]),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=5, angle=361, knockback_growth=0, base_knockback=0, set_knockback=90, effect=HitEffect.ELECTRIC),
        "back_throw": HitboxData(damage=9, angle=135, knockback_growth=50, base_knockback=75, effect=HitEffect.ELECTRIC),
        "forward_throw": HitboxData(damage=2, angle=361, knockback_growth=100, base_knockback=0, effect=HitEffect.ELECTRIC),
        "down_throw": HitboxData(damage=5, angle=361, knockback_growth=0, base_knockback=0, set_knockback=90),
    },

    Character.SAMUS: {
        # Smashes (FightCore verified - multi-hit usmash, final hit values)
        "up_smash": MoveHitboxes([
            HitboxData(damage=6, angle=130, knockback_growth=120, base_knockback=50, effect=HitEffect.FLAME, name="final"),
            HitboxData(damage=4, angle=80, knockback_growth=50, base_knockback=25, effect=HitEffect.FLAME, name="hit"),
        ]),
        "forward_smash": HitboxData(damage=17, angle=40, knockback_growth=100, base_knockback=30, effect=HitEffect.FLAME),
        "down_smash": MoveHitboxes([
            HitboxData(damage=16, angle=120, knockback_growth=50, base_knockback=110, name="front"),
            HitboxData(damage=15, angle=120, knockback_growth=40, base_knockback=90, name="back"),
        ]),
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=10, name="clean"),
            HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=10, name="late"),
        ]),
        "forward_air": HitboxData(damage=14, angle=30, knockback_growth=100, base_knockback=20, effect=HitEffect.FLAME),
        "back_air": HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=20),
        "up_air": HitboxData(damage=4, angle=90, knockback_growth=130, base_knockback=40, name="multi-hit"),  # FightCore: multi-hit
        "down_air": HitboxData(damage=16, angle=270, knockback_growth=100, base_knockback=30),  # FightCore: KBG=100
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=13, angle=270, knockback_growth=100, base_knockback=40, effect=HitEffect.FLAME, name="heel"),
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=40, effect=HitEffect.FLAME, name="leg"),
        ]),
        "forward_tilt": HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=10),  # FightCore
        "down_tilt": HitboxData(damage=14, angle=100, knockback_growth=60, base_knockback=80, effect=HitEffect.FLAME),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=25, angle=361, knockback_growth=72, base_knockback=50, name="charge_shot"),
        "up_special": HitboxData(damage=2, angle=100, knockback_growth=100, base_knockback=130, name="screw_attack"),  # First hit
        "side_special": MoveHitboxes([
            HitboxData(damage=5, angle=0, knockback_growth=20, base_knockback=24, name="homing"),
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=30, name="super"),
        ]),
        "down_special": HitboxData(damage=4, angle=361, knockback_growth=45, base_knockback=10, name="bomb"),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=0, angle=361, knockback_growth=100, base_knockback=0),  # Grapple release
        "back_throw": HitboxData(damage=8, angle=140, knockback_growth=42, base_knockback=50),
        "forward_throw": HitboxData(damage=9, angle=42, knockback_growth=45, base_knockback=50),
        "down_throw": HitboxData(damage=6, angle=80, knockback_growth=20, base_knockback=80),
    },

    Character.GANONDORF: {
        # Smashes - very powerful (FightCore verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=22, angle=80, knockback_growth=80, base_knockback=50, name="early"),
            HitboxData(damage=19, angle=90, knockback_growth=80, base_knockback=40, name="late"),
        ]),
        "forward_smash": HitboxData(damage=22, angle=70, knockback_growth=83, base_knockback=40),  # FightCore: angle=70
        "down_smash": MoveHitboxes([
            HitboxData(damage=8, angle=160, knockback_growth=100, base_knockback=0, name="hit1"),
            HitboxData(damage=14, angle=120, knockback_growth=110, base_knockback=60, name="hit2"),
        ]),
        # Aerials (FightCore verified - NTSC)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=12, angle=60, knockback_growth=100, base_knockback=30, effect=HitEffect.DARKNESS, name="early"),
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=50, effect=HitEffect.DARKNESS, name="late"),
        ]),
        "forward_air": HitboxData(damage=17, angle=361, knockback_growth=80, base_knockback=60, effect=HitEffect.DARKNESS),  # FightCore: angle=361
        "back_air": HitboxData(damage=17, angle=40, knockback_growth=100, base_knockback=25, effect=HitEffect.DARKNESS),
        "up_air": HitboxData(damage=13, angle=80, knockback_growth=90, base_knockback=30, effect=HitEffect.DARKNESS),
        "down_air": HitboxData(damage=22, angle=270, knockback_growth=100, base_knockback=50, effect=HitEffect.ELECTRIC, name="stomp"),  # Thunder stomp
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=27, angle=361, knockback_growth=80, base_knockback=110, effect=HitEffect.FLAME, name="volcano_kick"),
        "forward_tilt": HitboxData(damage=13, angle=361, knockback_growth=100, base_knockback=20),  # FightCore
        "down_tilt": HitboxData(damage=12, angle=80, knockback_growth=100, base_knockback=30),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=34, angle=361, knockback_growth=100, base_knockback=30, effect=HitEffect.DARKNESS, name="warlock_punch"),
        "up_special": MoveHitboxes([
            HitboxData(damage=15, angle=361, knockback_growth=82, base_knockback=40, effect=HitEffect.DARKNESS, name="grab"),
            HitboxData(damage=6, angle=0, knockback_growth=100, base_knockback=60, effect=HitEffect.DARKNESS, name="release"),
        ]),
        "side_special": MoveHitboxes([
            HitboxData(damage=17, angle=105, knockback_growth=69, base_knockback=60, effect=HitEffect.FLAME, name="uppercut"),
            HitboxData(damage=16, angle=70, knockback_growth=65, base_knockback=50, effect=HitEffect.FLAME, name="downpunch"),
        ]),
        "down_special": MoveHitboxes([
            HitboxData(damage=15, angle=361, knockback_growth=85, base_knockback=60, effect=HitEffect.DARKNESS, name="grounded"),
            HitboxData(damage=14, angle=80, knockback_growth=20, base_knockback=60, effect=HitEffect.DARKNESS, name="aerial"),
        ]),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=4, angle=80, knockback_growth=100, base_knockback=60, effect=HitEffect.DARKNESS),
        "back_throw": HitboxData(damage=5, angle=70, knockback_growth=100, base_knockback=70, effect=HitEffect.DARKNESS),
        "forward_throw": HitboxData(damage=5, angle=80, knockback_growth=100, base_knockback=70, effect=HitEffect.DARKNESS),
        "down_throw": HitboxData(damage=7, angle=100, knockback_growth=36, base_knockback=75, effect=HitEffect.DARKNESS),
    },

    Character.DR_MARIO: {
        # Smashes (FightCore verified)
        "up_smash": MoveHitboxes([
            HitboxData(damage=16, angle=83, knockback_growth=95, base_knockback=35, name="early"),
            HitboxData(damage=13, angle=76, knockback_growth=95, base_knockback=35, name="late"),
        ]),
        "forward_smash": HitboxData(damage=19, angle=361, knockback_growth=97, base_knockback=30),  # FightCore: KBG=97
        "down_smash": MoveHitboxes([
            HitboxData(damage=18, angle=361, knockback_growth=75, base_knockback=45, name="front"),
            HitboxData(damage=17, angle=361, knockback_growth=75, base_knockback=40, name="back"),
        ]),
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=10, angle=50, knockback_growth=100, base_knockback=20, name="early"),
            HitboxData(damage=14, angle=361, knockback_growth=100, base_knockback=20, name="late"),
        ]),
        "forward_air": MoveHitboxes([
            HitboxData(damage=17, angle=60, knockback_growth=100, base_knockback=50, name="clean"),
            HitboxData(damage=16, angle=60, knockback_growth=100, base_knockback=40, name="late"),
        ]),
        "back_air": MoveHitboxes([
            HitboxData(damage=8, angle=28, knockback_growth=65, base_knockback=43, name="clean"),  # FightCore: 8%, angle=28
            HitboxData(damage=7, angle=361, knockback_growth=100, base_knockback=20, name="late"),
        ]),
        "up_air": HitboxData(damage=10, angle=55, knockback_growth=100, base_knockback=0),  # FightCore: angle=55, BKB=0
        "down_air": HitboxData(damage=3, angle=80, knockback_growth=100, base_knockback=0, set_knockback=30, name="multi-hit"),  # FightCore: multi-hit, NOT spike
        # Tilts (FightCore verified)
        "up_tilt": MoveHitboxes([
            HitboxData(damage=10, angle=361, knockback_growth=95, base_knockback=20, name="early"),
            HitboxData(damage=8, angle=100, knockback_growth=120, base_knockback=30, name="late"),
        ]),
        "forward_tilt": HitboxData(damage=8, angle=361, knockback_growth=100, base_knockback=10),  # FightCore
        "down_tilt": HitboxData(damage=9, angle=150, knockback_growth=82, base_knockback=20),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=8, angle=361, knockback_growth=25, base_knockback=5, name="megavitamin"),
        "up_special": MoveHitboxes([
            HitboxData(damage=5, angle=70, knockback_growth=160, base_knockback=0, effect=HitEffect.COIN, name="hits"),
            HitboxData(damage=3, angle=90, knockback_growth=160, base_knockback=40, effect=HitEffect.COIN, name="final"),
        ]),
        "side_special": HitboxData(damage=10, angle=110, knockback_growth=80, base_knockback=30, name="cape"),
        "down_special": HitboxData(damage=4, angle=361, knockback_growth=120, base_knockback=75, name="tornado"),  # Final hit
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=8, angle=90, knockback_growth=80, base_knockback=70),
        "back_throw": HitboxData(damage=12, angle=135, knockback_growth=72, base_knockback=80),
        "forward_throw": HitboxData(damage=9, angle=45, knockback_growth=72, base_knockback=60),
        "down_throw": HitboxData(damage=6, angle=90, knockback_growth=40, base_knockback=75),
    },

    Character.LUIGI: {
        # Smashes (FightCore verified)
        "up_smash": HitboxData(damage=17, angle=110, knockback_growth=98, base_knockback=35),
        "forward_smash": HitboxData(damage=13, angle=55, knockback_growth=135, base_knockback=20),  # FightCore: single hitbox data
        "down_smash": HitboxData(damage=17, angle=90, knockback_growth=80, base_knockback=40),  # FightCore: angle=90
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=15, angle=90, knockback_growth=100, base_knockback=20, name="early"),
            HitboxData(damage=8, angle=90, knockback_growth=100, base_knockback=20, name="late"),
        ]),
        "forward_air": HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=43),
        "back_air": HitboxData(damage=11, angle=361, knockback_growth=100, base_knockback=12),  # FightCore: 11%, BKB=12
        "up_air": HitboxData(damage=13, angle=55, knockback_growth=100, base_knockback=0),  # FightCore: 13%, angle=55, BKB=0
        "down_air": MoveHitboxes([
            HitboxData(damage=16, angle=270, knockback_growth=100, base_knockback=20, name="spike"),  # FightCore: center spike
            HitboxData(damage=16, angle=361, knockback_growth=100, base_knockback=20, name="sides"),
        ]),
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=9, angle=100, knockback_growth=125, base_knockback=30),
        "forward_tilt": HitboxData(damage=10, angle=361, knockback_growth=100, base_knockback=2),  # FightCore
        "down_tilt": HitboxData(damage=9, angle=80, knockback_growth=80, base_knockback=10),  # FightCore
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=6, angle=361, knockback_growth=25, base_knockback=5, effect=HitEffect.FLAME, name="fireball"),
        "up_special": MoveHitboxes([
            HitboxData(damage=25, angle=90, knockback_growth=73, base_knockback=70, effect=HitEffect.FLAME, name="sweetspot"),
            HitboxData(damage=20, angle=90, knockback_growth=72, base_knockback=58, effect=HitEffect.FLAME, name="aerial"),
        ]),
        "side_special": MoveHitboxes([
            HitboxData(damage=25, angle=361, knockback_growth=80, base_knockback=20, effect=HitEffect.FLAME, name="misfire"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=20, name="normal"),
        ]),
        "down_special": HitboxData(damage=12, angle=90, knockback_growth=80, base_knockback=50, name="cyclone"),  # Final hit
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=7, angle=100, knockback_growth=72, base_knockback=70),
        "back_throw": HitboxData(damage=10, angle=135, knockback_growth=65, base_knockback=80),
        "forward_throw": HitboxData(damage=8, angle=45, knockback_growth=65, base_knockback=60),
        "down_throw": HitboxData(damage=7, angle=110, knockback_growth=30, base_knockback=75),
    },

    Character.MARIO: {
        # Smashes (FightCore verified)
        "up_smash": HitboxData(damage=15, angle=83, knockback_growth=97, base_knockback=32),
        "forward_smash": MoveHitboxes([
            HitboxData(damage=18, angle=361, knockback_growth=95, base_knockback=25, effect=HitEffect.FLAME, name="sweetspot"),
            HitboxData(damage=11, angle=361, knockback_growth=96, base_knockback=25, name="sourspot"),
        ]),
        "down_smash": MoveHitboxes([
            HitboxData(damage=16, angle=361, knockback_growth=75, base_knockback=40, name="front"),
            HitboxData(damage=12, angle=361, knockback_growth=75, base_knockback=35, name="back"),
        ]),
        # Aerials (FightCore verified)
        "neutral_air": MoveHitboxes([
            HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=20, name="early"),
            HitboxData(damage=8, angle=361, knockback_growth=100, base_knockback=15, name="late"),
        ]),
        "forward_air": HitboxData(damage=15, angle=280, knockback_growth=70, base_knockback=30, effect=HitEffect.FLAME),  # Meteor confirmed
        "back_air": MoveHitboxes([
            HitboxData(damage=11, angle=361, knockback_growth=100, base_knockback=10, name="clean"),
            HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=7, name="late"),
        ]),
        "up_air": HitboxData(damage=11, angle=55, knockback_growth=100, base_knockback=0),  # FightCore: angle=55, BKB=0
        "down_air": HitboxData(damage=2, angle=94, knockback_growth=100, base_knockback=0, set_knockback=30, name="drill"),  # FightCore: set KB
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=8, angle=96, knockback_growth=122, base_knockback=26),
        "forward_tilt": HitboxData(damage=9, angle=361, knockback_growth=100, base_knockback=6),
        "down_tilt": HitboxData(damage=9, angle=80, knockback_growth=80, base_knockback=10),
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=6, angle=361, knockback_growth=25, base_knockback=5, effect=HitEffect.FLAME, name="fireball"),
        "up_special": MoveHitboxes([
            HitboxData(damage=5, angle=70, knockback_growth=100, base_knockback=0, set_knockback=130, effect=HitEffect.COIN, name="hits"),
            HitboxData(damage=3, angle=50, knockback_growth=140, base_knockback=40, effect=HitEffect.COIN, name="final"),
        ]),
        "side_special": HitboxData(damage=8, angle=110, knockback_growth=80, base_knockback=30, name="cape"),
        "down_special": MoveHitboxes([
            HitboxData(damage=2, angle=140, knockback_growth=0, base_knockback=0, set_knockback=40, name="hits"),
            HitboxData(damage=5, angle=80, knockback_growth=115, base_knockback=60, name="final"),
        ]),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=8, angle=90, knockback_growth=72, base_knockback=70),
        "back_throw": HitboxData(damage=12, angle=135, knockback_growth=65, base_knockback=80),
        "forward_throw": HitboxData(damage=9, angle=45, knockback_growth=65, base_knockback=60),
        "down_throw": HitboxData(damage=6, angle=90, knockback_growth=30, base_knockback=75),
    },

    Character.YOSHI: {
        # Smashes (FightCore verified - NTSC values)
        "up_smash": HitboxData(damage=14, angle=75, knockback_growth=108, base_knockback=26),
        "forward_smash": HitboxData(damage=16, angle=361, knockback_growth=94, base_knockback=32),
        "down_smash": MoveHitboxes([
            HitboxData(damage=14, angle=30, knockback_growth=60, base_knockback=50, name="front"),
            HitboxData(damage=12, angle=30, knockback_growth=80, base_knockback=50, name="back"),
        ]),
        # Aerials (FightCore verified)
        "neutral_air": HitboxData(damage=12, angle=361, knockback_growth=100, base_knockback=25),
        "forward_air": HitboxData(damage=17, angle=270, knockback_growth=100, base_knockback=30),  # Meteor spike confirmed
        "back_air": HitboxData(damage=13, angle=361, knockback_growth=100, base_knockback=20),
        "up_air": HitboxData(damage=13, angle=90, knockback_growth=100, base_knockback=25),  # FightCore: 13%, angle=90
        "down_air": HitboxData(damage=4, angle=270, knockback_growth=90, base_knockback=5, name="flutter"),  # FightCore: multi-hit, 4%
        # Tilts (FightCore verified)
        "up_tilt": HitboxData(damage=10, angle=100, knockback_growth=40, base_knockback=72),
        "forward_tilt": HitboxData(damage=12, angle=70, knockback_growth=80, base_knockback=40),
        "down_tilt": HitboxData(damage=10, angle=28, knockback_growth=100, base_knockback=0, set_knockback=100),  # Set KB
        # Specials (FightCore verified)
        "neutral_special": HitboxData(damage=7, angle=361, knockback_growth=100, base_knockback=0, name="egg_lay"),
        "up_special": HitboxData(damage=12, angle=70, knockback_growth=40, base_knockback=45, name="egg_throw"),
        "side_special": HitboxData(damage=13, angle=80, knockback_growth=70, base_knockback=43, name="egg_roll"),  # Max charge
        "down_special": MoveHitboxes([
            HitboxData(damage=16, angle=80, knockback_growth=98, base_knockback=50, name="impact"),
            HitboxData(damage=1, angle=361, knockback_growth=50, base_knockback=50, name="stars"),
        ]),
        # Throws (FightCore verified)
        "up_throw": HitboxData(damage=5, angle=90, knockback_growth=43, base_knockback=65),
        "back_throw": HitboxData(damage=6, angle=135, knockback_growth=66, base_knockback=40),
        "forward_throw": HitboxData(damage=6, angle=45, knockback_growth=66, base_knockback=40),
        "down_throw": HitboxData(damage=4, angle=80, knockback_growth=20, base_knockback=120),
    },
}


def normalize_move_name(move: str) -> str:
    """Normalize move name to internal format.

    Converts aliases like "fsmash", "knee" to standard names.
    """
    move_lower = move.lower().strip()
    return MOVE_ALIASES.get(move_lower, move_lower)


def get_move_data(character: Character, move: str) -> HitboxData | MoveHitboxes | None:
    """Get move data (single hitbox or multi-hitbox) for a character's move.

    Args:
        character: The attacking character
        move: Move name (supports aliases like "fsmash", "knee")

    Returns:
        HitboxData, MoveHitboxes, or None if move not found
    """
    if character not in MOVE_DATA:
        return None

    move_normalized = normalize_move_name(move)
    return MOVE_DATA[character].get(move_normalized)


def get_hitbox_data(
    character: Character,
    move: str,
    hitbox_name: str | None = None,
) -> HitboxData | None:
    """Get hitbox data for a character's move.

    For moves with multiple hitboxes, returns the strongest by default,
    or a specific hitbox if hitbox_name is provided.

    Args:
        character: The attacking character
        move: Move name (supports aliases like "fsmash", "knee")
        hitbox_name: Optional specific hitbox ("tipper", "clean", etc.)

    Returns:
        HitboxData or None if move not found
    """
    data = get_move_data(character, move)

    if data is None:
        return None

    if isinstance(data, HitboxData):
        return data

    # MoveHitboxes - return specific or strongest
    if hitbox_name:
        return data.get_by_name(hitbox_name)
    return data.get_strongest()


def get_all_hitboxes(character: Character, move: str) -> list[HitboxData]:
    """Get all hitboxes for a move.

    Args:
        character: The attacking character
        move: Move name (supports aliases)

    Returns:
        List of all hitboxes (may be single-element for simple moves)
    """
    data = get_move_data(character, move)

    if data is None:
        return []

    if isinstance(data, HitboxData):
        return [data]

    return data.hitboxes


def get_available_moves(character: Character) -> list[str]:
    """Get list of available moves for a character.

    Returns:
        List of move names
    """
    if character not in MOVE_DATA:
        return []
    return list(MOVE_DATA[character].keys())


def get_all_kill_moves(character: Character, min_knockback_growth: int = 70) -> list[str]:
    """Get moves likely to be kill moves based on knockback scaling.

    Args:
        character: The character
        min_knockback_growth: Minimum KBG to consider a kill move (or high BKB for set KB)

    Returns:
        List of move names
    """
    if character not in MOVE_DATA:
        return []

    kills = []
    for move_name, data in MOVE_DATA[character].items():
        hitbox = data if isinstance(data, HitboxData) else data.get_strongest()
        if hitbox:
            # Include set knockback moves (high BKB with 0 KBG)
            if hitbox.is_set_knockback and hitbox.base_knockback >= 80:
                kills.append(move_name)
            elif hitbox.knockback_growth >= min_knockback_growth:
                kills.append(move_name)
    return kills


def get_hitbox_by_name(
    character: Character,
    move: str,
    name: str,
) -> HitboxData | None:
    """Get a specific hitbox by name.

    Args:
        character: The attacking character
        move: Move name
        name: Hitbox name ("tipper", "sourspot", "clean", "late", etc.)

    Returns:
        HitboxData or None
    """
    return get_hitbox_data(character, move, hitbox_name=name)
