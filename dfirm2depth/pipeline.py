"""Pipeline - orchestrate full DFIRM to depth grid workflow."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np

from .config import GridSpec, PipelineConfig, ZoneConfig
from .cross_sections import CrossSections
from .depth import DepthGrid
from .infill import Infill
from .ingest import NfhlIngest
from .interpolate import Interpolate
from .logging_config import get_logger, log_call
from .mosaic import Mosaic
from .zones import FloodZones

logger = get_logger(__name__)


class Pipeline:
    """Orchestrate the full DFIRM-to-depth-grid workflow."""

    @staticmethod
    @log_call
    def run(config: PipelineConfig) -> Path:
        """Execute full pipeline from config.

        Args:
            config: Pipeline configuration.

        Returns:
            Path to final depth grid COG.
        """
        output_dir = Path(config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: Ingest
        logger.info("=== Step 1: Ingest NFHL data ===")
        aoi = NfhlIngest.load_aoi(config.aoi_path)

        if config.nfhl_gdb:
            layers = NfhlIngest.load_from_gdb(config.nfhl_gdb)
            hazard = layers.get("hazard_areas", gpd.GeoDataFrame())
            xs = layers.get("cross_sections")
            bfe = layers.get("bfe_lines")
        elif config.nfhl_dir:
            files = NfhlIngest.find_nfhl_files(config.nfhl_dir)
            hazard = NfhlIngest.load_hazard_areas(files["hazard_areas"]) if files["hazard_areas"] else gpd.GeoDataFrame()
            xs = NfhlIngest.load_cross_sections(files["cross_sections"]) if files["cross_sections"] else None
            bfe = NfhlIngest.load_bfe_lines(files["bfe_lines"]) if files["bfe_lines"] else None
        else:
            raise ValueError("Either nfhl_dir or nfhl_gdb must be specified")

        # Step 2: Validate
        logger.info("=== Step 2: Validate ===")
        report = NfhlIngest.validate(hazard, xs, aoi)
        report.print_report()
        if not report.is_valid:
            raise ValueError(f"NFHL validation failed: {report.summary}")

        # Step 3: DEM
        logger.info("=== Step 3: Acquire DEM ===")
        if config.dem_path and config.dem_source == "local":
            from .dem import DemAcquire
            dem_path = DemAcquire.from_file(config.dem_path, aoi, output_dir)
        elif config.dem_source == "usgs_3dep":
            from .dem import DemAcquire
            dem_path = DemAcquire.from_usgs_3dep(aoi, config.dem_resolution, output_dir)
        elif config.dem_path:
            dem_path = Path(config.dem_path)
        else:
            raise ValueError("No DEM source specified")

        grid_spec = Pipeline._derive_grid_spec(dem_path)

        # Step 4: Reproject vectors to DEM CRS
        logger.info("=== Step 4: Reproject to DEM CRS ===")
        hazard = FloodZones.reproject_to_crs(hazard, grid_spec.crs)
        aoi = FloodZones.reproject_to_crs(aoi, grid_spec.crs)
        if xs is not None:
            xs = FloodZones.reproject_to_crs(xs, grid_spec.crs)
        if bfe is not None:
            bfe = FloodZones.reproject_to_crs(bfe, grid_spec.crs)

        # Step 5: Zone prep
        logger.info("=== Step 5: Zone preparation ===")
        hazard = FloodZones.clip_to_aoi(hazard, aoi)

        if config.zones:
            zone_configs = config.zones
        else:
            zone_configs = FloodZones.classify_zones(hazard)

        # Step 6: Per-zone processing
        logger.info("=== Step 6: Per-zone processing ===")
        zone_cogs = []
        for zc in zone_configs:
            if zc.method == "exclude" or zc.method == "skip":
                logger.info(f"Skipping zone {zc.zone_code} (method={zc.method})")
                continue

            zone_gdf = FloodZones.extract_zone(hazard, zc.zone_code)
            if zone_gdf.empty:
                logger.warning(f"No features for zone {zc.zone_code}")
                continue

            cog_path = Pipeline.run_zone(
                zone_config=zc,
                hazard=zone_gdf,
                xs=xs,
                bfe=bfe,
                dem_path=dem_path,
                grid_spec=grid_spec,
                output_dir=output_dir,
            )
            if cog_path is not None:
                zone_cogs.append(cog_path)

        # Step 7: Mosaic
        logger.info("=== Step 7: Mosaic ===")
        final_path = output_dir / "depth_final.tif"
        Mosaic.merge_zone_grids(zone_cogs, grid_spec, final_path)

        # Step 8: Optional QA + STAC
        if config.generate_stac:
            logger.info("=== Step 8: STAC catalog ===")
            try:
                from .stac import StacCatalog
                StacCatalog.create_item(final_path, grid_spec, output_dir)
            except ImportError:
                logger.warning("pystac not installed; skipping STAC catalog")

        logger.info(f"Pipeline complete: {final_path}")
        return final_path

    @staticmethod
    @log_call
    def run_from_yaml(yaml_path: str | Path) -> Path:
        """Load config from YAML and run pipeline.

        Args:
            yaml_path: Path to YAML config file.

        Returns:
            Path to final depth grid COG.
        """
        config = PipelineConfig.from_yaml(yaml_path)
        return Pipeline.run(config)

    @staticmethod
    @log_call
    def run_zone(
        zone_config: ZoneConfig,
        hazard: gpd.GeoDataFrame,
        xs: gpd.GeoDataFrame | None,
        bfe: gpd.GeoDataFrame | None,
        dem_path: str | Path,
        grid_spec: GridSpec,
        output_dir: str | Path,
    ) -> Path | None:
        """Process a single flood zone.

        Args:
            zone_config: Zone processing configuration.
            hazard: Zone polygon GeoDataFrame.
            xs: Cross-section GeoDataFrame (may be None).
            bfe: BFE line GeoDataFrame (may be None).
            dem_path: Path to DEM raster.
            grid_spec: Grid specification.
            output_dir: Output directory.

        Returns:
            Path to zone depth COG, or None if zone was skipped.
        """
        output_dir = Path(output_dir)
        zone_code = zone_config.zone_code
        method = zone_config.method

        logger.info(f"Processing zone {zone_code} with method={method}")

        # Rasterize zone mask
        zone_mask = FloodZones.rasterize_zone(hazard, grid_spec)
        if not zone_mask.any():
            logger.warning(f"Zone {zone_code} mask is empty after rasterization")
            return None

        # Dispatch based on method
        if method in ("tin", "idw"):
            if xs is None or xs.empty:
                logger.warning(f"No cross-sections for zone {zone_code}; skipping")
                return None

            # Build WSE points
            wse_points_gdf = CrossSections.build_wse_points(
                xs_gdf=xs,
                zone_gdf=hazard,
                dem_path=dem_path,
                bfe_gdf=bfe,
                densify_spacing=grid_spec.resolution,
            )

            if wse_points_gdf.empty or "WSEL_REG" not in wse_points_gdf.columns:
                logger.warning(f"No valid WSE points for zone {zone_code}")
                return None

            # Convert to numpy array (x, y, wsel)
            coords = np.column_stack([
                wse_points_gdf.geometry.x.values,
                wse_points_gdf.geometry.y.values,
                wse_points_gdf["WSEL_REG"].values,
            ])

            # Interpolate
            if method == "tin":
                wse_grid = Interpolate.tin(coords, grid_spec, zone_mask)
            else:
                wse_grid = Interpolate.idw(
                    coords, grid_spec,
                    power=zone_config.idw_power,
                    k=zone_config.idw_max_points,
                    zone_mask=zone_mask,
                )

            # Compute depth
            depth = DepthGrid.compute(wse_grid, dem_path, grid_spec, zone_mask)

        elif method == "constant_surface":
            # AH zones - use STATIC_BFE
            elev_info = FloodZones.get_zone_elevation_source(zone_code, hazard)
            values = elev_info.get("values", [])
            if not values:
                logger.warning(f"No STATIC_BFE values for zone {zone_code}")
                return None

            # Use mean if multiple values
            elevation = float(np.mean(values))
            depth = DepthGrid.constant_surface(elevation, dem_path, grid_spec, zone_mask)

        elif method == "depth_above_ground":
            # AO zones - use DEPTH field
            elev_info = FloodZones.get_zone_elevation_source(zone_code, hazard)
            values = elev_info.get("values", [1.0])
            depth_value = float(values[0]) if values else 1.0
            depth = DepthGrid.constant_depth(depth_value, grid_spec, zone_mask)

        else:
            logger.warning(f"Unknown method {method} for zone {zone_code}")
            return None

        # Infill dry patches
        depth = Infill.fill_dry_patches(depth, zone_mask, zone_config.nominal_depth)

        # Save as COG
        cog_path = output_dir / f"depth_{zone_code}.tif"
        DepthGrid.save_as_cog(depth, grid_spec, cog_path)

        return cog_path

    @staticmethod
    def _derive_grid_spec(dem_path: str | Path) -> GridSpec:
        """Derive GridSpec from DEM metadata.

        Args:
            dem_path: Path to DEM raster.

        Returns:
            GridSpec derived from DEM.
        """
        import rasterio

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
