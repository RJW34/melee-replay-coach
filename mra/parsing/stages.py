"""Stage geometry data and position utilities.

Each legal stage has specific dimensions for:
- Main platform/ground
- Side and top blast zones
- Ledge positions
- Platforms (if any)

Position (0, 0) is center stage at ground level.
"""

from dataclasses import dataclass
from typing import Optional

from mra.parsing.types import Stage


@dataclass(frozen=True)
class Platform:
    """A platform on a stage."""
    x_left: float
    x_right: float
    y: float
    name: str = ""

    @property
    def x_center(self) -> float:
        return (self.x_left + self.x_right) / 2

    @property
    def width(self) -> float:
        return self.x_right - self.x_left

    def contains_x(self, x: float) -> bool:
        return self.x_left <= x <= self.x_right


@dataclass(frozen=True)
class StageGeometry:
    """Complete geometry data for a stage."""
    name: str

    # Main stage bounds (ground level)
    ground_left: float  # Left edge X
    ground_right: float  # Right edge X
    ground_y: float  # Ground Y level (usually 0)

    # Blast zones
    blast_left: float
    blast_right: float
    blast_top: float
    blast_bottom: float

    # Ledge positions
    ledge_left_x: float
    ledge_left_y: float
    ledge_right_x: float
    ledge_right_y: float

    # Platforms (optional)
    platforms: tuple[Platform, ...] = ()

    # Stage-specific notes
    has_walls: bool = False
    has_transformations: bool = False

    @property
    def stage_width(self) -> float:
        """Width of the main stage."""
        return self.ground_right - self.ground_left

    @property
    def blast_zone_width(self) -> float:
        """Total width between blast zones."""
        return self.blast_right - self.blast_left

    @property
    def blast_zone_height(self) -> float:
        """Total height between blast zones."""
        return self.blast_top - self.blast_bottom

    def is_offstage(self, x: float, y: float) -> bool:
        """Check if position is offstage (past ledges or below stage)."""
        return x < self.ledge_left_x or x > self.ledge_right_x or y < self.ground_y

    def is_past_ledge(self, x: float) -> bool:
        """Check if X position is past a ledge."""
        return x < self.ledge_left_x or x > self.ledge_right_x

    def is_in_blast_zone(self, x: float, y: float) -> bool:
        """Check if position is in a blast zone (dead)."""
        return (
            x <= self.blast_left or
            x >= self.blast_right or
            y >= self.blast_top or
            y <= self.blast_bottom
        )

    def distance_to_blast_zone(self, x: float, y: float) -> dict[str, float]:
        """Calculate distance to each blast zone."""
        return {
            "left": x - self.blast_left,
            "right": self.blast_right - x,
            "top": self.blast_top - y,
            "bottom": y - self.blast_bottom,
        }

    def nearest_ledge(self, x: float) -> tuple[float, float, str]:
        """Get nearest ledge position and side.

        Returns (x, y, side) where side is 'left' or 'right'.
        """
        dist_left = abs(x - self.ledge_left_x)
        dist_right = abs(x - self.ledge_right_x)

        if dist_left < dist_right:
            return (self.ledge_left_x, self.ledge_left_y, "left")
        else:
            return (self.ledge_right_x, self.ledge_right_y, "right")

    def distance_to_ledge(self, x: float, y: float) -> float:
        """Distance to nearest ledge."""
        ledge_x, ledge_y, _ = self.nearest_ledge(x)
        return ((x - ledge_x) ** 2 + (y - ledge_y) ** 2) ** 0.5

    def is_on_platform(self, x: float, y: float, tolerance: float = 5.0) -> bool:
        """Check if position is on a platform."""
        for plat in self.platforms:
            if plat.contains_x(x) and abs(y - plat.y) < tolerance:
                return True
        return False

    def get_platform_at(self, x: float, y: float, tolerance: float = 5.0) -> Optional[Platform]:
        """Get the platform at a position, if any."""
        for plat in self.platforms:
            if plat.contains_x(x) and abs(y - plat.y) < tolerance:
                return plat
        return None


# === STAGE GEOMETRY DATA ===
# Sources: Various community resources, libmelee

BATTLEFIELD = StageGeometry(
    name="Battlefield",
    ground_left=-68.4,
    ground_right=68.4,
    ground_y=0.0,
    blast_left=-224.0,
    blast_right=224.0,
    blast_top=200.0,
    blast_bottom=-108.0,
    ledge_left_x=-68.4,
    ledge_left_y=0.0,
    ledge_right_x=68.4,
    ledge_right_y=0.0,
    platforms=(
        Platform(-57.6, -20.0, 27.2, "left"),
        Platform(-18.8, 18.8, 54.4, "top"),
        Platform(20.0, 57.6, 27.2, "right"),
    ),
)

