"""FEMA NFHL ArcGIS REST API client (optional convenience layer)."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
from shapely.geometry import box, shape

from .logging_config import get_logger, log_call

logger = get_logger(__name__)

# FEMA NFHL REST service
NFHL_SERVICE_URL = "https://hazards.fema.gov/gis/nfhl/rest/services/public/NFHL/MapServer"

# Layer IDs
LAYER_IDS = {
    "S_FLD_HAZ_AR": 28,
    "S_XS": 14,
    "S_BFE": 12,
}


class NfhlRest:
    """FEMA NFHL ArcGIS REST API client for downloading flood data."""

    @staticmethod
    @log_call
    def query_layer(
        layer_name: str,
        bbox: tuple[float, float, float, float],
        output_path: str | Path | None = None,
        max_records: int = 2000,
    ) -> gpd.GeoDataFrame:
        """Query an NFHL layer by bounding box with pagination.

        Args:
            layer_name: NFHL layer name (e.g. "S_FLD_HAZ_AR").
            bbox: Bounding box (minx, miny, maxx, maxy) in EPSG:4269.
            output_path: Optional path to save as GeoParquet.
            max_records: Max records per request (API limit is 2000).

        Returns:
            GeoDataFrame with query results.
        """
        import requests

        layer_id = LAYER_IDS.get(layer_name)
        if layer_id is None:
            raise ValueError(f"Unknown layer: {layer_name}. Use one of {list(LAYER_IDS.keys())}")

        url = f"{NFHL_SERVICE_URL}/{layer_id}/query"
        minx, miny, maxx, maxy = bbox
        geometry = f"{minx},{miny},{maxx},{maxy}"

        all_features = []
        offset = 0

        while True:
            params = {
                "geometry": geometry,
                "geometryType": "esriGeometryEnvelope",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": "*",
                "returnGeometry": "true",
                "f": "geojson",
                "inSR": "4269",
                "outSR": "4269",
                "resultOffset": offset,
                "resultRecordCount": max_records,
            }

            response = requests.get(url, params=params, timeout=120)
            response.raise_for_status()
            data = response.json()

            features = data.get("features", [])
            if not features:
                break

            all_features.extend(features)
            logger.info(f"Fetched {len(features)} features (offset={offset})")

            if len(features) < max_records:
                break
            offset += max_records

        if not all_features:
            logger.warning(f"No features returned for {layer_name}")
            return gpd.GeoDataFrame()

        # Build GeoDataFrame from GeoJSON features
        geojson = {"type": "FeatureCollection", "features": all_features}
        gdf = gpd.GeoDataFrame.from_features(geojson, crs="EPSG:4269")

        logger.info(f"Downloaded {len(gdf)} {layer_name} features")

        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            gdf.to_parquet(output_path, compression="zstd")
            logger.info(f"Saved to {output_path}")

        return gdf

    @staticmethod
    @log_call
    def download_nfhl(
        bbox: tuple[float, float, float, float],
        output_dir: str | Path,
        layers: list[str] | None = None,
    ) -> dict[str, gpd.GeoDataFrame]:
        """Download multiple NFHL layers for a bounding box.

        Args:
            bbox: Bounding box (minx, miny, maxx, maxy) in EPSG:4269.
            output_dir: Directory to save GeoParquet files.
            layers: Layer names to download (default: all).

        Returns:
            Dictionary mapping layer names to GeoDataFrames.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if layers is None:
            layers = list(LAYER_IDS.keys())

        result = {}
        for layer_name in layers:
            try:
                output_path = output_dir / f"{layer_name}.parquet"
                gdf = NfhlRest.query_layer(layer_name, bbox, output_path)
                result[layer_name] = gdf
            except Exception as e:
                logger.error(f"Failed to download {layer_name}: {e}")

        return result

    @staticmethod
    @log_call
    def get_bbox_from_aoi(aoi: gpd.GeoDataFrame) -> tuple[float, float, float, float]:
        """Get bounding box in EPSG:4269 from an AOI GeoDataFrame.

        Args:
            aoi: Area of interest GeoDataFrame.

        Returns:
            Bounding box (minx, miny, maxx, maxy) in EPSG:4269.
        """
        aoi_4269 = aoi.to_crs("EPSG:4269")
        bounds = aoi_4269.total_bounds
        return (bounds[0], bounds[1], bounds[2], bounds[3])
