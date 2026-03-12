"""Cross-section processing - XS to points, WSEL assignment."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from shapely.geometry import MultiPoint, Point
from shapely.ops import substring

from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class CrossSections:
    """Cross-section line processing and WSE point generation."""

    @staticmethod
    @log_call
    def clip_to_zone(xs_gdf: gpd.GeoDataFrame, zone_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Spatial clip cross-section lines to zone boundary.

        Args:
            xs_gdf: Cross-section GeoDataFrame.
            zone_gdf: Zone polygon GeoDataFrame.

        Returns:
            Clipped cross-sections.
        """
        if xs_gdf.crs != zone_gdf.crs:
            zone_gdf = zone_gdf.to_crs(xs_gdf.crs)
        clipped = gpd.clip(xs_gdf, zone_gdf)
        logger.info(f"Clipped XS to zone: {len(xs_gdf)} → {len(clipped)}")
        return clipped

    @staticmethod
    @log_call
    def densify_lines(xs_gdf: gpd.GeoDataFrame, spacing: float = 10.0) -> gpd.GeoDataFrame:
        """Add vertices at regular spacing along cross-section lines.

        Args:
            xs_gdf: Cross-section GeoDataFrame.
            spacing: Distance between vertices in CRS units.

        Returns:
            GeoDataFrame with densified line geometries.
        """
        densified_geoms = []
        for geom in xs_gdf.geometry:
            if geom is None or geom.is_empty:
                densified_geoms.append(geom)
                continue
            length = geom.length
            if length <= spacing:
                densified_geoms.append(geom)
                continue
            # Create points along line at spacing intervals
            distances = np.arange(0, length, spacing)
            if distances[-1] < length:
                distances = np.append(distances, length)
            points = [geom.interpolate(d) for d in distances]
            from shapely.geometry import LineString

            densified_geoms.append(LineString(points))

        result = xs_gdf.copy()
        result.geometry = densified_geoms
        logger.info(f"Densified {len(xs_gdf)} XS lines with spacing={spacing}")
        return result

    @staticmethod
    @log_call
    def lines_to_points(xs_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Convert line vertices to points, preserving attributes.

        Args:
            xs_gdf: Cross-section GeoDataFrame with line geometries.

        Returns:
            GeoDataFrame with point geometries (one per vertex).
        """
        rows = []
        for idx, row in xs_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            coords = list(geom.coords)
            for x, y in coords:
                new_row = row.copy()
                new_row.geometry = Point(x, y)
                rows.append(new_row)

        points_gdf = gpd.GeoDataFrame(rows, crs=xs_gdf.crs)
        logger.info(f"Converted {len(xs_gdf)} lines to {len(points_gdf)} points")
        return points_gdf

    @staticmethod
    @log_call
    def assign_wsel(
        points_gdf: gpd.GeoDataFrame, xs_gdf: gpd.GeoDataFrame
    ) -> gpd.GeoDataFrame:
        """Transfer WSEL_REG from source XS to points.

        Points already carry WSEL_REG from the line-to-point conversion.
        This method handles cases where WSEL_REG needs to be joined
        from a separate source XS dataset.

        Args:
            points_gdf: Point GeoDataFrame.
            xs_gdf: Source cross-section GeoDataFrame with WSEL_REG.

        Returns:
            Points GeoDataFrame with WSEL_REG values.
        """
        if "WSEL_REG" in points_gdf.columns:
            null_count = points_gdf["WSEL_REG"].isna().sum()
            if null_count > 0:
                logger.warning(f"{null_count} points missing WSEL_REG after assignment")
            logger.info(f"WSEL_REG already present on {len(points_gdf)} points")
            return points_gdf

        # Spatial join to nearest XS line
        if "WSEL_REG" not in xs_gdf.columns:
            logger.error("WSEL_REG not found in cross-section data")
            points_gdf["WSEL_REG"] = np.nan
            return points_gdf

        joined = gpd.sjoin_nearest(
            points_gdf, xs_gdf[["geometry", "WSEL_REG"]], how="left", max_distance=None
        )
        # Keep only the WSEL_REG from the join
        if "WSEL_REG_right" in joined.columns:
            joined["WSEL_REG"] = joined["WSEL_REG_right"]
            joined = joined.drop(columns=["WSEL_REG_right", "WSEL_REG_left"], errors="ignore")
        joined = joined.drop(columns=["index_right"], errors="ignore")

        logger.info(f"Assigned WSEL_REG to {len(joined)} points")
        return joined

    @staticmethod
    @log_call
    def incorporate_bfe(
        points_gdf: gpd.GeoDataFrame, bfe_gdf: gpd.GeoDataFrame, spacing: float = 10.0
    ) -> gpd.GeoDataFrame:
        """Add S_BFE elevation points to WSE point cloud.

        Args:
            points_gdf: Existing WSE points.
            bfe_gdf: BFE line GeoDataFrame with ELEV field.
            spacing: Spacing for densifying BFE lines.

        Returns:
            Combined points GeoDataFrame.
        """
        if bfe_gdf is None or bfe_gdf.empty:
            logger.info("No BFE lines to incorporate")
            return points_gdf

        if "ELEV" not in bfe_gdf.columns:
            logger.warning("ELEV field not found in BFE data")
            return points_gdf

        # Densify and convert BFE lines to points
        bfe_densified = CrossSections.densify_lines(bfe_gdf, spacing=spacing)
        bfe_points = CrossSections.lines_to_points(bfe_densified)

        # Rename ELEV to WSEL_REG for consistency
        if "WSEL_REG" not in bfe_points.columns and "ELEV" in bfe_points.columns:
            bfe_points["WSEL_REG"] = bfe_points["ELEV"]

        # Ensure CRS match
        if points_gdf.crs != bfe_points.crs:
            bfe_points = bfe_points.to_crs(points_gdf.crs)

        # Keep only geometry and WSEL_REG
        bfe_subset = bfe_points[["geometry", "WSEL_REG"]].copy()

        # Combine
        combined = gpd.GeoDataFrame(
            pd.concat(
                [points_gdf[["geometry", "WSEL_REG"]], bfe_subset], ignore_index=True
            ),
            crs=points_gdf.crs,
        )
        logger.info(
            f"Incorporated {len(bfe_subset)} BFE points; total now {len(combined)} points"
        )
        return combined

    @staticmethod
    @log_call
    def sample_dem(points_gdf: gpd.GeoDataFrame, dem_path: str | Path) -> gpd.GeoDataFrame:
        """Sample DEM elevation at point locations.

        Args:
            points_gdf: Point GeoDataFrame.
            dem_path: Path to DEM raster.

        Returns:
            Points GeoDataFrame with 'dem_elev' column.
        """
        dem_path = Path(dem_path)
        with rasterio.open(dem_path) as src:
            # Reproject points to DEM CRS if needed
            pts = points_gdf.copy()
            if pts.crs != src.crs:
                pts = pts.to_crs(src.crs)

            coords = [(p.x, p.y) for p in pts.geometry]
            elevations = list(src.sample(coords))
            pts["dem_elev"] = [e[0] for e in elevations]

        # Transfer back to original
        points_gdf = points_gdf.copy()
        points_gdf["dem_elev"] = pts["dem_elev"].values
        nodata_count = (points_gdf["dem_elev"] == src.nodata).sum() if src.nodata else 0
        logger.info(f"Sampled DEM at {len(points_gdf)} points ({nodata_count} nodata)")
        return points_gdf

    @staticmethod
    @log_call
    def build_wse_points(
        xs_gdf: gpd.GeoDataFrame,
        zone_gdf: gpd.GeoDataFrame,
        dem_path: str | Path | None = None,
        bfe_gdf: gpd.GeoDataFrame | None = None,
        densify_spacing: float = 10.0,
    ) -> gpd.GeoDataFrame:
        """Complete workflow: clip, densify, convert, assign WSEL, add BFE.

        Args:
            xs_gdf: Cross-section GeoDataFrame.
            zone_gdf: Zone polygon GeoDataFrame.
            dem_path: Optional DEM path for ground elevation sampling.
            bfe_gdf: Optional BFE line GeoDataFrame.
            densify_spacing: Spacing for line densification.

        Returns:
            GeoDataFrame of WSE points with WSEL_REG values.
        """
        # Filter XS with valid WSEL_REG
        if "WSEL_REG" in xs_gdf.columns:
            valid_xs = xs_gdf[xs_gdf["WSEL_REG"].notna()].copy()
            logger.info(f"Using {len(valid_xs)}/{len(xs_gdf)} XS with valid WSEL_REG")
        else:
            valid_xs = xs_gdf.copy()
            logger.warning("WSEL_REG not in XS data; points will lack WSE values")

        # Clip to zone
        clipped = CrossSections.clip_to_zone(valid_xs, zone_gdf)
        if clipped.empty:
            logger.warning("No cross-sections within zone boundary")
            return gpd.GeoDataFrame(columns=["geometry", "WSEL_REG"], crs=xs_gdf.crs)

        # Densify lines
        densified = CrossSections.densify_lines(clipped, spacing=densify_spacing)

        # Convert to points
        points = CrossSections.lines_to_points(densified)

        # Incorporate BFE if available
        if bfe_gdf is not None and not bfe_gdf.empty:
            points = CrossSections.incorporate_bfe(points, bfe_gdf, spacing=densify_spacing)

        # Drop points with null WSEL
        if "WSEL_REG" in points.columns:
            before = len(points)
            points = points[points["WSEL_REG"].notna()].copy()
            dropped = before - len(points)
            if dropped > 0:
                logger.info(f"Dropped {dropped} points with null WSEL_REG")

        # Sample DEM if path provided
        if dem_path is not None:
            points = CrossSections.sample_dem(points, dem_path)

        logger.info(f"Built {len(points)} WSE points for zone")
        return points
