"""Tests for interpolate module."""

import numpy as np
import pytest
from affine import Affine
from pyproj import CRS

from dfirm2depth.config import GridSpec
from dfirm2depth.interpolate import Interpolate


@pytest.fixture
def small_grid_spec():
    """Small 10x10 grid for interpolation tests."""
    return GridSpec(
        crs=CRS.from_epsg(32615),
        transform=Affine(10.0, 0.0, 0.0, 0.0, -10.0, 100.0),
        width=10,
        height=10,
        resolution=10.0,
        bounds=(0.0, 0.0, 100.0, 100.0),
        nodata=-9999.0,
    )


@pytest.fixture
def sample_wse_points():
    """Sample WSE points forming a plane (z = 30 + 0.01*x)."""
    points = []
    for x in range(0, 110, 20):
        for y in range(0, 110, 20):
            z = 30.0 + 0.01 * x
            points.append([x, y, z])
    return np.array(points)


class TestInterpolate:
    def test_tin_basic(self, sample_wse_points, small_grid_spec):
        result = Interpolate.tin(sample_wse_points, small_grid_spec)
        assert result.shape == (10, 10)
        # Should have some valid values
        assert np.count_nonzero(~np.isnan(result)) > 0

    def test_tin_with_mask(self, sample_wse_points, small_grid_spec):
        mask = np.zeros((10, 10), dtype=bool)
        mask[2:8, 2:8] = True
        result = Interpolate.tin(sample_wse_points, small_grid_spec, zone_mask=mask)
        # Outside mask should be NaN
        assert np.all(np.isnan(result[~mask]))

    def test_tin_too_few_points(self, small_grid_spec):
        points = np.array([[50, 50, 30.0], [60, 60, 31.0]])
        result = Interpolate.tin(points, small_grid_spec)
        assert result.shape == (10, 10)
        assert np.all(np.isnan(result))

    def test_idw_basic(self, sample_wse_points, small_grid_spec):
        result = Interpolate.idw(sample_wse_points, small_grid_spec, power=2.0, k=4)
        assert result.shape == (10, 10)
        # IDW always produces values (no NaN from convex hull limits)
        assert np.count_nonzero(~np.isnan(result)) == 100

    def test_idw_with_mask(self, sample_wse_points, small_grid_spec):
        mask = np.zeros((10, 10), dtype=bool)
        mask[2:8, 2:8] = True
        result = Interpolate.idw(sample_wse_points, small_grid_spec, zone_mask=mask)
        assert np.all(np.isnan(result[~mask]))

    def test_idw_single_point(self, small_grid_spec):
        points = np.array([[50, 50, 30.0]])
        result = Interpolate.idw(points, small_grid_spec, k=1)
        assert result.shape == (10, 10)
        # Single point IDW should produce constant surface
        assert np.allclose(result, 30.0)

    def test_build_grid_coordinates(self, small_grid_spec):
        coords = Interpolate._build_grid_coordinates(small_grid_spec)
        assert coords.shape == (100, 2)
        # First pixel center should be at (5, 95) for this transform
        assert coords[0, 0] == pytest.approx(5.0)
        assert coords[0, 1] == pytest.approx(95.0)
