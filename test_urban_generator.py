"""Tests for the procedural urban generator."""

import json
import pytest

from urban_generator import (
    Building,
    CityBlock,
    CityLayout,
    Street,
    UrbanGenerator,
)


# ---------------------------------------------------------------------------
# UrbanGenerator – construction / validation
# ---------------------------------------------------------------------------


class TestUrbanGeneratorValidation:
    def test_invalid_density_below_zero(self):
        with pytest.raises(ValueError, match="density"):
            UrbanGenerator(density=-0.1)

    def test_invalid_density_above_one(self):
        with pytest.raises(ValueError, match="density"):
            UrbanGenerator(density=1.1)

    def test_invalid_street_width_zero(self):
        with pytest.raises(ValueError, match="street_width"):
            UrbanGenerator(street_width=0)

    def test_invalid_street_width_negative(self):
        with pytest.raises(ValueError, match="street_width"):
            UrbanGenerator(street_width=-5)

    def test_invalid_max_building_height(self):
        with pytest.raises(ValueError, match="max_building_height"):
            UrbanGenerator(max_building_height=0)

    def test_block_size_must_exceed_street_width(self):
        with pytest.raises(ValueError, match="block_size"):
            UrbanGenerator(street_width=20, block_size=10)

    def test_boundary_density_zero(self):
        gen = UrbanGenerator(density=0.0, seed=0)
        layout = gen.generate()
        assert layout.building_count() == 0

    def test_boundary_density_one(self):
        gen = UrbanGenerator(density=1.0, seed=0)
        layout = gen.generate()
        assert layout.building_count() > 0


# ---------------------------------------------------------------------------
# UrbanGenerator – layout structure
# ---------------------------------------------------------------------------


class TestUrbanGeneratorLayout:
    def _generate_layout(self, **kwargs) -> "CityLayout":
        defaults = dict(
            total_width=300.0,
            total_depth=300.0,
            density=0.5,
            street_width=10.0,
            max_building_height=40.0,
            block_size=100.0,
            seed=42,
        )
        defaults.update(kwargs)
        return UrbanGenerator(**defaults).generate()

    # -- blocks ---------------------------------------------------------------

    def test_blocks_are_created(self):
        layout = self._generate_layout()
        assert len(layout.blocks) > 0

    def test_block_positions_within_canvas(self):
        layout = self._generate_layout()
        for block in layout.blocks:
            assert block.x >= 0
            assert block.y >= 0
            assert block.x + block.width <= layout.total_width + 1e-6
            assert block.y + block.depth <= layout.total_depth + 1e-6

    def test_block_dimensions_positive(self):
        layout = self._generate_layout()
        for block in layout.blocks:
            assert block.width > 0
            assert block.depth > 0

    # -- streets --------------------------------------------------------------

    def test_streets_are_created(self):
        layout = self._generate_layout()
        assert len(layout.streets) > 0

    def test_street_orientations(self):
        layout = self._generate_layout()
        orientations = {s.orientation for s in layout.streets}
        assert "horizontal" in orientations
        assert "vertical" in orientations

    def test_street_width_matches_parameter(self):
        street_width = 15.0
        layout = self._generate_layout(street_width=street_width)
        for street in layout.streets:
            assert street.width == pytest.approx(street_width)

    def test_street_positions_within_canvas(self):
        layout = self._generate_layout()
        for street in layout.streets:
            assert street.x >= 0
            assert street.y >= 0

    # -- buildings ------------------------------------------------------------

    def test_buildings_have_positive_dimensions(self):
        layout = self._generate_layout(density=0.8)
        for block in layout.blocks:
            for building in block.buildings:
                assert building.width > 0
                assert building.depth > 0
                assert building.height > 0

    def test_building_heights_respect_max(self):
        max_h = 30.0
        layout = self._generate_layout(max_building_height=max_h)
        for block in layout.blocks:
            for building in block.buildings:
                assert building.height <= max_h + 1e-6

    def test_buildings_within_their_block(self):
        layout = self._generate_layout(density=0.8)
        for block in layout.blocks:
            for building in block.buildings:
                assert building.x >= block.x - 1e-6
                assert building.y >= block.y - 1e-6
                assert building.x + building.width <= block.x + block.width + 1e-6
                assert building.y + building.depth <= block.y + block.depth + 1e-6

    def test_higher_density_more_buildings(self):
        lo = self._generate_layout(density=0.1).building_count()
        hi = self._generate_layout(density=0.9).building_count()
        assert hi > lo

    # -- reproducibility ------------------------------------------------------

    def test_same_seed_same_layout(self):
        layout_a = self._generate_layout(seed=99)
        layout_b = self._generate_layout(seed=99)
        assert layout_a.to_dict() == layout_b.to_dict()

    def test_different_seeds_different_layouts(self):
        layout_a = self._generate_layout(seed=1)
        layout_b = self._generate_layout(seed=2)
        # Building heights will differ between seeds.
        heights_a = [
            b.height for blk in layout_a.blocks for b in blk.buildings
        ]
        heights_b = [
            b.height for blk in layout_b.blocks for b in blk.buildings
        ]
        assert heights_a != heights_b


