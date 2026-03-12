"""Tests for depth module."""

import numpy as np
import pytest

from dfirm2depth.depth import DepthGrid


class TestDepthGrid:
    def test_compute(self, sample_dem, sample_grid_spec):
        # WSE at 35 ft everywhere
        wse = np.full((sample_grid_spec.height, sample_grid_spec.width), 35.0)
        depth = DepthGrid.compute(wse, sample_dem, sample_grid_spec)
        # Depth should be >= 0 everywhere
        valid = depth[~np.isnan(depth)]
        assert np.all(valid >= 0)

    def test_compute_with_mask(self, sample_dem, sample_grid_spec):
        wse = np.full((sample_grid_spec.height, sample_grid_spec.width), 35.0)
        mask = np.zeros((sample_grid_spec.height, sample_grid_spec.width), dtype=bool)
        mask[20:80, 20:80] = True
        depth = DepthGrid.compute(wse, sample_dem, sample_grid_spec, zone_mask=mask)
        # Outside mask should be NaN
        assert np.all(np.isnan(depth[~mask]))

    def test_constant_surface(self, sample_dem, sample_grid_spec):
        mask = np.ones((sample_grid_spec.height, sample_grid_spec.width), dtype=bool)
        depth = DepthGrid.constant_surface(35.0, sample_dem, sample_grid_spec, zone_mask=mask)
        valid = depth[~np.isnan(depth)]
        assert len(valid) > 0
        assert np.all(valid >= 0)

    def test_constant_depth(self, sample_grid_spec):
        mask = np.zeros((sample_grid_spec.height, sample_grid_spec.width), dtype=bool)
        mask[10:20, 10:20] = True
        depth = DepthGrid.constant_depth(2.0, sample_grid_spec, zone_mask=mask)
        assert np.all(depth[mask] == 2.0)
        assert np.all(np.isnan(depth[~mask]))

    def test_save_as_cog(self, sample_grid_spec, tmp_output):
        data = np.random.default_rng(42).random((sample_grid_spec.height, sample_grid_spec.width))
        output = tmp_output / "test_depth.tif"
        result = DepthGrid.save_as_cog(data, sample_grid_spec, output)
        assert result.exists()

        import rasterio

        with rasterio.open(result) as src:
            assert src.width == sample_grid_spec.width
            assert src.height == sample_grid_spec.height
