"""Tests for the NativeCalculator implementation."""

import pytest
from mra.calculator import (
    NativeCalculator,
    CalculatorQuery,
    Character,
    Stage,
    create_native_calculator,
)
from mra.calculator.simulator.formulas import (
    calculate_knockback,
    calculate_hitstun,
    KnockbackParams,
    resolve_sakurai_angle,
    apply_di_to_angle,
)
from mra.calculator.simulator.character_data import (
    get_character_weight,
    get_character_attributes,
    NTSC_WEIGHTS,
)
from mra.calculator.simulator.move_data import (
    get_hitbox_data,
    normalize_move_name,
)


# Mirrored from tests/calculator/test_known_values.py and the standalone
# ikneedatacalculator reference. These are broad community ranges, not exact
# browser/native parity claims.
KNOWN_KILL_PERCENT_RANGES = [
    (Character.FOX, Character.MARTH, "usmash", Stage.BATTLEFIELD, 65, 80),
    (Character.FOX, Character.FOX, "usmash", Stage.BATTLEFIELD, 70, 85),
    (Character.FOX, Character.JIGGLYPUFF, "usmash", Stage.BATTLEFIELD, 50, 65),
    (Character.MARTH, Character.FOX, "fsmash", Stage.FINAL_DESTINATION, 70, 90),
    (Character.CAPTAIN_FALCON, Character.FOX, "fair", Stage.FINAL_DESTINATION, 75, 95),
]


class TestKnockbackFormula:
    """Test the knockback calculation formula."""

    def test_basic_knockback(self):
        """Test knockback calculation with basic parameters."""
        params = KnockbackParams(
            damage=18,
            damage_staled=18,
            victim_percent=86,  # 68% + 18 damage
            victim_weight=87,   # Marth
            base_knockback=35,
            knockback_growth=110,
        )
        kb = calculate_knockback(params)
        # Fox upsmash on Marth at 68% produces ~196 KB
        # (Verified against SmashWiki knockback formula)
        assert 193 < kb < 200

    def test_crouch_cancel_reduces_knockback(self):
        """Test that crouch cancel reduces knockback by 0.667."""
        base_params = KnockbackParams(
            damage=10,
            damage_staled=10,
            victim_percent=50,
            victim_weight=100,
            base_knockback=30,
            knockback_growth=100,
        )
        cc_params = KnockbackParams(
            damage=10,
            damage_staled=10,
            victim_percent=50,
            victim_weight=100,
            base_knockback=30,
            knockback_growth=100,
            crouch_cancel=True,
        )

        base_kb = calculate_knockback(base_params)
        cc_kb = calculate_knockback(cc_params)

        assert abs(cc_kb / base_kb - 0.667) < 0.01

    def test_hitstun_calculation(self):
        """Test hitstun = floor(KB * 0.4)."""
        assert calculate_hitstun(100) == 40
        assert calculate_hitstun(225) == 90
        assert calculate_hitstun(50) == 20


class TestCharacterData:
    """Test character attribute data."""

    def test_all_characters_have_weights(self):
        """Ensure all tournament characters have weights defined."""
        tournament_chars = [
            Character.FOX, Character.FALCO, Character.MARTH,
            Character.SHEIK, Character.JIGGLYPUFF, Character.PEACH,
            Character.CAPTAIN_FALCON, Character.ICE_CLIMBERS,
        ]
        for char in tournament_chars:
            weight = get_character_weight(char)
            assert 50 < weight < 150, f"{char} weight {weight} out of range"

    def test_fox_weight(self):
        """Fox should weigh 75."""
        assert get_character_weight(Character.FOX) == 75

    def test_marth_weight(self):
        """Marth should weigh 87."""
        assert get_character_weight(Character.MARTH) == 87

    def test_character_attributes(self):
        """Test character attributes are accessible."""
        fox = get_character_attributes(Character.FOX)
        assert fox.gravity == 0.23
        assert fox.terminal_velocity == 2.8


class TestMoveData:
    """Test move/hitbox data."""

    def test_fox_upsmash_data(self):
        """Test Fox upsmash hitbox data (SmashWiki verified - BK=30, KS=112)."""
        hitbox = get_hitbox_data(Character.FOX, "up_smash")
        assert hitbox is not None
        assert hitbox.damage == 18
        assert hitbox.angle == 80
        # BK=30 (Base Knockback), KS=112 (Knockback Scaling/Growth)
        assert hitbox.knockback_growth == 112
        assert hitbox.base_knockback == 30

    def test_move_aliases(self):
        """Test move name aliases work."""
        assert normalize_move_name("fsmash") == "forward_smash"
        assert normalize_move_name("usmash") == "up_smash"
        assert normalize_move_name("nair") == "neutral_air"
        assert normalize_move_name("knee") == "forward_air"

    def test_rest_data(self):
        """Test Puff rest data (FightCore verified)."""
        rest = get_hitbox_data(Character.JIGGLYPUFF, "down_special")
        assert rest is not None
        assert rest.damage == 28
        assert rest.base_knockback == 78
        assert rest.knockback_growth == 120


