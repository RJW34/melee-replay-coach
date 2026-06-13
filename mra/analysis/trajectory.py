"""Trajectory analysis and visualization utilities.

This module provides:
- Trajectory point calculation from knockback data
- Stage position and blast zone analysis
- DI influence visualization data
- Kill zone prediction

The calculator returns launch angle and knockback units.
This module converts that into useful trajectory information.
"""

import math
from dataclasses import dataclass, field
from typing import Optional

from mra.parsing.stages import STAGE_GEOMETRY, StageGeometry


# Melee physics constants
GRAVITY = 0.13  # Gravity acceleration per frame
AIR_FRICTION = 0.02  # Horizontal air friction coefficient
MAX_FALL_SPEED = 2.4  # Terminal velocity

# Knockback decay rate
KNOCKBACK_DECAY = 0.051  # Per frame decay

# Blast zone buffers (characters have some width)
BLAST_BUFFER = 10.0


@dataclass
class TrajectoryPoint:
    """A point along the knockback trajectory."""
    frame: int
    x: float
    y: float
    velocity_x: float
    velocity_y: float


@dataclass
class TrajectoryAnalysis:
    """Complete trajectory analysis result."""
    # Starting position
    start_x: float
    start_y: float

    # Trajectory points
    points: list[TrajectoryPoint] = field(default_factory=list)

    # Kill analysis
    kills: bool = False
    kill_frame: Optional[int] = None
    kill_direction: Optional[str] = None  # "top", "left", "right", "bottom"

    # Stage interaction
    lands_on_stage: bool = False
    landing_frame: Optional[int] = None
    landing_x: Optional[float] = None

    # Peak height reached
    peak_height: float = 0.0
    peak_frame: int = 0

    # DI effectiveness zone
    di_would_save: bool = False  # Would optimal DI prevent kill?
    survival_margin: Optional[float] = None  # Distance from blast zone

    @property
    def total_frames(self) -> int:
        """Total frames in trajectory."""
        return len(self.points)

    @property
    def final_position(self) -> tuple[float, float]:
        """Final position in trajectory."""
        if not self.points:
            return (self.start_x, self.start_y)
        last = self.points[-1]
        return (last.x, last.y)


