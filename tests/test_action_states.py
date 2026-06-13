"""Tests for action state system."""

import pytest

from mra.parsing.action_states import (
    ActionState,
    ACTIONABLE_STATES,
    AERIAL_ATTACK_STATES,
    ALL_ATTACK_STATES,
    DAMAGE_STATES,
    HITSTUN_STATES,
    LANDING_LAG_STATES,
    LEDGE_STATES,
    ROLL_STATES,
    TUMBLE_STATES,
    get_aerial_for_landing,
    get_aerial_name,
    is_actionable,
    is_attacking,
    is_grabbed,
    is_in_hitstun,
    is_on_ledge,
    is_shielding,
)


class TestActionStateEnum:
    """Tests for ActionState enum values."""

    def test_wait_state(self):
        """Test wait state value."""
        assert ActionState.WAIT == 14

    def test_aerial_states(self):
        """Test aerial attack state values."""
        assert ActionState.ATTACK_AIR_N == 64
        assert ActionState.ATTACK_AIR_F == 65
        assert ActionState.ATTACK_AIR_B == 66
        assert ActionState.ATTACK_AIR_HI == 67
        assert ActionState.ATTACK_AIR_LW == 68

    def test_landing_states(self):
        """Test landing lag state values."""
        assert ActionState.LANDING_AIR_N == 69
        assert ActionState.LANDING_AIR_F == 70
        assert ActionState.LANDING_AIR_B == 71
        assert ActionState.LANDING_AIR_HI == 72
        assert ActionState.LANDING_AIR_LW == 73

    def test_damage_states(self):
        """Test damage/hitstun state values."""
        assert ActionState.DAMAGE_HI_1 == 74
        assert ActionState.DAMAGE_FALL == 91  # Tumble

    def test_ledge_states(self):
        """Test ledge state values."""
        assert ActionState.CLIFF_CATCH == 252
        assert ActionState.CLIFF_WAIT == 253


class TestStateCategories:
    """Tests for state category sets."""

    def test_aerial_attack_states_complete(self):
        """Test all aerials are in AERIAL_ATTACK_STATES."""
        assert ActionState.ATTACK_AIR_N in AERIAL_ATTACK_STATES
        assert ActionState.ATTACK_AIR_F in AERIAL_ATTACK_STATES
        assert ActionState.ATTACK_AIR_B in AERIAL_ATTACK_STATES
        assert ActionState.ATTACK_AIR_HI in AERIAL_ATTACK_STATES
        assert ActionState.ATTACK_AIR_LW in AERIAL_ATTACK_STATES
        assert len(AERIAL_ATTACK_STATES) == 5

    def test_landing_lag_states_complete(self):
        """Test all landing lags are in LANDING_LAG_STATES."""
        assert ActionState.LANDING_AIR_N in LANDING_LAG_STATES
        assert ActionState.LANDING_AIR_F in LANDING_LAG_STATES
        assert ActionState.LANDING_AIR_B in LANDING_LAG_STATES
        assert ActionState.LANDING_AIR_HI in LANDING_LAG_STATES
        assert ActionState.LANDING_AIR_LW in LANDING_LAG_STATES
        assert len(LANDING_LAG_STATES) == 5

    def test_hitstun_includes_tumble(self):
        """Test HITSTUN_STATES includes tumble."""
        assert ActionState.DAMAGE_FALL in HITSTUN_STATES
        assert TUMBLE_STATES.issubset(HITSTUN_STATES)

    def test_actionable_states(self):
        """Test common actionable states."""
        assert ActionState.WAIT in ACTIONABLE_STATES
        assert ActionState.WALK_SLOW in ACTIONABLE_STATES
        assert ActionState.DASH in ACTIONABLE_STATES
        assert ActionState.FALL in ACTIONABLE_STATES

    def test_not_actionable_when_attacking(self):
        """Test attack states are not actionable."""
        for state in ALL_ATTACK_STATES:
            assert state not in ACTIONABLE_STATES

    def test_not_actionable_when_in_hitstun(self):
        """Test hitstun states are not actionable."""
        for state in HITSTUN_STATES:
            assert state not in ACTIONABLE_STATES


class TestUtilityFunctions:
    """Tests for action state utility functions."""

    def test_get_aerial_for_landing(self):
        """Test aerial lookup from landing state."""
        assert get_aerial_for_landing(ActionState.LANDING_AIR_N) == ActionState.ATTACK_AIR_N
        assert get_aerial_for_landing(ActionState.LANDING_AIR_F) == ActionState.ATTACK_AIR_F
        assert get_aerial_for_landing(ActionState.LANDING_AIR_B) == ActionState.ATTACK_AIR_B
        assert get_aerial_for_landing(ActionState.LANDING_AIR_HI) == ActionState.ATTACK_AIR_HI
        assert get_aerial_for_landing(ActionState.LANDING_AIR_LW) == ActionState.ATTACK_AIR_LW

    def test_get_aerial_for_landing_invalid(self):
        """Test aerial lookup returns None for non-landing states."""
        assert get_aerial_for_landing(ActionState.WAIT) is None
        assert get_aerial_for_landing(ActionState.LANDING) is None

    def test_get_aerial_name(self):
        """Test aerial name lookup."""
        assert get_aerial_name(ActionState.ATTACK_AIR_N) == "nair"
        assert get_aerial_name(ActionState.ATTACK_AIR_F) == "fair"
        assert get_aerial_name(ActionState.ATTACK_AIR_B) == "bair"
        assert get_aerial_name(ActionState.ATTACK_AIR_HI) == "uair"
        assert get_aerial_name(ActionState.ATTACK_AIR_LW) == "dair"

    def test_get_aerial_name_invalid(self):
        """Test aerial name returns None for non-aerial states."""
        assert get_aerial_name(ActionState.WAIT) is None

    def test_is_in_hitstun(self):
        """Test hitstun detection."""
        assert is_in_hitstun(ActionState.DAMAGE_HI_1) is True
        assert is_in_hitstun(ActionState.DAMAGE_FALL) is True
        assert is_in_hitstun(ActionState.WAIT) is False

    def test_is_actionable(self):
        """Test actionable state detection."""
        assert is_actionable(ActionState.WAIT) is True
        assert is_actionable(ActionState.FALL) is True
        assert is_actionable(ActionState.DAMAGE_HI_1) is False

    def test_is_attacking(self):
        """Test attack state detection."""
        assert is_attacking(ActionState.ATTACK_AIR_N) is True
        assert is_attacking(ActionState.ATTACK_11) is True
        assert is_attacking(ActionState.WAIT) is False

    def test_is_shielding(self):
        """Test shield state detection."""
        assert is_shielding(ActionState.GUARD) is True
        assert is_shielding(ActionState.GUARD_DAMAGE) is True
        assert is_shielding(ActionState.WAIT) is False

    def test_is_on_ledge(self):
        """Test ledge state detection."""
        assert is_on_ledge(ActionState.CLIFF_WAIT) is True
        assert is_on_ledge(ActionState.CLIFF_CATCH) is True
        assert is_on_ledge(ActionState.WAIT) is False

    def test_is_grabbed(self):
        """Test grabbed state detection."""
        assert is_grabbed(ActionState.CAPTURE_WAIT_HI) is True
        assert is_grabbed(ActionState.WAIT) is False
