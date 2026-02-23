"""
Procedural Urban Generator

Generates a city block layout based on configurable parameters:
- density: fraction of buildable area that is covered by buildings (0.0–1.0)
- street_width: width of streets in meters
- max_building_height: upper bound for building heights in meters
"""

import json
import random
from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class Building:
    """A single building placed within a city block."""

    x: float
    y: float
    width: float
    depth: float
    height: float


@dataclass
class Street:
    """A street segment (either horizontal or vertical)."""

    x: float
    y: float
    length: float
    width: float
    orientation: str  # 'horizontal' or 'vertical'


@dataclass
class CityBlock:
    """A rectangular city block that may contain multiple buildings."""

    x: float
    y: float
    width: float
    depth: float
    buildings: List[Building] = field(default_factory=list)


@dataclass
class CityLayout:
    """The complete generated city layout."""

    total_width: float
    total_depth: float
    street_width: float
    density: float
    max_building_height: float
    blocks: List[CityBlock] = field(default_factory=list)
    streets: List[Street] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Serialise the layout to a plain dictionary."""
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        """Serialise the layout to a JSON string."""
        return json.dumps(self.to_dict(), indent=indent)

    # ------------------------------------------------------------------
    # Summary statistics
    # ------------------------------------------------------------------

    def building_count(self) -> int:
        """Return the total number of buildings across all blocks."""
        return sum(len(b.buildings) for b in self.blocks)

    def summary(self) -> str:
        """Return a human-readable summary of the layout."""
        lines = [
            "City Layout Summary",
            "===================",
            f"  Canvas         : {self.total_width} x {self.total_depth} m",
            f"  Street width   : {self.street_width} m",
            f"  Density        : {self.density:.0%}",
            f"  Max height     : {self.max_building_height} m",
            f"  Blocks         : {len(self.blocks)}",
            f"  Streets        : {len(self.streets)}",
            f"  Buildings      : {self.building_count()}",
        ]
        return "\n".join(lines)


class UrbanGenerator:
    """
    Procedural urban layout generator.

    Parameters
    ----------
    total_width : float
        East-west extent of the city canvas in metres (default 500).
    total_depth : float
        North-south extent of the city canvas in metres (default 500).
    density : float
        Fraction of each block's usable area to fill with buildings,
        in the range [0.0, 1.0] (default 0.6).
    street_width : float
        Width of every street in metres (default 10).
    max_building_height : float
        Maximum allowed building height in metres (default 50).
    block_size : float
        Nominal length/width of a city block between streets in metres
        (default 100).
    seed : int or None
        Seed for the random-number generator; pass a value for
        reproducible layouts.
    """

    # Minimum building footprint dimension so very small buildings are avoided.
    _MIN_BUILDING_DIM = 4.0
    # Gap between buildings and block edge, and between neighbouring buildings.
    _MARGIN = 3.0
    _BUILDING_GAP = 2.0

    def __init__(
        self,
        total_width: float = 500.0,
        total_depth: float = 500.0,
        density: float = 0.6,
        street_width: float = 10.0,
        max_building_height: float = 50.0,
        block_size: float = 100.0,
        seed: Optional[int] = None,
    ) -> None:
        if not (0.0 <= density <= 1.0):
            raise ValueError(f"density must be between 0.0 and 1.0, got {density}")
        if street_width <= 0:
            raise ValueError(f"street_width must be positive, got {street_width}")
        if max_building_height <= 0:
            raise ValueError(
                f"max_building_height must be positive, got {max_building_height}"
            )
        if block_size <= street_width:
            raise ValueError(
                f"block_size ({block_size}) must be greater than street_width ({street_width})"
            )

        self.total_width = total_width
        self.total_depth = total_depth
        self.density = density
        self.street_width = street_width
        self.max_building_height = max_building_height
        self.block_size = block_size
        self._rng = random.Random(seed)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self) -> CityLayout:
        """Generate and return a complete :class:`CityLayout`."""
        layout = CityLayout(
            total_width=self.total_width,
            total_depth=self.total_depth,
            street_width=self.street_width,
            density=self.density,
            max_building_height=self.max_building_height,
        )

        # Collect column and row origin coordinates (left/top edge of each block).
        col_xs = self._grid_origins(self.total_width)
        row_ys = self._grid_origins(self.total_depth)

        # Streets running horizontally (constant y, spanning full width).
        for i, y in enumerate(row_ys):
            if i > 0:
                street_y = y - self.street_width
                layout.streets.append(
                    Street(
                        x=0.0,
                        y=street_y,
                        length=self.total_width,
                        width=self.street_width,
                        orientation="horizontal",
                    )
                )

        # Streets running vertically (constant x, spanning full depth).
        for j, x in enumerate(col_xs):
            if j > 0:
                street_x = x - self.street_width
                layout.streets.append(
                    Street(
                        x=street_x,
                        y=0.0,
                        length=self.total_depth,
                        width=self.street_width,
                        orientation="vertical",
                    )
                )

        # City blocks — one per grid cell.
        for y in row_ys:
            for x in col_xs:
                block_w = min(self.block_size, self.total_width - x)
                block_d = min(self.block_size, self.total_depth - y)
                if block_w <= 0 or block_d <= 0:
                    continue
                block = CityBlock(x=x, y=y, width=block_w, depth=block_d)
                block.buildings = self._populate_block(block)
                layout.blocks.append(block)

        return layout

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _grid_origins(self, axis_length: float) -> List[float]:
        """
        Return the starting coordinates of each block along a single axis.

        Blocks have width `block_size`; consecutive blocks are separated
        by a street of width `street_width`.
        """
        origins: List[float] = []
        pos = 0.0
        while pos < axis_length:
            origins.append(round(pos, 6))
            pos += self.block_size + self.street_width
        return origins

    def _populate_block(self, block: CityBlock) -> List[Building]:
        """Place buildings inside *block* according to the density setting."""
        buildings: List[Building] = []

        margin = self._MARGIN
        gap = self._BUILDING_GAP
        usable_w = block.width - 2 * margin
        usable_d = block.depth - 2 * margin

        if usable_w < self._MIN_BUILDING_DIM or usable_d < self._MIN_BUILDING_DIM:
            return buildings

        # Target covered area.
        target_area = self.density * usable_w * usable_d

        # We place buildings row-by-row using a simple bin-packing approach.
        cursor_y = block.y + margin
        covered_area = 0.0

        while cursor_y + self._MIN_BUILDING_DIM <= block.y + block.depth - margin:
            cursor_x = block.x + margin
            row_height = 0.0

            while cursor_x + self._MIN_BUILDING_DIM <= block.x + block.width - margin:
                if covered_area >= target_area:
                    break

                remaining_w = (block.x + block.width - margin) - cursor_x
                remaining_d = (block.y + block.depth - margin) - cursor_y

                # Randomise building footprint within the available space.
                max_w = min(remaining_w, usable_w * 0.6)
                max_d = min(remaining_d, usable_d * 0.6)

                if max_w < self._MIN_BUILDING_DIM or max_d < self._MIN_BUILDING_DIM:
                    break

                bw = round(self._rng.uniform(self._MIN_BUILDING_DIM, max_w), 2)
                bd = round(self._rng.uniform(self._MIN_BUILDING_DIM, max_d), 2)
                bh = round(self._rng.uniform(3.0, self.max_building_height), 2)

                buildings.append(
                    Building(
                        x=round(cursor_x, 6),
                        y=round(cursor_y, 6),
                        width=bw,
                        depth=bd,
                        height=bh,
                    )
                )
                covered_area += bw * bd
                row_height = max(row_height, bd)
                cursor_x += bw + gap

            if row_height < self._MIN_BUILDING_DIM:
                break
            cursor_y += row_height + gap

        return buildings


# ---------------------------------------------------------------------------
# Command-line interface
# ---------------------------------------------------------------------------

def _build_arg_parser():
    import argparse

    parser = argparse.ArgumentParser(
        description="Procedural Urban Generator — generate a city block layout.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--width", type=float, default=500.0, metavar="METRES",
        help="East-west extent of the city canvas in metres.",
    )
    parser.add_argument(
        "--depth", type=float, default=500.0, metavar="METRES",
        help="North-south extent of the city canvas in metres.",
    )
    parser.add_argument(
        "--density", type=float, default=0.6,
        help="Building density per block (0.0–1.0).",
    )
    parser.add_argument(
        "--street-width", type=float, default=10.0, metavar="METRES",
        help="Width of streets in metres.",
    )
    parser.add_argument(
        "--max-height", type=float, default=50.0, metavar="METRES",
        help="Maximum building height in metres.",
    )
    parser.add_argument(
        "--block-size", type=float, default=100.0, metavar="METRES",
        help="Nominal city-block size in metres.",
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Random seed for reproducible output.",
    )
    parser.add_argument(
        "--output", choices=["summary", "json"], default="summary",
        help="Output format.",
    )
    return parser


def main(argv=None):
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    generator = UrbanGenerator(
        total_width=args.width,
        total_depth=args.depth,
        density=args.density,
        street_width=args.street_width,
        max_building_height=args.max_height,
        block_size=args.block_size,
        seed=args.seed,
    )
    layout = generator.generate()

    if args.output == "json":
        print(layout.to_json())
    else:
        print(layout.summary())


if __name__ == "__main__":
    main()
