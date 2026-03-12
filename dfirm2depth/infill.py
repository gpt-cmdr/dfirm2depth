"""Infill - dry patch fill within flood zone boundaries."""

from __future__ import annotations

import numpy as np

from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class Infill:
    """Fill dry patches inside flood zone boundaries with nominal depth."""

    @staticmethod
    @log_call
    def fill_dry_patches(
        depth_grid: np.ndarray,
        zone_mask: np.ndarray,
        nominal: float = 0.1,
    ) -> np.ndarray:
        """Fill pixels inside zone boundary that have depth=0 or NaN with nominal depth.

        Pixels inside the zone polygon but with zero or no depth value
        are assigned a nominal depth (default 0.1 ft) to indicate they
        are within the flood boundary.

        Args:
            depth_grid: 2D depth array (may contain NaN).
            zone_mask: Boolean mask (True = inside zone).
            nominal: Nominal depth value in feet (default 0.1).

        Returns:
            Modified depth array with dry patches filled.
        """
        result = depth_grid.copy()

        # Pixels inside zone with zero depth
        zero_mask = zone_mask & (result == 0.0)
        zero_count = zero_mask.sum()

        # Pixels inside zone with NaN depth (interpolation didn't reach)
        nan_mask = zone_mask & np.isnan(result)
        nan_count = nan_mask.sum()

        result[zero_mask | nan_mask] = nominal

        total_filled = zero_count + nan_count
        if total_filled > 0:
            logger.info(
                f"Infilled {total_filled} dry patches ({zero_count} zero, {nan_count} NaN) "
                f"with nominal depth {nominal} ft"
            )
        else:
            logger.info("No dry patches to infill")

        return result
