"""Depth grid computation - WSE minus DEM, masking, COG output."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds

from .config import GridSpec
from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class DepthGrid:
    """Compute depth grids from water surface elevation and DEM."""

    @staticmethod
    @log_call
    def compute(
        wse_grid: np.ndarray,
        dem_path: str | Path,
        grid_spec: GridSpec,
        zone_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        """Compute depth as WSE minus DEM, clipped to >= 0, masked to zone.

        Args:
            wse_grid: 2D array of interpolated water surface elevations.
            dem_path: Path to DEM raster.
            grid_spec: Grid specification.
            zone_mask: Optional boolean mask (True = inside zone).

        Returns:
            2D numpy array of depth values (feet or meters depending on input).
        """
        dem_path = Path(dem_path)
        with rasterio.open(dem_path) as src:
            dem_data = src.read(1)
            dem_nodata = src.nodata

        # Handle shape mismatch - resample DEM to grid_spec if needed
        if dem_data.shape != (grid_spec.height, grid_spec.width):
            from rasterio.warp import reproject, Resampling

            dem_resampled = np.empty((grid_spec.height, grid_spec.width), dtype=np.float64)
            with rasterio.open(dem_path) as src:
                reproject(
                    source=src.read(1),
                    destination=dem_resampled,
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=grid_spec.transform,
                    dst_crs=grid_spec.crs,
                    resampling=Resampling.bilinear,
                    src_nodata=src.nodata,
                    dst_nodata=np.nan,
                )
            dem_data = dem_resampled

        # Compute depth
        depth = wse_grid - dem_data

        # Clip negative depths to 0
        depth = np.maximum(depth, 0.0)

        # Mask to NaN where WSE is NaN
        depth[np.isnan(wse_grid)] = np.nan

        # Mask to NaN where DEM is nodata
        if dem_nodata is not None:
            depth[dem_data == dem_nodata] = np.nan

        # Apply zone mask
        if zone_mask is not None:
            depth[~zone_mask] = np.nan

        valid = np.count_nonzero(~np.isnan(depth))
        if valid > 0:
            valid_depth = depth[~np.isnan(depth)]
            logger.info(
                f"Depth grid: {valid} valid pixels, "
                f"min={valid_depth.min():.2f}, max={valid_depth.max():.2f}, "
                f"mean={valid_depth.mean():.2f}"
            )
        else:
            logger.warning("Depth grid has no valid pixels")

        return depth

    @staticmethod
    @log_call
    def constant_surface(
        elevation: float,
        dem_path: str | Path,
        grid_spec: GridSpec,
        zone_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        """Compute depth for AH zones: depth = BFE - DEM.

        Args:
            elevation: Constant water surface elevation (STATIC_BFE).
            dem_path: Path to DEM raster.
            grid_spec: Grid specification.
            zone_mask: Optional boolean mask.

        Returns:
            2D depth array.
        """
        wse_grid = np.full((grid_spec.height, grid_spec.width), elevation)
        depth = DepthGrid.compute(wse_grid, dem_path, grid_spec, zone_mask)
        logger.info(f"Constant surface depth at elevation {elevation}")
        return depth

    @staticmethod
    @log_call
    def constant_depth(
        depth_value: float,
        grid_spec: GridSpec,
        zone_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        """Create constant depth grid for AO zones.

        Args:
            depth_value: Depth value in feet (typically 1, 2, or 3).
            grid_spec: Grid specification.
            zone_mask: Optional boolean mask.

        Returns:
            2D depth array with uniform value inside zone.
        """
        depth = np.full((grid_spec.height, grid_spec.width), np.nan)
        if zone_mask is not None:
            depth[zone_mask] = depth_value
        else:
            depth[:] = depth_value
        logger.info(f"Constant depth grid: {depth_value} ft")
        return depth

    @staticmethod
    @log_call
    def save_as_cog(
        array: np.ndarray,
        grid_spec: GridSpec,
        output_path: str | Path,
    ) -> Path:
        """Write depth array as Cloud Optimized GeoTIFF.

        Args:
            array: 2D depth array.
            grid_spec: Grid specification.
            output_path: Output file path.

        Returns:
            Path to written COG file.
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Replace NaN with nodata value
        data = array.copy()
        nodata = grid_spec.nodata
        data[np.isnan(data)] = nodata

        # Write as GeoTIFF first
        temp_path = output_path.with_suffix(".tmp.tif")
        profile = {
            "driver": "GTiff",
            "dtype": "float32",
            "width": grid_spec.width,
            "height": grid_spec.height,
            "count": 1,
            "crs": grid_spec.crs,
            "transform": grid_spec.transform,
            "nodata": nodata,
            "compress": "deflate",
            "tiled": True,
            "blockxsize": 512,
            "blockysize": 512,
        }

        with rasterio.open(temp_path, "w", **profile) as dst:
            dst.write(data.astype(np.float32), 1)

        # Convert to COG
        try:
            from rio_cogeo.cogeo import cog_translate
            from rio_cogeo.profiles import cog_profiles

            cog_profile = cog_profiles.get("deflate")
            cog_translate(
                str(temp_path),
                str(output_path),
                cog_profile,
                overview_level=4,
                overview_resampling="nearest",
                quiet=True,
            )
            temp_path.unlink(missing_ok=True)
        except ImportError:
            # Fallback: just rename the tiled GeoTIFF
            logger.warning("rio-cogeo not available; saving as tiled GeoTIFF")
            temp_path.rename(output_path)

        logger.info(f"Saved COG: {output_path}")
        return output_path
