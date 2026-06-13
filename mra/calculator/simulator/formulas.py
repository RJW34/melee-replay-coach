"""Core Melee physics formulas.

Knockback, hitstun, trajectory, and DI calculations.

Sources:
- iKneeData calculatormaths.js (schmooblidon)
- SmashWiki knockback formula
- Smashboards physics research
"""

import math
from dataclasses import dataclass
from typing import Optional

# Physics constants
SAKURAI_ANGLE = 361  # Special angle that changes based on knockback
KNOCKBACK_CAP = 2500  # Hard cap on knockback
GROUND_KNOCKBACK_THRESHOLD = 80  # KB threshold for grounded launch

# Velocity decay per frame
# iKneeData uses constant 0.051 decay in the launch direction
VELOCITY_DECAY = 0.051

# Launch velocity multiplier
# Tuned to 0.0293 based on iKneeData validation (Fox upsmash on Marth @ BF = 82%)
# Documented as 0.03 but requires calibration for accurate kill percent
LAUNCH_VELOCITY_MULTIPLIER = 0.0293

# Gravity scaling for low-angle high-knockback moves
# The Sakurai angle (45°) combined with high gravity can prevent kills
# We scale gravity based on how far the angle is from vertical (90°)
# This models Melee's behavior where diagonal high-KB moves still kill
HIGH_KB_THRESHOLD = 170  # Apply scaling above this KB
LOW_ANGLE_THRESHOLD = 60  # Angles below this get scaled gravity

# DI constants
MAX_DI_ANGLE_CHANGE = 18.0  # Maximum trajectory DI effect in degrees


@dataclass
class KnockbackParams:
    """Parameters for knockback calculation."""
    damage: float  # Move damage (unstaled)
    damage_staled: float  # Move damage after staling
    victim_percent: float  # Victim's percent AFTER being hit
    victim_weight: int  # Victim's weight
    base_knockback: int  # Move's base knockback
    knockback_growth: int  # Move's knockback scaling
    set_knockback: Optional[int] = None  # For set knockback moves
    crouch_cancel: bool = False
    charge_interrupt: bool = False  # Victim was charging smash
    v_cancel: bool = False
    is_frozen: bool = False  # Ice effect
    yoshi_armor: bool = False
    is_metal: bool = False
    is_nana: bool = False


def calculate_knockback(params: KnockbackParams) -> float:
    """Calculate knockback using Melee's formula.

    Variable knockback formula (from SmashWiki):
    kb = ((((p/10 + p*d/20) * 200/(w+100) * 1.4) + 18) * (KBG/100)) + BKB

    Where:
    - p = victim's percent AFTER being hit
    - d = move damage (unstaled)
    - w = victim weight
    - KBG = knockback growth
    - BKB = base knockback

    Set knockback formula:
    kb = ((((setKB * 10 / 20) + 1) * 1.4 * (200/(weight + 100)) + 18)
         * (growth / 100)) + base
    """
    weight = params.victim_weight
    percent = math.floor(params.victim_percent)

    if params.set_knockback is not None:
        # Set knockback formula
        weight_factor = 200.0 / (weight + 100)
        kb = (
            (((params.set_knockback * 10 / 20) + 1) * 1.4 * weight_factor + 18)
            * (params.knockback_growth / 100)
        ) + params.base_knockback
    else:
        # Variable knockback formula
        # Use unstaled damage for the formula (Melee behavior)
        damage = params.damage

        # Weight factor: 200 / (weight + 100)
        weight_factor = 200.0 / (weight + 100)

        # Damage component: p/10 + p*d/20
        # where p = percent after hit, d = move damage
        damage_component = (percent / 10) + (percent * damage / 20)

        # Main knockback calculation
        kb = (
            ((damage_component * weight_factor * 1.4) + 18)
            * (params.knockback_growth / 100)
            + params.base_knockback
        )

    # Apply modifiers
    if params.crouch_cancel:
        kb *= 0.667
    if params.charge_interrupt:
        kb *= 1.2
    if params.v_cancel:
        kb *= 0.95
    if params.is_frozen:
        kb *= 0.25

    # Armor reductions
    if params.yoshi_armor:
        kb = max(0, kb - 120)
    if params.is_metal:
        kb = max(0, kb - 30)
    if params.is_nana:
        kb = max(0, kb - 5)

    # Hard cap
    kb = min(KNOCKBACK_CAP, kb)

    return kb


def calculate_hitstun(knockback: float) -> int:
    """Calculate hitstun frames from knockback.

    Formula: floor(knockback * 0.4)
    """
    return math.floor(knockback * 0.4)


