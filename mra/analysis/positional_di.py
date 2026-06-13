"""Position-aware DI recommendation system.

This module provides:
- Stage position classification (center, corner, ledge, etc.)
- Position-specific DI recommendations
- Survival DI optimization based on location

DI recommendations change based on where you are on stage:
- Center: Standard survival DI (away from kill direction)
- Corner: DI toward center to avoid early side kills
- Near blast zone: Critical survival DI
- Platform: May use platform to tech/survive
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from mra.parsing.stages import StageGeometry


class StagePosition(Enum):
    """Classification of stage position."""
    CENTER = "center"
    LEFT_SIDE = "left_side"
    RIGHT_SIDE = "right_side"
    LEFT_CORNER = "left_corner"
    RIGHT_CORNER = "right_corner"
    LEFT_LEDGE = "left_ledge"
    RIGHT_LEDGE = "right_ledge"
    LEFT_PLATFORM = "left_platform"
    RIGHT_PLATFORM = "right_platform"
    TOP_PLATFORM = "top_platform"
    OFFSTAGE_LEFT = "offstage_left"
    OFFSTAGE_RIGHT = "offstage_right"
    ABOVE_STAGE = "above_stage"


@dataclass
class PositionalDIRecommendation:
    """DI recommendation based on stage position."""
    position: StagePosition
    base_angle: float  # Default optimal angle for the knockback
    recommended_angle: float  # Position-adjusted optimal angle

    # Position context
    near_blast_zone: bool = False
    blast_zone_direction: Optional[str] = None  # Which blast zone is closest

    # Kill thresholds by position
    kills_at_current_position: bool = False
    would_survive_at_center: bool = False

    # Explanation
    explanation: str = ""

    @property
    def position_matters(self) -> bool:
        """Check if position significantly affects DI."""
        angle_diff = abs(self.recommended_angle - self.base_angle)
        if angle_diff > 180:
            angle_diff = 360 - angle_diff
        return angle_diff > 10  # More than 10 degree difference


class PositionalDIAdvisor:
    """Provides position-aware DI recommendations."""

    # Corner threshold (% of stage width from edge)
    CORNER_THRESHOLD = 0.25

    # Near blast zone threshold (distance)
    NEAR_BLAST_THRESHOLD = 30.0

    def __init__(self, stage: Optional[StageGeometry] = None):
        """Initialize advisor with stage geometry.

        Args:
            stage: Stage geometry for position analysis
        """
        self.stage = stage

    def classify_position(self, x: float, y: float) -> StagePosition:
        """Classify position on stage.

        Args:
            x: X position
            y: Y position

        Returns:
            StagePosition classification
        """
        if not self.stage:
            return StagePosition.CENTER

        # Check offstage
        if x < self.stage.ground_left - 5:
            return StagePosition.OFFSTAGE_LEFT
        if x > self.stage.ground_right + 5:
            return StagePosition.OFFSTAGE_RIGHT

        # Check above stage
        if y > self.stage.blast_top * 0.7:
            return StagePosition.ABOVE_STAGE

        # Check ledge positions
        if x <= self.stage.ledge_left_x + 10 and y <= self.stage.ledge_left_y + 10:
            return StagePosition.LEFT_LEDGE
        if x >= self.stage.ledge_right_x - 10 and y <= self.stage.ledge_right_y + 10:
            return StagePosition.RIGHT_LEDGE

        # Check platforms (if stage has them)
        if hasattr(self.stage, 'platforms') and self.stage.platforms:
            for plat in self.stage.platforms:
                if (plat.x_left <= x <= plat.x_right and
                    abs(y - plat.y) < 10):
                    if x < self.stage.stage_center_x - 20:
                        return StagePosition.LEFT_PLATFORM
                    elif x > self.stage.stage_center_x + 20:
                        return StagePosition.RIGHT_PLATFORM
                    else:
                        return StagePosition.TOP_PLATFORM

        # Calculate stage width
        stage_width = self.stage.ground_right - self.stage.ground_left
        corner_distance = stage_width * self.CORNER_THRESHOLD

        # Check corners
        if x <= self.stage.ground_left + corner_distance:
            return StagePosition.LEFT_CORNER
        if x >= self.stage.ground_right - corner_distance:
            return StagePosition.RIGHT_CORNER

        # Check sides (not quite corner but not center)
        center = (self.stage.ground_left + self.stage.ground_right) / 2
        if x < center - stage_width * 0.1:
            return StagePosition.LEFT_SIDE
        if x > center + stage_width * 0.1:
            return StagePosition.RIGHT_SIDE

        return StagePosition.CENTER

    def get_di_recommendation(
        self,
        x: float,
        y: float,
        launch_angle: float,
        knockback_units: float,
        percent: float,
    ) -> PositionalDIRecommendation:
        """Get position-aware DI recommendation.

        Args:
            x: Player X position when hit
            y: Player Y position when hit
            launch_angle: Launch angle in degrees
            knockback_units: Knockback velocity
            percent: Player's damage percent

        Returns:
            PositionalDIRecommendation with optimal DI
        """
        position = self.classify_position(x, y)

        # Calculate base survival DI (perpendicular to launch, away from kill)
        base_angle = self._calculate_base_survival_di(launch_angle)

        # Adjust for position
        recommended_angle, explanation = self._adjust_for_position(
            position, base_angle, launch_angle, x, y
        )

        # Check blast zone proximity
        near_blast, blast_direction = self._check_blast_proximity(x, y, launch_angle)

        # Check kill potential
        kills = self._would_kill(x, y, launch_angle, knockback_units)
        would_survive_center = not self._would_kill(
            0, 0, launch_angle, knockback_units
        )

        return PositionalDIRecommendation(
            position=position,
            base_angle=base_angle,
            recommended_angle=recommended_angle,
            near_blast_zone=near_blast,
            blast_zone_direction=blast_direction,
            kills_at_current_position=kills,
            would_survive_at_center=would_survive_center,
            explanation=explanation,
        )

    def _calculate_base_survival_di(self, launch_angle: float) -> float:
        """Calculate base survival DI angle.

        Survival DI is perpendicular to launch, in the direction
        that takes you away from the nearest blast zone.

        Args:
            launch_angle: Launch angle in degrees

        Returns:
            Optimal survival DI angle
        """
        # Normalize launch angle
        launch = launch_angle % 360

        # For upward launches (45-135), DI horizontally toward center
        if 45 <= launch <= 135:
            # Pure upward = DI toward center (depends on position)
            return 180  # Default: DI left (will be adjusted by position)

        # For rightward launches (315-45 or -45 to 45), DI up
        if launch <= 45 or launch >= 315:
            return 90  # DI up

        # For leftward launches (135-225), DI up
        if 135 <= launch <= 225:
            return 90  # DI up

        # For downward launches (225-315), DI horizontally
        return 0  # DI right

    def _adjust_for_position(
        self,
        position: StagePosition,
        base_angle: float,
        launch_angle: float,
        x: float,
        y: float,
    ) -> tuple[float, str]:
        """Adjust DI angle based on stage position.

        Args:
            position: Classified stage position
            base_angle: Base survival DI angle
            launch_angle: Launch angle
            x: X position
            y: Y position

        Returns:
            (adjusted_angle, explanation)
        """
        if position == StagePosition.CENTER:
            return base_angle, "At center - standard survival DI"

        elif position == StagePosition.LEFT_CORNER:
            # In left corner, bias DI toward center (right)
            if 45 <= launch_angle <= 135:
                # Upward launch - DI right
                return 0, "Left corner - DI toward center to avoid early kill"
            else:
                # Mix of up and right
                return 45, "Left corner - DI up-right toward center"

        elif position == StagePosition.RIGHT_CORNER:
            # In right corner, bias DI toward center (left)
            if 45 <= launch_angle <= 135:
                # Upward launch - DI left
                return 180, "Right corner - DI toward center to avoid early kill"
            else:
                # Mix of up and left
                return 135, "Right corner - DI up-left toward center"

        elif position == StagePosition.LEFT_SIDE:
            # Slightly toward center
            if launch_angle > 90:
                return 0, "Left side - DI toward center"
            return (base_angle + 20) % 360, "Left side - slight center bias"

        elif position == StagePosition.RIGHT_SIDE:
            # Slightly toward center
            if launch_angle < 90:
                return 180, "Right side - DI toward center"
            return (base_angle - 20) % 360, "Right side - slight center bias"

        elif position == StagePosition.LEFT_LEDGE:
            return 45, "Near left ledge - DI up-right to avoid gimp"

        elif position == StagePosition.RIGHT_LEDGE:
            return 135, "Near right ledge - DI up-left to avoid gimp"

        elif position == StagePosition.OFFSTAGE_LEFT:
            return 45, "Offstage left - DI toward stage (up-right)"

        elif position == StagePosition.OFFSTAGE_RIGHT:
            return 135, "Offstage right - DI toward stage (up-left)"

        elif position == StagePosition.ABOVE_STAGE:
            # High up - DI to avoid ceiling
            if launch_angle > 45 and launch_angle < 135:
                # Being launched up while high - DI down-horizontal
                return 315, "High up - DI down to avoid ceiling"
            return base_angle, "Above stage - standard survival DI"

        elif position in [StagePosition.LEFT_PLATFORM,
                          StagePosition.RIGHT_PLATFORM,
                          StagePosition.TOP_PLATFORM]:
            # On platform - may be able to tech
            return base_angle, "On platform - tech if possible, otherwise survival DI"

        return base_angle, "Standard survival DI"

    def _check_blast_proximity(
        self, x: float, y: float, launch_angle: float
    ) -> tuple[bool, Optional[str]]:
        """Check if position is near a blast zone.

        Args:
            x: X position
            y: Y position
            launch_angle: Launch angle

        Returns:
            (is_near, direction)
        """
        if not self.stage:
            return False, None

        distances = {
            "left": x - self.stage.blast_left,
            "right": self.stage.blast_right - x,
            "top": self.stage.blast_top - y,
            "bottom": y - self.stage.blast_bottom,
        }

        closest = min(distances.items(), key=lambda d: d[1])
        is_near = closest[1] < self.NEAR_BLAST_THRESHOLD

        return is_near, closest[0] if is_near else None

    def _would_kill(
        self, x: float, y: float, launch_angle: float, knockback: float
    ) -> bool:
        """Check if knockback would kill from this position.

        Simplified check based on knockback magnitude and direction.

        Args:
            x: X position
            y: Y position
            launch_angle: Launch angle
            knockback: Knockback units

        Returns:
            True if likely to kill
        """
        if not self.stage:
            return False

        # Use trajectory calculator for accurate check
        from mra.analysis.trajectory import TrajectoryCalculator
        calc = TrajectoryCalculator(self.stage)
        traj = calc.calculate_trajectory(knockback, launch_angle, x, y)
        return traj.kills


def get_positional_di_advice(
    x: float,
    y: float,
    launch_angle: float,
    knockback: float,
    percent: float,
    stage_name: str,
) -> PositionalDIRecommendation:
    """Convenience function for position-aware DI advice.

    Args:
        x: Player X position
        y: Player Y position
        launch_angle: Knockback launch angle
        knockback: Knockback units
        percent: Player's damage percent
        stage_name: Stage name for geometry

    Returns:
        PositionalDIRecommendation with optimal DI
    """
    from mra.parsing.stages import STAGE_GEOMETRY
    from mra.parsing.types import Stage

    # Get stage geometry
    try:
        stage_enum = Stage[stage_name.upper().replace(" ", "_")]
        stage_geom = STAGE_GEOMETRY.get(stage_enum)
    except (KeyError, AttributeError):
        stage_geom = None

    advisor = PositionalDIAdvisor(stage_geom)
    return advisor.get_di_recommendation(x, y, launch_angle, knockback, percent)