FINAL_DESTINATION = StageGeometry(
    name="Final Destination",
    ground_left=-85.5606,
    ground_right=85.5606,
    ground_y=0.0,
    blast_left=-246.0,
    blast_right=246.0,
    blast_top=188.0,
    blast_bottom=-140.0,
    ledge_left_x=-85.5606,
    ledge_left_y=0.0,
    ledge_right_x=85.5606,
    ledge_right_y=0.0,
    platforms=(),
)

DREAMLAND = StageGeometry(
    name="Dream Land N64",
    ground_left=-77.27,
    ground_right=77.27,
    ground_y=0.0001,
    blast_left=-255.0,
    blast_right=255.0,
    blast_top=250.0,
    blast_bottom=-123.0,
    ledge_left_x=-77.27,
    ledge_left_y=0.0001,
    ledge_right_x=77.27,
    ledge_right_y=0.0001,
    platforms=(
        Platform(-61.393, -31.725, 30.142, "left"),
        Platform(-19.018, 19.017, 51.425, "top"),
        Platform(31.704, 61.393, 30.142, "right"),
    ),
)

YOSHIS_STORY = StageGeometry(
    name="Yoshi's Story",
    ground_left=-56.0,
    ground_right=56.0,
    ground_y=0.0,
    blast_left=-175.7,
    blast_right=173.6,
    blast_top=168.0,
    blast_bottom=-91.0,
    ledge_left_x=-56.0,
    ledge_left_y=0.0,
    ledge_right_x=56.0,
    ledge_right_y=0.0,
    platforms=(
        Platform(-59.5, -28.0, 23.45, "left"),
        Platform(-15.75, 15.75, 42.0, "top"),
        Platform(28.0, 59.5, 23.45, "right"),
    ),
    has_walls=True,  # Randall side walls
)

FOUNTAIN_OF_DREAMS = StageGeometry(
    name="Fountain of Dreams",
    ground_left=-63.35,
    ground_right=63.35,
    ground_y=0.0,
    blast_left=-198.75,
    blast_right=198.75,
    blast_top=202.5,
    blast_bottom=-146.25,
    ledge_left_x=-63.35,
    ledge_left_y=0.0,
    ledge_right_x=63.35,
    ledge_right_y=0.0,
    platforms=(
        # Note: FoD platforms move! These are approximate center positions
        Platform(-50.5, -21.5, 16.125, "left"),
        Platform(-14.25, 14.25, 42.75, "top"),
        Platform(21.5, 50.5, 16.125, "right"),
    ),
    has_transformations=True,  # Moving platforms
)

POKEMON_STADIUM = StageGeometry(
    name="Pokemon Stadium",
    ground_left=-87.75,
    ground_right=87.75,
    ground_y=0.0,
    blast_left=-230.0,
    blast_right=230.0,
    blast_top=180.0,
    blast_bottom=-111.0,
    ledge_left_x=-87.75,
    ledge_left_y=0.0,
    ledge_right_x=87.75,
    ledge_right_y=0.0,
    platforms=(
        Platform(-55.0, -25.0, 25.0, "left"),
        Platform(25.0, 55.0, 25.0, "right"),
    ),
    has_transformations=True,  # Stage transformations
)


# Mapping from Stage enum to geometry
STAGE_GEOMETRY: dict[Stage, StageGeometry] = {
    Stage.BATTLEFIELD: BATTLEFIELD,
    Stage.FINAL_DESTINATION: FINAL_DESTINATION,
    Stage.DREAM_LAND: DREAMLAND,
    Stage.YOSHIS_STORY: YOSHIS_STORY,
    Stage.FOUNTAIN_OF_DREAMS: FOUNTAIN_OF_DREAMS,
    Stage.POKEMON_STADIUM: POKEMON_STADIUM,
}


def get_stage_geometry(stage: Stage) -> StageGeometry:
    """Get geometry data for a stage."""
    if stage not in STAGE_GEOMETRY:
        raise ValueError(f"Unknown stage: {stage}")
    return STAGE_GEOMETRY[stage]


def calculate_distance(x1: float, y1: float, x2: float, y2: float) -> float:
    """Calculate Euclidean distance between two points."""
    return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