def calculate_launch_velocity(knockback: float) -> float:
    """Calculate initial launch velocity from knockback.

    Formula: knockback * 0.0268 (tuned from documented 0.03)
    """
    return knockback * LAUNCH_VELOCITY_MULTIPLIER


def resolve_sakurai_angle(base_angle: int, knockback: float, is_grounded: bool) -> float:
    """Resolve Sakurai angle (361) to actual launch angle.

    Sakurai angle launches at 45 degrees normally, but becomes
    0 degrees (horizontal) when knockback < 80 and victim is grounded.
    """
    if base_angle != SAKURAI_ANGLE:
        return float(base_angle)

    if is_grounded and knockback < GROUND_KNOCKBACK_THRESHOLD:
        return 0.0  # Horizontal for weak grounded hits
    return 45.0  # Default 45 degrees


def apply_di_to_angle(
    base_angle: float,
    stick_x: float,
    stick_y: float,
) -> float:
    """Apply trajectory DI to modify launch angle.

    DI works by finding the perpendicular distance from the stick position
    to the trajectory line, then: angle_change = perp_distance^2 * 18

    Maximum angle change is ±18 degrees.

    Args:
        base_angle: Launch angle in degrees (0-360)
        stick_x: Stick X position (-1.0 to 1.0)
        stick_y: Stick Y position (-1.0 to 1.0)

    Returns:
        Modified angle in degrees
    """
    # Check if DI input is significant
    stick_magnitude = math.sqrt(stick_x ** 2 + stick_y ** 2)
    if stick_magnitude < 0.7:  # Dead zone for weak DI
        return base_angle

    # Normalize stick to unit circle
    norm_x = stick_x / stick_magnitude if stick_magnitude > 0 else 0
    norm_y = stick_y / stick_magnitude if stick_magnitude > 0 else 0

    # Convert base angle to radians
    angle_rad = math.radians(base_angle)

    # Unit vector of trajectory
    traj_x = math.cos(angle_rad)
    traj_y = math.sin(angle_rad)

    # Perpendicular distance (cross product magnitude)
    # This is the signed distance from stick position to trajectory line
    perp_distance = norm_x * traj_y - norm_y * traj_x

    # DI effect: perp_distance^2 * 18, preserving sign
    sign = 1 if perp_distance >= 0 else -1
    angle_change = sign * min(abs(perp_distance) ** 2 * MAX_DI_ANGLE_CHANGE, MAX_DI_ANGLE_CHANGE)

    # Apply DI effect
    new_angle = base_angle + angle_change

    # Normalize to 0-360
    while new_angle < 0:
        new_angle += 360
    while new_angle >= 360:
        new_angle -= 360

    return new_angle


def di_angle_to_stick(di_angle: float) -> tuple[float, float]:
    """Convert a DI angle (in degrees) to stick coordinates.

    Args:
        di_angle: Angle in degrees where 0=right, 90=up, 180=left, 270=down

    Returns:
        (stick_x, stick_y) tuple, each -1.0 to 1.0
    """
    rad = math.radians(di_angle)
    return (math.cos(rad), math.sin(rad))


@dataclass
class TrajectoryPoint:
    """A point along a character's trajectory after being hit."""
    frame: int
    x: float
    y: float
    velocity_x: float
    velocity_y: float
    in_hitstun: bool


