"""Flood zone processing - clip, filter, dissolve, zone classification."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio import features as rio_features
from shapely.geometry import mapping

from .config import DEFAULT_ZONE_METHODS, GridSpec, ZoneConfig
from .logging_config import get_logger, log_call

logger = get_logger(__name__)

# SFHA zones (Special Flood Hazard Areas)
SFHA_ZONES = {"A", "AE", "AH", "AO", "AR", "A99", "V", "VE"}
# Non-SFHA zones
NON_SFHA_ZONES = {"X", "D", "B", "C"}
# Detailed study zones (have cross-sections)
DETAILED_ZONES = {"AE", "VE"}
# Zones with constant BFE
CONSTANT_BFE_ZONES = {"AH"}
# Zones with depth above ground
DEPTH_ZONES = {"AO"}
# Approximate study zones (no BFE)
APPROXIMATE_ZONES = {"A", "V", "A99"}


class FloodZones:
    """Flood zone extraction, classification, and rasterization."""

    @staticmethod
    @log_call
    def clip_to_aoi(hazard_gdf: gpd.GeoDataFrame, aoi_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Spatial clip hazard areas to AOI boundary.

        Args:
            hazard_gdf: Flood hazard area GeoDataFrame.
            aoi_gdf: Area of interest GeoDataFrame.

        Returns:
            Clipped GeoDataFrame.
        """
        if hazard_gdf.crs != aoi_gdf.crs:
            aoi_gdf = aoi_gdf.to_crs(hazard_gdf.crs)
        clipped = gpd.clip(hazard_gdf, aoi_gdf)
        logger.info(f"Clipped hazard areas: {len(hazard_gdf)} → {len(clipped)} features")
        return clipped

    @staticmethod
    @log_call
    def extract_zone(hazard_gdf: gpd.GeoDataFrame, zone_code: str) -> gpd.GeoDataFrame:
        """Filter hazard areas by FLD_ZONE field.

        Args:
            hazard_gdf: Flood hazard area GeoDataFrame.
            zone_code: Zone code to extract (e.g. "AE", "AH").

        Returns:
            Filtered GeoDataFrame for the specified zone.
        """
        zone_gdf = hazard_gdf[hazard_gdf["FLD_ZONE"] == zone_code].copy()
        logger.info(f"Extracted zone {zone_code}: {len(zone_gdf)} features")
        return zone_gdf

    @staticmethod
    @log_call
    def create_sfha_boundary(hazard_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Create SFHA inundation boundary from hazard areas.

        Args:
            hazard_gdf: Flood hazard area GeoDataFrame.

        Returns:
            Dissolved SFHA boundary GeoDataFrame.
        """
        sfha = hazard_gdf[hazard_gdf["SFHA_TF"] == "T"].copy()
        if sfha.empty:
            logger.warning("No SFHA features found (SFHA_TF='T')")
            return sfha
        dissolved = sfha.dissolve()
        logger.info(f"Created SFHA boundary from {len(sfha)} features")
        return dissolved

    @staticmethod
    @log_call
    def detect_zones(hazard_gdf: gpd.GeoDataFrame) -> dict[str, int]:
        """List unique zone codes with feature counts.

        Args:
            hazard_gdf: Flood hazard area GeoDataFrame.

        Returns:
            Dictionary mapping zone codes to feature counts.
        """
        if "FLD_ZONE" not in hazard_gdf.columns:
            logger.error("FLD_ZONE field not found in hazard areas")
            return {}
        counts = hazard_gdf["FLD_ZONE"].value_counts().to_dict()
        logger.info(f"Detected zones: {counts}")
        return counts

    @staticmethod
    @log_call
    def classify_zones(hazard_gdf: gpd.GeoDataFrame) -> list[ZoneConfig]:
        """Assign processing tier and method per zone.

        Args:
            hazard_gdf: Flood hazard area GeoDataFrame.

        Returns:
            List of ZoneConfig for each detected zone.
        """
        zone_counts = FloodZones.detect_zones(hazard_gdf)
        configs = []
        for zone_code in zone_counts:
            method = DEFAULT_ZONE_METHODS.get(zone_code, "skip")
            if method != "exclude":
                configs.append(ZoneConfig(zone_code=zone_code, method=method))
                logger.info(f"Zone {zone_code}: method={method}")
        return configs

    @staticmethod
    @log_call
    def rasterize_zone(zone_gdf: gpd.GeoDataFrame, grid_spec: GridSpec) -> np.ndarray:
        """Rasterize zone polygon to boolean mask array.

        Args:
            zone_gdf: GeoDataFrame with zone polygons.
            grid_spec: Grid specification for output raster.

        Returns:
            Boolean numpy array (True inside zone).
        """
        if zone_gdf.empty:
            return np.zeros((grid_spec.height, grid_spec.width), dtype=bool)

        # Reproject to grid CRS if needed
        if zone_gdf.crs != grid_spec.crs:
            zone_gdf = zone_gdf.to_crs(grid_spec.crs)

        shapes = [(mapping(geom), 1) for geom in zone_gdf.geometry if geom is not None]
        if not shapes:
            return np.zeros((grid_spec.height, grid_spec.width), dtype=bool)

        mask = rio_features.rasterize(
            shapes,
            out_shape=(grid_spec.height, grid_spec.width),
            transform=grid_spec.transform,
            fill=0,
            dtype=np.uint8,
        )
        logger.info(f"Rasterized zone mask: {mask.sum()} pixels inside zone")
        return mask.astype(bool)

    @staticmethod
    @log_call
    def reproject_to_crs(
        gdf: gpd.GeoDataFrame, target_crs: rasterio.crs.CRS | str
    ) -> gpd.GeoDataFrame:
        """Reproject a GeoDataFrame to target CRS.

        Args:
            gdf: Input GeoDataFrame.
            target_crs: Target CRS.

        Returns:
            Reprojected GeoDataFrame.
        """
        if gdf.crs is None:
            logger.warning("GeoDataFrame has no CRS; assuming EPSG:4269 (NAD83)")
            gdf = gdf.set_crs("EPSG:4269")
        reprojected = gdf.to_crs(target_crs)
        logger.info(f"Reprojected {len(gdf)} features from {gdf.crs} to {target_crs}")
        return reprojected

    @staticmethod
    @log_call
    def get_zone_elevation_source(
        zone_code: str, zone_gdf: gpd.GeoDataFrame
    ) -> dict[str, object]:
        """Determine elevation source for a zone.

        Args:
            zone_code: Flood zone code.
            zone_gdf: GeoDataFrame for this zone.

        Returns:
            Dict with 'source' key and relevant values.
        """
        if zone_code in DETAILED_ZONES:
            return {"source": "cross_sections", "field": "WSEL_REG"}
        elif zone_code in CONSTANT_BFE_ZONES:
            # AH zones use STATIC_BFE from polygon attributes
            if "STATIC_BFE" in zone_gdf.columns:
                values = zone_gdf["STATIC_BFE"].dropna().unique()
                return {"source": "static_bfe", "field": "STATIC_BFE", "values": values.tolist()}
            return {"source": "static_bfe", "field": "STATIC_BFE", "values": []}
        elif zone_code in DEPTH_ZONES:
            # AO zones use DEPTH from polygon attributes
            if "DEPTH" in zone_gdf.columns:
                values = zone_gdf["DEPTH"].dropna().unique()
                return {"source": "depth_field", "field": "DEPTH", "values": values.tolist()}
            return {"source": "depth_field", "field": "DEPTH", "values": [1.0]}
        elif zone_code == "AR":
            return {"source": "bfe_revert", "field": "BFE_REVERT"}
        else:
            return {"source": "none", "field": None}
