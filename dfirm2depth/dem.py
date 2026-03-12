"""DEM acquisition - USGS 3DEP download and COG normalization.

Adapted from ras-commander Usgs3depAws.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling

from .config import GridSpec
from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class DemAcquire:
    """DEM acquisition from local files or USGS 3DEP AWS."""

    S3_BASE_URL = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation"
    TILE_INDEX_API = "https://index.nationalmap.gov/arcgis/rest/services/3DEPElevationIndex/MapServer"

    LAYER_IDS = {
        1: 19,
        3: 20,
        10: 22,
        30: 23,
    }

    @staticmethod
    @log_call
    def from_file(
        path: str | Path,
        aoi: gpd.GeoDataFrame,
        output_dir: str | Path,
    ) -> Path:
        """Clip existing DEM to AOI and convert to COG.

        Args:
            path: Path to input DEM.
            aoi: Area of interest GeoDataFrame.
            output_dir: Output directory.

        Returns:
            Path to clipped COG DEM.
        """
        path = Path(path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "dem_clipped.tif"

        with rasterio.open(path) as src:
            # Reproject AOI to DEM CRS
            aoi_reproj = aoi.to_crs(src.crs)
            bounds = aoi_reproj.total_bounds  # (minx, miny, maxx, maxy)

            window = src.window(*bounds)
            window = window.round_offsets().round_lengths()

            transform = src.window_transform(window)
            data = src.read(1, window=window)

            profile = src.profile.copy()
            profile.update(
                width=window.width,
                height=window.height,
                transform=transform,
            )

        # Write clipped
        temp_path = output_path.with_suffix(".tmp.tif")
        with rasterio.open(temp_path, "w", **profile) as dst:
            dst.write(data, 1)

        # Convert to COG
        DemAcquire.to_cog(temp_path, output_path)
        temp_path.unlink(missing_ok=True)

        logger.info(f"Clipped DEM to AOI: {output_path}")
        return output_path

    @staticmethod
    @log_call
    def from_usgs_3dep(
        aoi: gpd.GeoDataFrame,
        resolution: int = 10,
        output_dir: str | Path = Path("."),
    ) -> Path:
        """Download DEM from USGS 3DEP AWS S3.

        Args:
            aoi: Area of interest GeoDataFrame.
            resolution: DEM resolution in meters (1, 10, or 30).
            output_dir: Output directory.

        Returns:
            Path to downloaded and processed COG DEM.
        """
        import requests

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Get AOI bounds in EPSG:4269 (NAD83) for querying
        aoi_4269 = aoi.to_crs("EPSG:4269")
        bounds = aoi_4269.total_bounds  # (minx, miny, maxx, maxy)

        # Query tile index
        tile_urls = DemAcquire._query_tile_index(bounds, resolution)
        if not tile_urls:
            raise RuntimeError(f"No USGS 3DEP tiles found for AOI at {resolution}m resolution")

        logger.info(f"Found {len(tile_urls)} tiles at {resolution}m resolution")

        # Download tiles
        tile_paths = []
        tile_dir = output_dir / "tiles"
        tile_dir.mkdir(exist_ok=True)

        for url in tile_urls:
            tile_path = DemAcquire._download_tile(url, tile_dir)
            if tile_path:
                tile_paths.append(tile_path)

        if not tile_paths:
            raise RuntimeError("Failed to download any DEM tiles")

        # Create VRT and clip to AOI
        if len(tile_paths) == 1:
            merged_path = tile_paths[0]
        else:
            merged_path = DemAcquire._create_vrt(tile_paths, output_dir / "dem_mosaic.vrt")

        # Clip and convert to COG
        output_path = output_dir / f"dem_{resolution}m.tif"
        DemAcquire._clip_and_cog(merged_path, aoi, output_path)

        logger.info(f"USGS 3DEP DEM: {output_path}")
        return output_path

    @staticmethod
    @log_call
    def to_cog(input_path: str | Path, output_path: str | Path) -> Path:
        """Convert any raster to COG with overviews.

        Args:
            input_path: Input raster path.
            output_path: Output COG path.

        Returns:
            Path to COG file.
        """
        input_path = Path(input_path)
        output_path = Path(output_path)

        try:
            from rio_cogeo.cogeo import cog_translate
            from rio_cogeo.profiles import cog_profiles

            cog_profile = cog_profiles.get("deflate")
            cog_translate(
                str(input_path),
                str(output_path),
                cog_profile,
                overview_level=4,
                overview_resampling="nearest",
                quiet=True,
            )
        except ImportError:
            # Fallback: copy with tiling
            with rasterio.open(input_path) as src:
                profile = src.profile.copy()
                profile.update(
                    driver="GTiff",
                    compress="deflate",
                    tiled=True,
                    blockxsize=512,
                    blockysize=512,
                )
                with rasterio.open(output_path, "w", **profile) as dst:
                    for i in range(1, src.count + 1):
                        dst.write(src.read(i), i)

        logger.info(f"Created COG: {output_path}")
        return output_path

    @staticmethod
    @log_call
    def derive_grid_spec(dem_path: str | Path) -> GridSpec:
        """Read DEM metadata and create GridSpec.

        Args:
            dem_path: Path to DEM raster.

        Returns:
            GridSpec derived from DEM.
        """
        dem_path = Path(dem_path)
        with rasterio.open(dem_path) as src:
            return GridSpec(
                crs=src.crs,
                transform=src.transform,
                width=src.width,
                height=src.height,
                resolution=src.res[0],
                bounds=tuple(src.bounds),
                nodata=src.nodata if src.nodata is not None else -9999.0,
            )

    @staticmethod
    @log_call
    def convert_vertical_units(
        dem_path: str | Path, from_unit: str, to_unit: str
    ) -> Path:
        """Convert DEM vertical units (meters <-> feet).

        Args:
            dem_path: Path to DEM.
            from_unit: Source unit ("meters" or "feet").
            to_unit: Target unit ("meters" or "feet").

        Returns:
            Path to converted DEM (overwrites input).
        """
        dem_path = Path(dem_path)

        if from_unit == to_unit:
            return dem_path

        if from_unit == "meters" and to_unit == "feet":
            factor = 3.28084
        elif from_unit == "feet" and to_unit == "meters":
            factor = 0.3048
        else:
            raise ValueError(f"Unsupported unit conversion: {from_unit} -> {to_unit}")

        with rasterio.open(dem_path, "r+") as src:
            data = src.read(1)
            nodata = src.nodata
            if nodata is not None:
                mask = data != nodata
                data[mask] = data[mask] * factor
            else:
                data = data * factor
            src.write(data, 1)

        logger.info(f"Converted DEM from {from_unit} to {to_unit}")
        return dem_path

    @staticmethod
    def _query_tile_index(bounds: tuple, resolution: int) -> list[str]:
        """Query USGS 3DEP tile index for tiles covering bounds.

        Args:
            bounds: (minx, miny, maxx, maxy) in EPSG:4269.
            resolution: DEM resolution.

        Returns:
            List of tile download URLs.
        """
        import requests

        layer_id = DemAcquire.LAYER_IDS.get(resolution)
        if layer_id is None:
            raise ValueError(f"Resolution {resolution}m not supported. Use 1, 10, or 30.")

        minx, miny, maxx, maxy = bounds
        geometry = f"{minx},{miny},{maxx},{maxy}"

        url = f"{DemAcquire.TILE_INDEX_API}/{layer_id}/query"
        params = {
            "geometry": geometry,
            "geometryType": "esriGeometryEnvelope",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "downloadURL,publicURL,bestResolution",
            "returnGeometry": "false",
            "f": "json",
            "inSR": "4269",
        }

        try:
            response = requests.get(url, params=params, timeout=60)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            logger.error(f"Failed to query tile index: {e}")
            return []

        urls = []
        for feature in data.get("features", []):
            attrs = feature.get("attributes", {})
            download_url = attrs.get("downloadURL") or attrs.get("publicURL")
            if download_url:
                urls.append(download_url)

        return urls

    @staticmethod
    def _download_tile(url: str, output_dir: Path) -> Path | None:
        """Download a single DEM tile.

        Args:
            url: Download URL.
            output_dir: Directory to save tile.

        Returns:
            Path to downloaded tile, or None on failure.
        """
        import requests
        from urllib.parse import urlparse

        filename = Path(urlparse(url).path).name
        output_path = output_dir / filename

        if output_path.exists():
            logger.debug(f"Tile already exists: {filename}")
            return output_path

        try:
            response = requests.get(url, timeout=300, stream=True)
            response.raise_for_status()
            with open(output_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            logger.info(f"Downloaded tile: {filename}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to download {filename}: {e}")
            return None

    @staticmethod
    def _create_vrt(tile_paths: list[Path], vrt_path: Path) -> Path:
        """Create VRT mosaic from multiple tiles.

        Args:
            tile_paths: List of tile file paths.
            vrt_path: Output VRT path.

        Returns:
            Path to VRT file.
        """
        from rasterio.merge import merge

        datasets = [rasterio.open(p) for p in tile_paths]
        try:
            mosaic, mosaic_transform = merge(datasets)
        finally:
            for ds in datasets:
                ds.close()

        # Write as temporary GeoTIFF (VRT creation needs GDAL CLI)
        profile = datasets[0].profile.copy()
        profile.update(
            driver="GTiff",
            width=mosaic.shape[2],
            height=mosaic.shape[1],
            transform=mosaic_transform,
        )

        temp_path = vrt_path.with_suffix(".tif")
        with rasterio.open(temp_path, "w", **profile) as dst:
            dst.write(mosaic)

        logger.info(f"Created mosaic from {len(tile_paths)} tiles")
        return temp_path

    @staticmethod
    def _clip_and_cog(raster_path: Path, aoi: gpd.GeoDataFrame, output_path: Path) -> Path:
        """Clip raster to AOI bounds and convert to COG.

        Args:
            raster_path: Input raster path.
            aoi: Area of interest.
            output_path: Output COG path.

        Returns:
            Path to COG.
        """
        with rasterio.open(raster_path) as src:
            aoi_reproj = aoi.to_crs(src.crs)
            bounds = aoi_reproj.total_bounds

            window = src.window(*bounds)
            window = window.round_offsets().round_lengths()

            transform = src.window_transform(window)
            data = src.read(1, window=window)

            profile = src.profile.copy()
            profile.update(
                width=int(window.width),
                height=int(window.height),
                transform=transform,
            )

        temp_path = output_path.with_suffix(".tmp.tif")
        with rasterio.open(temp_path, "w", **profile) as dst:
            dst.write(data, 1)

        DemAcquire.to_cog(temp_path, output_path)
        temp_path.unlink(missing_ok=True)

        return output_path
