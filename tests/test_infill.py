"""Tests for infill module."""

import numpy as np

from dfirm2depth.infill import Infill


class TestInfill:
    def test_fill_zero_patches(self):
        depth = np.array([[0.0, 1.0], [0.0, 2.0]])
        mask = np.array([[True, True], [True, False]])
        result = Infill.fill_dry_patches(depth, mask, nominal=0.1)
        # Zeros inside mask should be filled
        assert result[0, 0] == 0.1
        assert result[1, 0] == 0.1
        # Non-zero values preserved
        assert result[0, 1] == 1.0
        assert result[1, 1] == 2.0  # Outside mask, left as-is

    def test_fill_nan_patches(self):
        depth = np.array([[np.nan, 1.0], [np.nan, 2.0]])
        mask = np.array([[True, True], [True, False]])
        result = Infill.fill_dry_patches(depth, mask, nominal=0.1)
        assert result[0, 0] == 0.1
        assert result[1, 0] == 0.1
        assert result[0, 1] == 1.0

    def test_no_fill_needed(self):
        depth = np.array([[1.0, 2.0], [3.0, 4.0]])
        mask = np.array([[True, True], [True, True]])
        result = Infill.fill_dry_patches(depth, mask, nominal=0.1)
        np.testing.assert_array_equal(result, depth)

    def test_custom_nominal(self):
        depth = np.array([[0.0]])
        mask = np.array([[True]])
        result = Infill.fill_dry_patches(depth, mask, nominal=0.5)
        assert result[0, 0] == 0.5
