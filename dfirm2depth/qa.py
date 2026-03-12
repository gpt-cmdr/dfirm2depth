"""Quality assurance - statistics and spatial QA for depth grids."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class QualityAssurance:
    """Depth grid quality assurance and statistics."""

    @staticmethod
    @log_call
    def compute_stats(depth_cog: str | Path) -> dict[str, float | int | str]:
        """Compute summary statistics for a depth grid.

        Args:
            depth_cog: Path to depth grid COG.

        Returns:
            Dictionary of statistics.
        """
        depth_cog = Path(depth_cog)
        with rasterio.open(depth_cog) as src:
            data = src.read(1)
            nodata = src.nodata

            if nodata is not None:
                valid_mask = data != nodata
            else:
                valid_mask = ~np.isnan(data)

            valid_data = data[valid_mask]

        if len(valid_data) == 0:
            return {
                "file": str(depth_cog),
                "valid_pixels": 0,
                "total_pixels": int(data.size),
                "coverage_pct": 0.0,
            }

        return {
            "file": str(depth_cog),
            "valid_pixels": int(len(valid_data)),
            "total_pixels": int(data.size),
            "coverage_pct": float(len(valid_data) / data.size * 100),
            "min_depth": float(valid_data.min()),
            "max_depth": float(valid_data.max()),
            "mean_depth": float(valid_data.mean()),
            "median_depth": float(np.median(valid_data)),
            "std_depth": float(valid_data.std()),
            "pct_zero": float((valid_data == 0).sum() / len(valid_data) * 100),
            "pct_gt_10ft": float((valid_data > 10).sum() / len(valid_data) * 100),
            "pct_gt_20ft": float((valid_data > 20).sum() / len(valid_data) * 100),
        }

    @staticmethod
    @log_call
    def spatial_qa(
        depth_cog: str | Path,
        nfhl_dir: str | Path,
    ) -> dict[str, object]:
        """Spatial QA comparing depth grid against NFHL boundaries.

        Requires duckdb optional dependency.

        Args:
            depth_cog: Path to depth grid COG.
            nfhl_dir: Directory containing NFHL shapefiles.

        Returns:
            Dictionary with spatial QA results.
        """
        try:
            import duckdb
        except ImportError:
            raise ImportError("duckdb required for spatial QA: pip install dfirm2depth[qa]")

        depth_cog = Path(depth_cog)
        nfhl_dir = Path(nfhl_dir)

        results: dict[str, object] = {}

        # Get depth grid bounds and stats
        with rasterio.open(depth_cog) as src:
            bounds = src.bounds
            results["depth_bounds"] = {
                "left": bounds.left,
                "bottom": bounds.bottom,
                "right": bounds.right,
                "top": bounds.top,
            }
            results["crs"] = str(src.crs)
            results["resolution"] = src.res[0]

        # Load NFHL for comparison if available
        from .ingest import NfhlIngest

        files = NfhlIngest.find_nfhl_files(nfhl_dir)
        if files["hazard_areas"]:
            import geopandas as gpd

            hazard = gpd.read_file(files["hazard_areas"])
            hazard_bounds = hazard.total_bounds
            results["nfhl_bounds"] = {
                "left": float(hazard_bounds[0]),
                "bottom": float(hazard_bounds[1]),
                "right": float(hazard_bounds[2]),
                "top": float(hazard_bounds[3]),
            }

            # Zone coverage comparison
            if "FLD_ZONE" in hazard.columns:
                zone_counts = hazard["FLD_ZONE"].value_counts().to_dict()
                results["nfhl_zones"] = zone_counts

        logger.info(f"Spatial QA complete for {depth_cog.name}")
        return results

    @staticmethod
    @log_call
    def validate_cog(depth_cog: str | Path) -> dict[str, bool | str]:
        """Validate that a file is a proper Cloud Optimized GeoTIFF.

        Args:
            depth_cog: Path to COG file.

        Returns:
            Dictionary with validation results.
        """
        depth_cog = Path(depth_cog)
        results: dict[str, bool | str] = {"file": str(depth_cog)}

        try:
            from rio_cogeo.cogeo import cog_validate

            is_valid, errors, warnings = cog_validate(str(depth_cog))
            results["is_valid_cog"] = is_valid
            results["errors"] = errors
            results["warnings"] = warnings
        except ImportError:
            # Manual check
            with rasterio.open(depth_cog) as src:
                results["is_tiled"] = src.profile.get("tiled", False)
                results["compression"] = src.profile.get("compress", "none")
                results["driver"] = src.driver
                results["is_valid_cog"] = (
                    src.driver == "GTiff"
                    and src.profile.get("tiled", False)
                )

        return results
