"""Interpolation methods - TIN and IDW via scipy."""

from __future__ import annotations

import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

from .config import GridSpec
from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class Interpolate:
    """Water surface elevation interpolation methods."""

    @staticmethod
    @log_call
    def tin(
        wse_points: np.ndarray,
        grid_spec: GridSpec,
        zone_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        """TIN interpolation via Delaunay triangulation (LinearNDInterpolator).

        This is the default and physically correct method for representing
        water surface between cross-sections per FEMA guidance.

        Args:
            wse_points: Array of shape (N, 3) with columns [x, y, wsel].
            grid_spec: Grid specification for output raster.
            zone_mask: Optional boolean mask (True = inside zone).

        Returns:
            2D numpy array of interpolated WSE values. NaN outside convex hull.
        """
        if len(wse_points) < 3:
            logger.warning("Fewer than 3 WSE points; cannot build TIN")
            return np.full((grid_spec.height, grid_spec.width), np.nan)

        xy = wse_points[:, :2]
        z = wse_points[:, 2]

        interpolator = LinearNDInterpolator(xy, z)

        grid_xy = Interpolate._build_grid_coordinates(grid_spec)
        wse_grid = interpolator(grid_xy).reshape(grid_spec.height, grid_spec.width)

        if zone_mask is not None:
            wse_grid[~zone_mask] = np.nan

        valid_count = np.count_nonzero(~np.isnan(wse_grid))
        logger.info(f"TIN interpolation: {valid_count} valid pixels from {len(wse_points)} points")
        return wse_grid

    @staticmethod
    @log_call
    def idw(
        wse_points: np.ndarray,
        grid_spec: GridSpec,
        power: float = 2.0,
        k: int = 12,
        zone_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        """IDW interpolation via cKDTree.

        Matches the ArcGIS IDW tool approach from the FEMA video tutorial.

        Args:
            wse_points: Array of shape (N, 3) with columns [x, y, wsel].
            grid_spec: Grid specification for output raster.
            power: Distance weighting power (default 2.0).
            k: Number of nearest neighbors to use.
            zone_mask: Optional boolean mask (True = inside zone).

        Returns:
            2D numpy array of interpolated WSE values.
        """
        if len(wse_points) < 1:
            logger.warning("No WSE points for IDW interpolation")
            return np.full((grid_spec.height, grid_spec.width), np.nan)

        xy = wse_points[:, :2]
        z = wse_points[:, 2]

        k_actual = min(k, len(xy))
        tree = cKDTree(xy)

        grid_xy = Interpolate._build_grid_coordinates(grid_spec)
        distances, indices = tree.query(grid_xy, k=k_actual)

        # Handle single-point case
        if k_actual == 1:
            distances = distances[:, np.newaxis]
            indices = indices[:, np.newaxis]

        # Avoid division by zero for coincident points
        distances = np.maximum(distances, 1e-10)

        weights = 1.0 / distances**power
        weight_sum = weights.sum(axis=1)
        wse_values = (weights * z[indices]).sum(axis=1) / weight_sum

        wse_grid = wse_values.reshape(grid_spec.height, grid_spec.width)

        if zone_mask is not None:
            wse_grid[~zone_mask] = np.nan

        valid_count = np.count_nonzero(~np.isnan(wse_grid))
        logger.info(
            f"IDW interpolation (power={power}, k={k_actual}): "
            f"{valid_count} valid pixels from {len(wse_points)} points"
        )
        return wse_grid

    @staticmethod
    def _build_grid_coordinates(grid_spec: GridSpec) -> np.ndarray:
        """Build grid cell center coordinates as (N, 2) array.

        Args:
            grid_spec: Grid specification.

        Returns:
            Array of shape (height * width, 2) with (x, y) coordinates.
        """
        cols = np.arange(grid_spec.width)
        rows = np.arange(grid_spec.height)
        col_grid, row_grid = np.meshgrid(cols, rows)

        # Transform pixel indices to CRS coordinates (cell centers)
        t = grid_spec.transform
        x = t.c + (col_grid + 0.5) * t.a + (row_grid + 0.5) * t.b
        y = t.f + (col_grid + 0.5) * t.d + (row_grid + 0.5) * t.e

        return np.column_stack([x.ravel(), y.ravel()])
