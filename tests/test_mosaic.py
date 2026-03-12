"""Tests for mosaic module."""

import numpy as np
import pytest

from dfirm2depth.depth import DepthGrid
from dfirm2depth.mosaic import Mosaic


class TestMosaic:
    def test_merge_single_grid(self, sample_grid_spec, tmp_output):
        data = np.ones((sample_grid_spec.height, sample_grid_spec.width)) * 2.0
        cog1 = DepthGrid.save_as_cog(data, sample_grid_spec, tmp_output / "zone1.tif")

        final = Mosaic.merge_zone_grids([cog1], sample_grid_spec, tmp_output / "final.tif")
        assert final.exists()

        import rasterio

        with rasterio.open(final) as src:
            result = src.read(1)
            valid = result[result != src.nodata]
            assert np.allclose(valid, 2.0)

    def test_merge_empty_list(self, sample_grid_spec, tmp_output):
        final = Mosaic.merge_zone_grids([], sample_grid_spec, tmp_output / "empty.tif")
        assert final.exists()

    def test_merge_takes_maximum(self, sample_grid_spec, tmp_output):
        # Grid 1: 2.0 everywhere
        data1 = np.ones((sample_grid_spec.height, sample_grid_spec.width)) * 2.0
        cog1 = DepthGrid.save_as_cog(data1, sample_grid_spec, tmp_output / "zone1.tif")

        # Grid 2: 5.0 in top-left quadrant, NaN elsewhere
        data2 = np.full((sample_grid_spec.height, sample_grid_spec.width), np.nan)
        data2[:50, :50] = 5.0
        cog2 = DepthGrid.save_as_cog(data2, sample_grid_spec, tmp_output / "zone2.tif")

        final = Mosaic.merge_zone_grids(
            [cog1, cog2], sample_grid_spec, tmp_output / "merged.tif"
        )
        assert final.exists()

        import rasterio

        with rasterio.open(final) as src:
            result = src.read(1).astype(float)
            result[result == src.nodata] = np.nan
            # Top-left should be max(2.0, 5.0) = 5.0
            tl = result[:50, :50]
            assert np.nanmean(tl) == pytest.approx(5.0, abs=0.1)
