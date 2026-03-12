# dfirm2depth - FEMA DFIRM to Depth Grid

## Project Overview

Automated conversion of FEMA Digital Flood Insurance Rate Maps (DFIRMs) to depth grids using cloud-native Python. Takes an Area of Interest, NFHL flood hazard data, and a DEM, then produces a Cloud Optimized GeoTIFF (COG) depth grid.

## Architecture

- **Static class pattern**: All processing modules are classes with `@staticmethod` methods
- **`@log_call` decorator**: On every public method for automatic logging/timing
- **`pathlib.Path` everywhere**: Accept `str | Path`, convert at entry
- **Frozen dataclasses**: For all config and result containers
- **Validation framework**: `ValidationSeverity` enum, `ValidationResult`, `ValidationReport`
- **Lazy loading**: Optional deps (pystac, duckdb, marimo) only loaded on use

## Key Modules

| Module | Class | Purpose |
|--------|-------|---------|
| `ingest.py` | `NfhlIngest` | Load NFHL shapefiles/GDB → GeoParquet |
| `dem.py` | `DemAcquire` | USGS 3DEP download + COG normalization |
| `zones.py` | `FloodZones` | Clip, filter, dissolve, zone dispatch |
| `cross_sections.py` | `CrossSections` | XS to points, WSEL assignment |
| `interpolate.py` | `Interpolate` | TIN + IDW via scipy |
| `depth.py` | `DepthGrid` | WSE minus DEM, masking, COG output |
| `infill.py` | `Infill` | Dry patch fill (0.1 ft nominal) |
| `mosaic.py` | `Mosaic` | Merge zone COGs to final depth grid |
| `pipeline.py` | `Pipeline` | Orchestrate full workflow |
| `cli.py` | Typer app | CLI entry points |

## Zone Processing Tiers

| Tier | Zones | Method |
|------|-------|--------|
| 1 - Detailed | AE, VE | TIN/IDW interpolation from cross-sections |
| 2 - Flat | AH | Constant surface from STATIC_BFE |
| 2 - Sheet | AO | Depth above ground from DEPTH field |
| 3 - Approx | A, V | Skip (no BFE data) or user-supplied WSEL |
| 4 - Non-SFHA | X, D | Excluded |

## Elevation Source Priority

1. WSEL_REG from S_XS cross-sections
2. ELEV from S_BFE lines
3. STATIC_BFE from S_FLD_HAZ_AR polygons (AH zones)
4. DEPTH from S_FLD_HAZ_AR polygons (AO zones)

## CRS Management

- NFHL arrives in NAD83 (EPSG:4269)
- All vectors reprojected to DEM CRS immediately after loading
- All raster operations align to GridSpec derived from DEM

## Commands

```bash
uv run dfirm2depth run <config.yaml>        # Full pipeline
uv run dfirm2depth validate <nfhl_dir> <aoi> # Pre-flight validation
uv run dfirm2depth dem <aoi>                 # DEM acquisition only
uv run dfirm2depth qa <depth_cog>            # Quality assurance
uv run pytest tests/ -m "not integration"    # Unit tests
```

## File Formats

- **Input vectors**: Shapefile, GDB, GeoJSON, GeoParquet
- **Internal vectors**: GeoParquet (ZSTD, bbox metadata)
- **All rasters**: Cloud Optimized GeoTIFF (COG)
- **Config**: YAML parsed into frozen dataclasses