class TrajectoryCalculator:
    """Calculates knockback trajectories.

    Uses Melee physics to simulate knockback paths based on
    launch angle, knockback units, and stage geometry.
    """

    # Maximum frames to simulate
    MAX_FRAMES = 300

    def __init__(self, stage: Optional[StageGeometry] = None):
        """Initialize trajectory calculator.

        Args:
            stage: Stage geometry for blast zone checks
        """
        self.stage = stage

    def calculate_trajectory(
        self,
        knockback_units: float,
        launch_angle: float,
        start_x: float = 0.0,
        start_y: float = 0.0,
        di_angle: Optional[float] = None,
        gravity: float = GRAVITY,
        fall_speed: float = MAX_FALL_SPEED,
    ) -> TrajectoryAnalysis:
        """Calculate knockback trajectory.

        Args:
            knockback_units: Initial knockback velocity
            launch_angle: Launch angle in degrees (0 = right, 90 = up)
            start_x: Starting X position
            start_y: Starting Y position
            di_angle: DI angle if applied (affects trajectory)
            gravity: Character's gravity
            fall_speed: Character's max fall speed

        Returns:
            TrajectoryAnalysis with full trajectory data
        """
        # Convert launch angle to radians
        angle_rad = math.radians(launch_angle)

        # Apply DI to angle (DI shifts angle up to ~18 degrees)
        if di_angle is not None:
            di_shift = self._calculate_di_shift(launch_angle, di_angle)
            angle_rad = math.radians(launch_angle + di_shift)

        # Calculate initial velocities
        velocity_x = knockback_units * math.cos(angle_rad)
        velocity_y = knockback_units * math.sin(angle_rad)

        # Convert knockback units to velocity
        # In Melee, knockback_units is related to initial frame velocity
        velocity_x *= 0.03  # Conversion factor
        velocity_y *= 0.03

        # Simulate trajectory
        points: list[TrajectoryPoint] = []
        x, y = start_x, start_y
        vx, vy = velocity_x, velocity_y

        peak_height = y
        peak_frame = 0
        kill_frame = None
        kill_direction = None
        landing_frame = None
        landing_x = None

        for frame in range(self.MAX_FRAMES):
            points.append(TrajectoryPoint(
                frame=frame,
                x=x,
                y=y,
                velocity_x=vx,
                velocity_y=vy,
            ))

            # Track peak height
            if y > peak_height:
                peak_height = y
                peak_frame = frame

            # Check blast zones
            if self.stage:
                kill_result = self._check_blast_zones(x, y)
                if kill_result:
                    kill_frame = frame
                    kill_direction = kill_result
                    break

            # Check stage landing
            if y < 0 and self._on_stage(x):
                landing_frame = frame
                landing_x = x
                break

            # Update physics
            # Apply gravity
            vy -= gravity
            vy = max(vy, -fall_speed)  # Cap at terminal velocity

            # Apply air friction (reduces horizontal velocity)
            if abs(vx) > 0.02:
                vx *= (1 - AIR_FRICTION)

            # Update position
            x += vx
            y += vy

            # Decay knockback
            if abs(vx) > 0.1:
                vx *= (1 - KNOCKBACK_DECAY)
            if abs(vy) > 0.1:
                vy *= (1 - KNOCKBACK_DECAY)

        # Calculate survival margin
        survival_margin = None
        if self.stage and not kill_frame:
            final_x, final_y = x, y
            # Distance to nearest blast zone
            margins = [
                self.stage.blast_top - final_y,
                final_x - self.stage.blast_left,
                self.stage.blast_right - final_x,
                final_y - self.stage.blast_bottom,
            ]
            survival_margin = min(margins)

        return TrajectoryAnalysis(
            start_x=start_x,
            start_y=start_y,
            points=points,
            kills=kill_frame is not None,
            kill_frame=kill_frame,
            kill_direction=kill_direction,
            lands_on_stage=landing_frame is not None,
            landing_frame=landing_frame,
            landing_x=landing_x,
            peak_height=peak_height,
            peak_frame=peak_frame,
            survival_margin=survival_margin,
        )

    def compare_di_trajectories(
        self,
        knockback_units: float,
        launch_angle: float,
        start_x: float = 0.0,
        start_y: float = 0.0,
        di_angles: Optional[list[float]] = None,
    ) -> dict[str, TrajectoryAnalysis]:
        """Compare trajectories with different DI angles.

        Args:
            knockback_units: Initial knockback velocity
            launch_angle: Launch angle in degrees
            start_x: Starting X position
            start_y: Starting Y position
            di_angles: List of DI angles to compare (default: no DI, optimal, worst)

        Returns:
            Dict mapping DI description to trajectory analysis
        """
        if di_angles is None:
            # Calculate default DI angles
            # No DI, survival DI, and combo DI
            optimal_survival = self._calculate_optimal_survival_di(launch_angle)
            di_angles = [None, optimal_survival, launch_angle + 180]  # None, survival, worst

        results: dict[str, TrajectoryAnalysis] = {}

        # No DI trajectory
        results["no_di"] = self.calculate_trajectory(
            knockback_units, launch_angle, start_x, start_y, None
        )

        # Optimal survival DI
        if len(di_angles) > 1 and di_angles[1] is not None:
            results["optimal_di"] = self.calculate_trajectory(
                knockback_units, launch_angle, start_x, start_y, di_angles[1]
            )

        # Worst DI (if different)
        if len(di_angles) > 2 and di_angles[2] is not None:
            results["worst_di"] = self.calculate_trajectory(
                knockback_units, launch_angle, start_x, start_y, di_angles[2]
            )

        return results

    def _calculate_di_shift(self, launch_angle: float, di_angle: float) -> float:
        """Calculate angle shift from DI.

        DI perpendicular to launch gives maximum shift (~18 degrees).
        DI parallel to launch gives no shift.

        Args:
            launch_angle: Original launch angle
            di_angle: DI stick angle

        Returns:
            Angle shift in degrees
        """
        MAX_DI_SHIFT = 18.0

        # Calculate perpendicular angle difference
        angle_diff = abs(di_angle - launch_angle) % 360
        if angle_diff > 180:
            angle_diff = 360 - angle_diff

        # DI perpendicular (90 degrees) gives max shift
        perpendicular_factor = abs(math.sin(math.radians(angle_diff)))

        # Determine shift direction
        # DI above launch angle shifts up, below shifts down
        if (di_angle - launch_angle) % 360 < 180:
            return MAX_DI_SHIFT * perpendicular_factor
        else:
            return -MAX_DI_SHIFT * perpendicular_factor

    def _calculate_optimal_survival_di(self, launch_angle: float) -> float:
        """Calculate optimal survival DI angle.

        For upward launches, DI toward stage center (horizontal) is optimal.
        For horizontal launches, DI perpendicular to launch is optimal.

        Args:
            launch_angle: Launch angle in degrees

        Returns:
            Optimal DI angle for survival
        """
        # For most launches, perpendicular DI toward center stage
        if 45 < launch_angle < 135:
            # Mostly upward - DI toward stage center
            return 0 if self.stage else 180  # Assume on right side by default
        elif launch_angle <= 45 or launch_angle >= 315:
            # Right side launch - DI up-left
            return 135
        else:
            # Left side launch - DI up-right
            return 45

    def _check_blast_zones(self, x: float, y: float) -> Optional[str]:
        """Check if position is outside blast zones.

        Returns:
            Kill direction if killed, None otherwise
        """
        if not self.stage:
            return None

        if y > self.stage.blast_top - BLAST_BUFFER:
            return "top"
        if y < self.stage.blast_bottom + BLAST_BUFFER:
            return "bottom"
        if x < self.stage.blast_left + BLAST_BUFFER:
            return "left"
        if x > self.stage.blast_right - BLAST_BUFFER:
            return "right"

        return None

    def _on_stage(self, x: float) -> bool:
        """Check if X position is on stage ground."""
        if not self.stage:
            return False

        return self.stage.ground_left <= x <= self.stage.ground_right


def get_trajectory_for_knockback(
    knockback_units: float,
    launch_angle: float,
    stage_name: str,
    start_x: float = 0.0,
    start_y: float = 0.0,
) -> TrajectoryAnalysis:
    """Convenience function to get trajectory analysis.

    Args:
        knockback_units: Knockback from calculator
        launch_angle: Launch angle from calculator
        stage_name: Stage name for geometry
        start_x: Hit X position
        start_y: Hit Y position

    Returns:
        TrajectoryAnalysis with full path data
    """
    # Get stage geometry
    from mra.parsing.types import Stage
    try:
        stage_enum = Stage[stage_name.upper().replace(" ", "_")]
        stage_geom = STAGE_GEOMETRY.get(stage_enum)
    except (KeyError, AttributeError):
        stage_geom = None

    calculator = TrajectoryCalculator(stage_geom)
    return calculator.calculate_trajectory(
        knockback_units, launch_angle, start_x, start_y
    )