class TestAngleHandling:
    """Test angle resolution and DI."""

    def test_sakurai_angle_high_kb(self):
        """Sakurai angle (361) resolves to 45 at high KB."""
        angle = resolve_sakurai_angle(361, 100, is_grounded=True)
        assert angle == 45.0

    def test_sakurai_angle_low_kb(self):
        """Sakurai angle (361) resolves to 0 at low KB when grounded."""
        angle = resolve_sakurai_angle(361, 50, is_grounded=True)
        assert angle == 0.0

    def test_normal_angle_unchanged(self):
        """Non-Sakurai angles pass through unchanged."""
        assert resolve_sakurai_angle(80, 100, True) == 80.0
        assert resolve_sakurai_angle(45, 100, True) == 45.0

    def test_di_perpendicular_max_effect(self):
        """DI perpendicular to trajectory has max effect."""
        # 80 degree launch, DI at 170 (perpendicular)
        # Perpendicular would be 80 + 90 = 170 or 80 - 90 = -10
        new_angle = apply_di_to_angle(80, -1.0, 0.0)  # DI left (180 deg)
        # Should shift towards lower angles
        assert new_angle != 80.0


class TestNativeCalculator:
    """Test the NativeCalculator class."""

    @pytest.fixture
    def calc(self):
        """Create a NativeCalculator instance."""
        return NativeCalculator()

    def test_is_available(self, calc):
        """Native calculator is always available."""
        assert calc.is_available()
        assert calc.can_be_used()

    @pytest.mark.asyncio
    async def test_query_fox_upsmash(self, calc):
        """Test querying Fox upsmash."""
        # At 95%, knockback is high enough to reliably kill from center stage
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=95,
            stage=Stage.BATTLEFIELD,
        )
        result = await calc.query(query)

        assert result is not None
        assert result.knockback_units > 225  # High knockback at 95%
        assert result.launch_angle == 80.0
        assert result.hitstun_frames > 90
        assert result.kills is True
        assert result.kill_direction == "top"

    @pytest.mark.asyncio
    async def test_query_returns_none_for_unknown_move(self, calc):
        """Unknown moves return None."""
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="unknown_move",
            percent=50,
            stage=Stage.BATTLEFIELD,
        )
        result = await calc.query(query)
        assert result is None

    @pytest.mark.asyncio
    async def test_find_kill_percent(self, calc):
        """Test finding kill percent."""
        result = await calc.find_kill_percent(
            Character.FOX,
            Character.MARTH,
            "up_smash",
            Stage.BATTLEFIELD,
        )

        assert result is not None
        assert result.kill_percent_no_di < 100
        assert result.kill_percent_optimal_di >= result.kill_percent_no_di

    @pytest.mark.parametrize(
        "attacker,victim,move,stage,expected_min,expected_max",
        KNOWN_KILL_PERCENT_RANGES,
        ids=[
            f"{attacker.value}_vs_{victim.value}_{move}_{stage.value}"
            for attacker, victim, move, stage, _, _ in KNOWN_KILL_PERCENT_RANGES
        ],
    )
    @pytest.mark.asyncio
    async def test_native_known_kill_percent_ranges(
        self,
        calc,
        attacker,
        victim,
        move,
        stage,
        expected_min,
        expected_max,
    ):
        """Native backend stays within broad known-value ranges offline."""
        result = await calc.find_kill_percent(attacker, victim, move, stage)

        assert result is not None
        tolerance = 10
        assert (expected_min - tolerance) <= result.kill_percent_no_di <= (
            expected_max + tolerance
        ), (
            f"Native kill percent {result.kill_percent_no_di}% outside "
            f"[{expected_min}, {expected_max}] for {attacker} {move} vs "
            f"{victim} on {stage}"
        )

    @pytest.mark.asyncio
    async def test_rest_kills_early(self, calc):
        """Rest should kill Fox under 15% from center stage.

        SmashWiki: Rest "is capable of KOing most characters under 15%
        from center stage (on tournament legal stages)."

        Fox's high gravity (0.23) means he survives slightly longer than
        floatier characters, but still dies around 9% from center BF.
        """
        result = await calc.find_kill_percent(
            Character.JIGGLYPUFF,
            Character.FOX,
            "down_special",
            Stage.BATTLEFIELD,
        )

        assert result is not None
        assert result.kill_percent_no_di < 15  # Fox dies around 9%

    @pytest.mark.asyncio
    async def test_compare_di(self, calc):
        """Test DI comparison grading."""
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="up_smash",
            percent=80,
            stage=Stage.BATTLEFIELD,
        )

        # Get optimal DI first
        optimal_angle = await calc.get_optimal_di(
            Character.FOX, Character.MARTH, "up_smash", 80, Stage.BATTLEFIELD
        )

        # Test with clearly suboptimal DI (opposite of optimal)
        bad_angle = (optimal_angle + 180) % 360 if optimal_angle is not None else 180.0
        result = await calc.compare_di(query, bad_angle)

        assert result is not None
        # Opposite DI should get a poor grade
        assert result.di_grade in ["C", "D", "F"]

    @pytest.mark.asyncio
    async def test_get_kill_moves(self, calc):
        """Test getting kill moves at high percent."""
        kills = await calc.get_kill_moves(
            Character.FOX,
            Character.MARTH,
            150,
            Stage.BATTLEFIELD,
        )

        assert len(kills) > 0
        assert "up_smash" in kills


class TestCreateNativeCalculator:
    """Test the factory function."""

    def test_create_default(self):
        """Test creating a default calculator."""
        calc = create_native_calculator()
        assert isinstance(calc, NativeCalculator)
        assert calc.is_available()

    def test_create_pal(self):
        """Test creating a PAL version calculator."""
        calc = create_native_calculator(pal_version=True)
        assert isinstance(calc, NativeCalculator)
