"""Mosaic - merge zone COGs to final depth grid."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

from .config import GridSpec
from .depth import DepthGrid
from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class Mosaic:
    """Merge multiple zone depth grids into a single output."""

    @staticmethod
    @log_call
    def merge_zone_grids(
        zone_cogs: list[str | Path],
        grid_spec: GridSpec,
        output_path: str | Path,
    ) -> Path:
        """Merge all zone COGs into final depth grid COG.

        Where zones overlap, the maximum depth is taken.

        Args:
            zone_cogs: List of paths to zone depth COG files.
            grid_spec: Grid specification for output.
            output_path: Path for final merged COG.

        Returns:
            Path to merged COG.
        """
        output_path = Path(output_path)
        zone_cogs = [Path(p) for p in zone_cogs]

        if not zone_cogs:
            logger.warning("No zone COGs to merge")
            empty = np.full((grid_spec.height, grid_spec.width), np.nan)
            return DepthGrid.save_as_cog(empty, grid_spec, output_path)

        # Initialize output with NaN
        merged = np.full((grid_spec.height, grid_spec.width), np.nan, dtype=np.float64)

        for cog_path in zone_cogs:
            if not cog_path.exists():
                logger.warning(f"Zone COG not found: {cog_path}")
                continue

            with rasterio.open(cog_path) as src:
                data = src.read(1).astype(np.float64)
                nodata = src.nodata

                if nodata is not None:
                    data[data == nodata] = np.nan

                # If source has same dimensions, merge directly
                if data.shape == merged.shape:
                    # Take maximum where both have values
                    both_valid = ~np.isnan(merged) & ~np.isnan(data)
                    merged_only = ~np.isnan(merged) & np.isnan(data)
                    data_only = np.isnan(merged) & ~np.isnan(data)

                    result = np.full_like(merged, np.nan)
                    result[both_valid] = np.maximum(merged[both_valid], data[both_valid])
                    result[merged_only] = merged[merged_only]
                    result[data_only] = data[data_only]
                    merged = result
                else:
                    # Resample to grid_spec
                    from rasterio.warp import reproject, Resampling

                    resampled = np.full(
                        (grid_spec.height, grid_spec.width), np.nan, dtype=np.float64
                    )
                    reproject(
                        source=data,
                        destination=resampled,
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=grid_spec.transform,
                        dst_crs=grid_spec.crs,
                        resampling=Resampling.nearest,
                        src_nodata=np.nan,
                        dst_nodata=np.nan,
                    )
                    both_valid = ~np.isnan(merged) & ~np.isnan(resampled)
                    data_only = np.isnan(merged) & ~np.isnan(resampled)
                    merged[both_valid] = np.maximum(merged[both_valid], resampled[both_valid])
                    merged[data_only] = resampled[data_only]

            logger.info(f"Merged zone COG: {cog_path.name}")

        valid_count = np.count_nonzero(~np.isnan(merged))
        logger.info(f"Final mosaic: {valid_count} valid pixels from {len(zone_cogs)} zones")

        return DepthGrid.save_as_cog(merged, grid_spec, output_path)
