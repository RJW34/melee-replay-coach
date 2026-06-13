"""Native calculator implementation using local physics simulation.

Replaces browser automation with direct formula calculations.
No network or Playwright dependency required.
"""

import math
from typing import Optional

from mra.parsing.stages import get_stage_geometry, STAGE_GEOMETRY
from mra.parsing.types import Stage as ParsingStage

from .interface import CalculatorInterface
from .models import (
    CalculatorQuery,
    Character,
    DIComparisonResult,
    KillPercentResult,
    KnockbackResult,
    Stage,
    grade_di,
)
from .simulator.formulas import (
    KnockbackParams,
    calculate_knockback,
    calculate_hitstun,
    calculate_launch_velocity,
    resolve_sakurai_angle,
    apply_di_to_angle,
    di_angle_to_stick,
    simulate_trajectory,
    find_kill_frame,
    calculate_optimal_di_angle,
)
from .simulator.character_data import (
    get_character_weight,
    get_character_attributes,
)
from .simulator.move_data import (
    get_hitbox_data,
    get_available_moves,
    normalize_move_name,
)


# Stage enum mapping between calculator and parsing modules
STAGE_MAP: dict[Stage, ParsingStage] = {
    Stage.BATTLEFIELD: ParsingStage.BATTLEFIELD,
    Stage.FINAL_DESTINATION: ParsingStage.FINAL_DESTINATION,
    Stage.YOSHIS_STORY: ParsingStage.YOSHIS_STORY,
    Stage.FOUNTAIN_OF_DREAMS: ParsingStage.FOUNTAIN_OF_DREAMS,
    Stage.DREAMLAND: ParsingStage.DREAM_LAND,
    Stage.POKEMON_STADIUM: ParsingStage.POKEMON_STADIUM,
}