# ---------------------------------------------------------------------------
# CityLayout – serialisation
# ---------------------------------------------------------------------------


class TestCityLayoutSerialisation:
    def _simple_layout(self) -> CityLayout:
        return UrbanGenerator(
            total_width=200.0,
            total_depth=200.0,
            density=0.5,
            street_width=10.0,
            max_building_height=20.0,
            block_size=80.0,
            seed=7,
        ).generate()

    def test_to_dict_returns_dict(self):
        layout = self._simple_layout()
        d = layout.to_dict()
        assert isinstance(d, dict)

    def test_to_dict_contains_expected_keys(self):
        layout = self._simple_layout()
        d = layout.to_dict()
        for key in ("total_width", "total_depth", "street_width", "density",
                    "max_building_height", "blocks", "streets"):
            assert key in d

    def test_to_json_valid_json(self):
        layout = self._simple_layout()
        parsed = json.loads(layout.to_json())
        assert isinstance(parsed, dict)

    def test_summary_contains_key_info(self):
        layout = self._simple_layout()
        summary = layout.summary()
        assert "City Layout Summary" in summary
        assert str(int(layout.total_width)) in summary
        assert str(len(layout.blocks)) in summary


# ---------------------------------------------------------------------------
# UrbanGenerator – parameter effect on structure
# ---------------------------------------------------------------------------


class TestParameterEffects:
    def test_wider_streets_fewer_blocks(self):
        narrow = UrbanGenerator(
            total_width=500, total_depth=500,
            street_width=5, block_size=100, seed=0,
        ).generate()
        wide = UrbanGenerator(
            total_width=500, total_depth=500,
            street_width=40, block_size=100, seed=0,
        ).generate()
        assert len(narrow.blocks) >= len(wide.blocks)

    def test_smaller_block_size_more_blocks(self):
        large = UrbanGenerator(
            total_width=400, total_depth=400,
            block_size=200, street_width=10, seed=0,
        ).generate()
        small = UrbanGenerator(
            total_width=400, total_depth=400,
            block_size=80, street_width=10, seed=0,
        ).generate()
        assert len(small.blocks) >= len(large.blocks)

    def test_max_height_affects_buildings(self):
        low = UrbanGenerator(
            total_width=300, total_depth=300,
            max_building_height=10, density=0.9, seed=5,
        ).generate()
        high = UrbanGenerator(
            total_width=300, total_depth=300,
            max_building_height=100, density=0.9, seed=5,
        ).generate()
        max_low = max(
            (b.height for blk in low.blocks for b in blk.buildings), default=0
        )
        max_high = max(
            (b.height for blk in high.blocks for b in blk.buildings), default=0
        )
        assert max_low <= 10 + 1e-6
        assert max_high > 10