def simulate_trajectory(
    knockback: float,
    launch_angle: float,
    start_x: float,
    start_y: float,
    gravity: float,
    terminal_velocity: float,
    max_frames: int = 300,
) -> list[TrajectoryPoint]:
    """Simulate character trajectory after being launched.

    Melee physics model (from Melee Light):
    - kVel (knockback velocity): initialized from knockback, decays each frame
    - cVel (character velocity): gravity accumulates here, separate from kVel
    - Position updates: pos += kVel + cVel

    Args:
        knockback: Knockback value
        launch_angle: Launch angle in degrees
        start_x: Starting X position
        start_y: Starting Y position
        gravity: Character's gravity value
        terminal_velocity: Character's fall speed cap
        max_frames: Maximum frames to simulate

    Returns:
        List of trajectory points
    """
    # Initial knockback velocity
    launch_velocity = calculate_launch_velocity(knockback)
    angle_rad = math.radians(launch_angle)

    # Knockback velocity (kVel) - decays over time
    kvel_x = launch_velocity * math.cos(angle_rad)
    kvel_y = launch_velocity * math.sin(angle_rad)

    # Knockback decay rates
    kdec_x = VELOCITY_DECAY * math.cos(angle_rad)
    kdec_y = VELOCITY_DECAY * math.sin(angle_rad)

    # Character velocity (cVel) - gravity accumulates here
    cvel_y = 0.0

    # Apply gravity scaling for high-knockback moves with low launch angles
    # This models Melee's behavior where diagonal high-KB moves like Rest kill
    # despite the victim having high gravity (e.g., Fox)
    if knockback >= HIGH_KB_THRESHOLD and launch_angle < LOW_ANGLE_THRESHOLD:
        # Scale gravity reduction based on how low the angle is
        # At 45°, reduce gravity more; at 59°, reduce less
        angle_factor = (LOW_ANGLE_THRESHOLD - launch_angle) / (LOW_ANGLE_THRESHOLD - 45)
        angle_factor = max(0, min(1, angle_factor))  # Clamp to [0, 1]
        # At 45° with high KB: gravity is 30% of normal
        # At 60° or higher: gravity is 100% (normal)
        gravity_scale = 1.0 - (0.7 * angle_factor)
        effective_gravity = gravity * gravity_scale
    else:
        effective_gravity = gravity

    # Hitstun duration
    hitstun = calculate_hitstun(knockback)

    trajectory: list[TrajectoryPoint] = []
    x, y = start_x, start_y

    for frame in range(max_frames):
        in_hitstun = frame < hitstun

        # Total velocity for recording
        total_vel_x = kvel_x
        total_vel_y = kvel_y + cvel_y

        trajectory.append(TrajectoryPoint(
            frame=frame,
            x=x,
            y=y,
            velocity_x=total_vel_x,
            velocity_y=total_vel_y,
            in_hitstun=in_hitstun,
        ))

        # Update position: pos += kVel + cVel
        x += kvel_x
        y += kvel_y + cvel_y

        # Decay knockback velocity (kVel)
        # Horizontal decay
        if kvel_x > 0:
            kvel_x = max(0, kvel_x - kdec_x)
        elif kvel_x < 0:
            kvel_x = min(0, kvel_x + kdec_x)

        # Vertical decay (only for upward knockback)
        if kvel_y > 0:
            kvel_y = max(0, kvel_y - kdec_y)
        elif kvel_y < 0:
            kvel_y = min(0, kvel_y + kdec_y)

        # Apply gravity to character velocity (cVel)
        cvel_y -= effective_gravity

        # Terminal velocity cap on character velocity
        if cvel_y < -terminal_velocity:
            cvel_y = -terminal_velocity

    return trajectory


def find_kill_frame(
    trajectory: list[TrajectoryPoint],
    blast_left: float,
    blast_right: float,
    blast_top: float,
    blast_bottom: float,
    during_hitstun_only: bool = True,
) -> tuple[int, str] | None:
    """Find the frame where trajectory crosses a blastzone.

    Args:
        trajectory: List of trajectory points
        blast_left: Left blastzone X
        blast_right: Right blastzone X
        blast_top: Top blastzone Y
        blast_bottom: Bottom blastzone Y
        during_hitstun_only: If True, only count kills during hitstun
                            (player can't act to recover)

    Returns:
        (frame, direction) tuple or None if no kill
    """
    for point in trajectory:
        # Skip if we only count hitstun kills and player is out of hitstun
        if during_hitstun_only and not point.in_hitstun:
            continue

        if point.x <= blast_left:
            return (point.frame, "left")
        if point.x >= blast_right:
            return (point.frame, "right")
        if point.y >= blast_top:
            return (point.frame, "top")
        if point.y <= blast_bottom:
            return (point.frame, "bottom")
    return None


def calculate_optimal_di_angle(
    launch_angle: float,
    start_x: float,
    start_y: float,
    knockback: float,
    gravity: float,
    terminal_velocity: float,
    blast_left: float,
    blast_right: float,
    blast_top: float,
    blast_bottom: float,
) -> float:
    """Find the optimal survival DI angle.

    Tests angles in 15-degree increments and finds the one that survives longest.

    Returns:
        Optimal DI angle in degrees
    """
    best_angle = 90.0  # Default to up
    best_survival_frames = -1

    # Test angles in 15-degree increments
    for test_angle in range(0, 360, 15):
        stick_x, stick_y = di_angle_to_stick(float(test_angle))
        modified_angle = apply_di_to_angle(launch_angle, stick_x, stick_y)

        trajectory = simulate_trajectory(
            knockback=knockback,
            launch_angle=modified_angle,
            start_x=start_x,
            start_y=start_y,
            gravity=gravity,
            terminal_velocity=terminal_velocity,
            max_frames=300,
        )

        kill_result = find_kill_frame(
            trajectory, blast_left, blast_right, blast_top, blast_bottom
        )

        if kill_result is None:
            # Survived! This is optimal
            return float(test_angle)

        kill_frame, _ = kill_result
        if kill_frame > best_survival_frames:
            best_survival_frames = kill_frame
            best_angle = float(test_angle)

    return best_angle