class NativeCalculator(CalculatorInterface):
    """Calculator using native physics simulation.

    Uses Melee's knockback formulas directly instead of browser automation.

    Benefits:
    - No network dependency
    - No Playwright/browser required
    - Sub-millisecond query times
    - Fully offline capable
    """

    def __init__(self, pal_version: bool = False):
        """Initialize the native calculator.

        Args:
            pal_version: Use PAL version character weights
        """
        self._pal_version = pal_version
        self._available = True

    def is_available(self) -> bool:
        """Native calculator is always available."""
        return self._available

    def can_be_used(self) -> bool:
        """Native calculator can always be used."""
        return True

    async def query(self, query: CalculatorQuery) -> KnockbackResult | None:
        """Calculate knockback for a specific hit.

        Args:
            query: Query parameters

        Returns:
            KnockbackResult with knockback, hitstun, trajectory, kill info
        """
        # Get hitbox data for the move
        hitbox = get_hitbox_data(query.attacker, query.move)
        if hitbox is None:
            return None

        # Get character weight
        victim_weight = get_character_weight(query.victim, self._pal_version)

        # Get victim attributes for trajectory
        try:
            victim_attrs = get_character_attributes(query.victim)
        except KeyError:
            return None

        # Build knockback params
        kb_params = KnockbackParams(
            damage=hitbox.damage,
            damage_staled=hitbox.damage,  # Assume no staling for calculator
            victim_percent=query.percent + hitbox.damage,  # After hit
            victim_weight=victim_weight,
            base_knockback=hitbox.base_knockback,
            knockback_growth=hitbox.knockback_growth,
            set_knockback=hitbox.set_knockback,
            crouch_cancel=query.crouch_cancel,
            v_cancel=query.v_cancel,
        )

        # Calculate knockback
        knockback = calculate_knockback(kb_params)

        # Resolve launch angle (handle Sakurai angle)
        base_angle = resolve_sakurai_angle(
            hitbox.angle,
            knockback,
            is_grounded=True,  # Assume grounded for calculator
        )

        # Apply DI if specified
        if query.di_angle is not None:
            stick_x, stick_y = di_angle_to_stick(query.di_angle)
            # Scale by DI strength
            stick_x *= query.di_strength
            stick_y *= query.di_strength
            launch_angle = apply_di_to_angle(base_angle, stick_x, stick_y)
        else:
            launch_angle = base_angle

        # Calculate hitstun
        hitstun = calculate_hitstun(knockback)

        # Get stage geometry for kill detection
        parsing_stage = STAGE_MAP.get(query.stage)
        if parsing_stage is None:
            return None

        stage_geo = get_stage_geometry(parsing_stage)

        # Simulate trajectory from center stage
        trajectory = simulate_trajectory(
            knockback=knockback,
            launch_angle=launch_angle,
            start_x=0,  # Center stage
            start_y=0,
            gravity=victim_attrs.gravity,
            terminal_velocity=victim_attrs.terminal_velocity,
            max_frames=300,
        )

        # Check for kill
        kill_result = find_kill_frame(
            trajectory,
            stage_geo.blast_left,
            stage_geo.blast_right,
            stage_geo.blast_top,
            stage_geo.blast_bottom,
        )

        kills = kill_result is not None
        kill_direction = kill_result[1] if kill_result else None

        # Extract trajectory points for result
        traj_points = [(p.x, p.y) for p in trajectory[:60]]  # First 60 frames

        return KnockbackResult(
            query=query,
            knockback_units=knockback,
            launch_angle=launch_angle,
            hitstun_frames=hitstun,
            kills=kills,
            kill_direction=kill_direction,
            trajectory=traj_points,
        )

    async def find_kill_percent(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: float | None = None,
    ) -> KillPercentResult | None:
        """Find the minimum percent at which a move kills.

        Uses binary search to find kill percent efficiently.
        """
        # Get hitbox data
        hitbox = get_hitbox_data(attacker, move)
        if hitbox is None:
            return None

        # Binary search for kill percent (no DI)
        kill_no_di = await self._binary_search_kill_percent(
            attacker, victim, move, stage, di_angle=None
        )

        # Find optimal DI angle
        optimal_di = await self.get_optimal_di(
            attacker, victim, move, kill_no_di or 100, stage
        )

        # Binary search for kill percent with optimal DI
        if optimal_di is not None:
            kill_optimal_di = await self._binary_search_kill_percent(
                attacker, victim, move, stage, di_angle=optimal_di
            )
        else:
            kill_optimal_di = kill_no_di

        return KillPercentResult(
            attacker=attacker,
            victim=victim,
            move=normalize_move_name(move),
            stage=stage,
            kill_percent_no_di=kill_no_di if kill_no_di is not None else 999,
            kill_percent_optimal_di=kill_optimal_di if kill_optimal_di is not None else 999,
            optimal_di_angle=optimal_di or 90.0,
        )

    async def _binary_search_kill_percent(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        stage: Stage,
        di_angle: float | None,
        low: int = 0,
        high: int = 300,
    ) -> int | None:
        """Binary search to find minimum kill percent."""
        result_percent = None

        while low <= high:
            mid = (low + high) // 2

            query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=mid,
                stage=stage,
                di_angle=di_angle,
            )

            result = await self.query(query)
            if result is None:
                return None

            if result.kills:
                result_percent = mid
                high = mid - 1
            else:
                low = mid + 1

        return result_percent

    async def get_optimal_di(
        self,
        attacker: Character,
        victim: Character,
        move: str,
        percent: int,
        stage: Stage,
    ) -> float | None:
        """Find the optimal survival DI angle."""
        # Get hitbox data
        hitbox = get_hitbox_data(attacker, move)
        if hitbox is None:
            return None

        # Get character data
        victim_weight = get_character_weight(victim, self._pal_version)
        try:
            victim_attrs = get_character_attributes(victim)
        except KeyError:
            return None

        # Calculate knockback at this percent
        kb_params = KnockbackParams(
            damage=hitbox.damage,
            damage_staled=hitbox.damage,
            victim_percent=percent + hitbox.damage,
            victim_weight=victim_weight,
            base_knockback=hitbox.base_knockback,
            knockback_growth=hitbox.knockback_growth,
            set_knockback=hitbox.set_knockback,
        )
        knockback = calculate_knockback(kb_params)

        # Get launch angle
        launch_angle = resolve_sakurai_angle(hitbox.angle, knockback, True)

        # Get stage geometry
        parsing_stage = STAGE_MAP.get(stage)
        if parsing_stage is None:
            return None
        stage_geo = get_stage_geometry(parsing_stage)

        # Find optimal DI
        optimal = calculate_optimal_di_angle(
            launch_angle=launch_angle,
            start_x=0,
            start_y=0,
            knockback=knockback,
            gravity=victim_attrs.gravity,
            terminal_velocity=victim_attrs.terminal_velocity,
            blast_left=stage_geo.blast_left,
            blast_right=stage_geo.blast_right,
            blast_top=stage_geo.blast_top,
            blast_bottom=stage_geo.blast_bottom,
        )

        return optimal

    async def compare_di(
        self,
        query: CalculatorQuery,
        actual_di_angle: float,
    ) -> DIComparisonResult | None:
        """Compare actual DI to optimal and grade it."""
        # Get result with actual DI
        actual_query = CalculatorQuery(
            attacker=query.attacker,
            victim=query.victim,
            move=query.move,
            percent=query.percent,
            stage=query.stage,
            di_angle=actual_di_angle,
            di_strength=query.di_strength,
            crouch_cancel=query.crouch_cancel,
            v_cancel=query.v_cancel,
        )
        actual_result = await self.query(actual_query)
        if actual_result is None:
            return None

        # Get optimal DI angle
        optimal_angle = await self.get_optimal_di(
            query.attacker, query.victim, query.move, query.percent, query.stage
        )
        if optimal_angle is None:
            return None

        # Get result with optimal DI
        optimal_query = CalculatorQuery(
            attacker=query.attacker,
            victim=query.victim,
            move=query.move,
            percent=query.percent,
            stage=query.stage,
            di_angle=optimal_angle,
            di_strength=1.0,
        )
        optimal_result = await self.query(optimal_query)
        if optimal_result is None:
            return None

        # Calculate survival difference
        # (positive = optimal survives longer)
        if actual_result.kills and not optimal_result.kills:
            survival_diff = 100  # Major difference
        elif not actual_result.kills and optimal_result.kills:
            survival_diff = -100  # Actual was somehow better (edge case)
        elif actual_result.kills and optimal_result.kills:
            # Both kill - no survival difference
            survival_diff = 0
        else:
            # Neither kills - no survival difference
            survival_diff = 0

        # Grade the DI
        grade, explanation = grade_di(actual_di_angle, optimal_angle, survival_diff)

        return DIComparisonResult(
            actual_di_angle=actual_di_angle,
            optimal_di_angle=optimal_angle,
            actual_kills=actual_result.kills,
            optimal_would_kill=optimal_result.kills,
            survival_percent_diff=survival_diff,
            di_grade=grade,
            grade_explanation=explanation,
        )

    async def get_kill_moves(
        self,
        attacker: Character,
        victim: Character,
        percent: int,
        stage: Stage,
    ) -> list[str]:
        """Get list of moves that would kill at this percent."""
        kill_moves = []
        available = get_available_moves(attacker)

        for move in available:
            query = CalculatorQuery(
                attacker=attacker,
                victim=victim,
                move=move,
                percent=percent,
                stage=stage,
            )
            result = await self.query(query)
            if result and result.kills:
                kill_moves.append(move)

        return kill_moves


# Convenience function to create a native calculator
def create_native_calculator(pal_version: bool = False) -> NativeCalculator:
    """Create a NativeCalculator instance.

    Args:
        pal_version: Use PAL version weights

    Returns:
        Configured NativeCalculator
    """
    return NativeCalculator(pal_version=pal_version)
