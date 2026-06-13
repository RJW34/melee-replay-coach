"""Tests for stage geometry system."""

import pytest

from mra.parsing.stages import (
    BATTLEFIELD,
    DREAMLAND,
    FINAL_DESTINATION,
    FOUNTAIN_OF_DREAMS,
    POKEMON_STADIUM,
    STAGE_GEOMETRY,
    YOSHIS_STORY,
    Platform,
    StageGeometry,
    calculate_distance,
    get_stage_geometry,
)
from mra.parsing.types import Stage


class TestPlatform:
    """Tests for Platform dataclass."""

    def test_create_platform(self):
        """Test creating a platform."""
        plat = Platform(-20.0, 20.0, 30.0, "test")
        assert plat.x_left == -20.0
        assert plat.x_right == 20.0
        assert plat.y == 30.0
        assert plat.name == "test"

    def test_x_center(self):
        """Test platform center calculation."""
        plat = Platform(-20.0, 20.0, 30.0)
        assert plat.x_center == 0.0

    def test_width(self):
        """Test platform width calculation."""
        plat = Platform(-20.0, 20.0, 30.0)
        assert plat.width == 40.0

    def test_contains_x(self):
        """Test x containment check."""
        plat = Platform(-20.0, 20.0, 30.0)
        assert plat.contains_x(0.0) is True
        assert plat.contains_x(-20.0) is True
        assert plat.contains_x(20.0) is True
        assert plat.contains_x(-21.0) is False
        assert plat.contains_x(21.0) is False


class TestStageGeometry:
    """Tests for StageGeometry dataclass."""

    def test_battlefield_dimensions(self):
        """Test Battlefield has correct dimensions."""
        assert BATTLEFIELD.ground_left == -68.4
        assert BATTLEFIELD.ground_right == 68.4
        assert BATTLEFIELD.ground_y == 0.0
        assert len(BATTLEFIELD.platforms) == 3

    def test_final_destination_no_platforms(self):
        """Test FD has no platforms."""
        assert len(FINAL_DESTINATION.platforms) == 0

    def test_stage_width(self):
        """Test stage width calculation."""
        assert BATTLEFIELD.stage_width == pytest.approx(136.8)

    def test_is_offstage_center(self):
        """Test center stage is not offstage."""
        assert BATTLEFIELD.is_offstage(0.0, 0.0) is False

    def test_is_offstage_past_ledge(self):
        """Test past ledge is offstage."""
        assert BATTLEFIELD.is_offstage(-100.0, 0.0) is True
        assert BATTLEFIELD.is_offstage(100.0, 0.0) is True

    def test_is_offstage_below_stage(self):
        """Test below stage is offstage."""
        assert BATTLEFIELD.is_offstage(0.0, -10.0) is True

    def test_is_past_ledge(self):
        """Test ledge boundary check."""
        assert BATTLEFIELD.is_past_ledge(-70.0) is True
        assert BATTLEFIELD.is_past_ledge(70.0) is True
        assert BATTLEFIELD.is_past_ledge(0.0) is False

    def test_is_in_blast_zone(self):
        """Test blast zone detection."""
        assert BATTLEFIELD.is_in_blast_zone(-225.0, 0.0) is True
        assert BATTLEFIELD.is_in_blast_zone(225.0, 0.0) is True
        assert BATTLEFIELD.is_in_blast_zone(0.0, 201.0) is True
        assert BATTLEFIELD.is_in_blast_zone(0.0, -109.0) is True
        assert BATTLEFIELD.is_in_blast_zone(0.0, 0.0) is False

    def test_distance_to_blast_zone(self):
        """Test blast zone distance calculation."""
        distances = BATTLEFIELD.distance_to_blast_zone(0.0, 0.0)
        assert distances["left"] == 224.0
        assert distances["right"] == 224.0
        assert distances["top"] == 200.0
        assert distances["bottom"] == 108.0

    def test_nearest_ledge(self):
        """Test nearest ledge detection."""
        x, y, side = BATTLEFIELD.nearest_ledge(-50.0)
        assert side == "left"
        assert x == -68.4

        x, y, side = BATTLEFIELD.nearest_ledge(50.0)
        assert side == "right"
        assert x == 68.4

    def test_distance_to_ledge(self):
        """Test ledge distance calculation."""
        dist = BATTLEFIELD.distance_to_ledge(-68.4, 0.0)
        assert dist == pytest.approx(0.0)

    def test_is_on_platform(self):
        """Test platform detection."""
        # Top platform on Battlefield
        assert BATTLEFIELD.is_on_platform(0.0, 54.4) is True
        assert BATTLEFIELD.is_on_platform(0.0, 0.0) is False

    def test_yoshis_has_walls(self):
        """Test Yoshi's Story has walls flag."""
        assert YOSHIS_STORY.has_walls is True
        assert BATTLEFIELD.has_walls is False

    def test_fod_has_transformations(self):
        """Test FoD has transformations flag."""
        assert FOUNTAIN_OF_DREAMS.has_transformations is True
        assert BATTLEFIELD.has_transformations is False


class TestStageMapping:
    """Tests for stage enum to geometry mapping."""

    def test_all_legal_stages_mapped(self):
        """Test all legal stages have geometry."""
        assert Stage.BATTLEFIELD in STAGE_GEOMETRY
        assert Stage.FINAL_DESTINATION in STAGE_GEOMETRY
        assert Stage.DREAM_LAND in STAGE_GEOMETRY
        assert Stage.YOSHIS_STORY in STAGE_GEOMETRY
        assert Stage.FOUNTAIN_OF_DREAMS in STAGE_GEOMETRY
        assert Stage.POKEMON_STADIUM in STAGE_GEOMETRY

    def test_get_stage_geometry(self):
        """Test get_stage_geometry function."""
        geo = get_stage_geometry(Stage.BATTLEFIELD)
        assert geo.name == "Battlefield"

        geo = get_stage_geometry(Stage.FINAL_DESTINATION)
        assert geo.name == "Final Destination"

    def test_get_stage_geometry_invalid(self):
        """Test invalid stage raises error."""
        with pytest.raises(ValueError):
            get_stage_geometry(999)  # type: ignore


class TestDistanceCalculation:
    """Tests for distance utility."""

    def test_calculate_distance(self):
        """Test Euclidean distance calculation."""
        assert calculate_distance(0, 0, 3, 4) == 5.0
        assert calculate_distance(0, 0, 0, 0) == 0.0
        assert calculate_distance(-1, -1, 1, 1) == pytest.approx(2.828, rel=0.01)
