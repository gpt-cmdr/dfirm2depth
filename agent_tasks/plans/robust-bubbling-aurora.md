# Plan: dfirm2depth - FEMA DFIRM to Depth Grid (Cloud-Native Python)

## Context

FEMA publishes Digital Flood Insurance Rate Maps (DFIRMs) through the National Flood Hazard Layer (NFHL), but these maps show flood zone boundaries - not depth. Converting DFIRM data to depth grids is a multi-step GIS workflow traditionally done manually in ArcGIS (documented in [FEMA tutorial](https://www.youtube.com/watch?v=DtN8CytbkXg)). This project automates that workflow using cloud-native Python tooling.

**dfirm2depth** is a new open-source repository in the ras-commander family. It takes an Area of Interest, NFHL flood hazard data, and a DEM, then produces a cloud-optimized depth grid (COG) suitable for Hazus and other flood risk analysis tools.

## Architecture Decisions

### Design patterns (from ras-commander)
- **Static class pattern**: All processing modules are classes with `@staticmethod` methods, no instantiation
- **`@log_call` decorator**: On every public method for automatic logging/timing
- **`pathlib.Path` everywhere**: Accept `str | Path`, convert at entry
- **Frozen dataclasses**: For all config and result containers
- **Validation framework**: `ValidationSeverity` enum (INFO/WARNING/ERROR/CRITICAL), `ValidationResult`, `ValidationReport`
- **Lazy loading**: Optional deps (pystac, duckdb, marimo) only loaded on use
- **Hatchling build**: Modern UV-native build system
- **Comprehensive `.claude/` directory**: Rules, agents, skills mirroring ras-commander structure

### Key technical decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Interpolation method | **TIN (LinearNDInterpolator)** default, IDW option | TIN better represents linear WSE between cross-sections per FEMA guidance; IDW available for compatibility with video tutorial |
| DEM acquisition | **Copy/adapt ~300 lines from Usgs3depAws** | Standalone tool should not depend on entire ras-commander; adapted code covers tile discovery, download, VRT, COG only |
| NFHL acquisition | **Local files primary, REST API as convenience** | Engineering firms typically download from FEMA MSC; REST API (hazards.fema.gov/arcgis) available for automation |
| Raster format | **COG** for all outputs | Single-surface rasters, not multidimensional; COG is most interoperable |
| Vector format | **GeoParquet** internally | Cloud-native, fast I/O, bbox filtering, ZSTD compression |
| IDW library | **scipy.spatial.cKDTree** | Fastest for gridded output, controllable power/neighbors |
| TIN library | **scipy.interpolate.LinearNDInterpolator** | Delaunay triangulation with linear interp between XS |
| CLI framework | **Typer + Rich** | Auto type inference, rich help formatting |
| Example format | **Marimo (.py)** | User-specified; git-friendly, reactive DAG, reproducible |
| Config format | **YAML** parsed into frozen dataclasses | Human-readable, simple, matches engineering workflow |

### Elevation source priority (per FEMA guidance)
1. **WSEL_REG** from S_XS cross-sections (regulatory 1% annual chance WSE)
2. **ELEV** from S_BFE lines (Base Flood Elevation contours)
3. **STATIC_BFE** from S_FLD_HAZ_AR polygons (for AH zones)
4. **DEPTH** from S_FLD_HAZ_AR polygons (for AO zones - relative depth, not absolute)
5. **No data** for Zone A approximate study areas (flag for user decision)

### Zone processing tiers

| Tier | Zones | Method | Elevation Source |
|------|-------|--------|-----------------|
| 1 - Detailed | AE, VE | TIN/IDW interpolation from cross-sections | WSEL_REG + S_BFE ELEV |
| 2 - Flat/Shallow | AH | Constant surface | STATIC_BFE on polygon |
| 2 - Sheet flow | AO | Depth above ground | DEPTH on polygon (1, 2, or 3 ft) |
| 3 - Approximate | A, V | Flag/skip (no BFE data) | Optional user-supplied WSEL |
| 4 - Non-SFHA | X, D | Excluded | N/A |
| Special | AR | Levee-dependent | BFE_REVERT |

## Directory Structure

```
C:\GH\dfirm2depth\
├── .claude\
│   ├── settings.json
│   ├── rules\
│   │   ├── python\
│   │   │   ├── static-classes.md
│   │   │   ├── decorators.md
│   │   │   ├── path-handling.md
│   │   │   └── naming-conventions.md
│   │   ├── gis\
│   │   │   ├── cloud-native-formats.md
│   │   │   ├── crs-handling.md
│   │   │   └── raster-alignment.md
│   │   ├── fema\
│   │   │   ├── dfirm-schema.md
│   │   │   ├── flood-zones.md
│   │   │   └── cross-sections.md
│   │   └── validation\
│   │       └── validation-patterns.md
│   ├── agents\
│   │   ├── pipeline-specialist.md
│   │   ├── gis-raster-specialist.md
│   │   └── fema-domain-specialist.md
│   └── skills\
│       └── run-pipeline\
│           └── SKILL.md
├── dfirm2depth\                          # Main package
│   ├── __init__.py                       # Public API, lazy loading
│   ├── logging_config.py                 # get_logger(), setup_logging(), @log_call
│   ├── decorators.py                     # @validate_paths
│   ├── config.py                         # GridSpec, ZoneConfig, PipelineConfig dataclasses
│   ├── validation.py                     # ValidationSeverity, ValidationResult, ValidationReport
│   ├── ingest.py                         # NfhlIngest - load NFHL shapefiles/GDB → GeoParquet
│   ├── nfhl_rest.py                      # NfhlRest - FEMA ArcGIS REST API client (optional)
│   ├── dem.py                            # DemAcquire - USGS 3DEP download + COG normalization
│   ├── zones.py                          # FloodZones - clip, filter, dissolve, zone dispatch
│   ├── cross_sections.py                 # CrossSections - XS to points, WSEL assignment
│   ├── interpolate.py                    # Interpolate - TIN + IDW via scipy
│   ├── depth.py                          # DepthGrid - WSE minus DEM, masking, COG output
│   ├── infill.py                         # Infill - dry patch fill (0.1 ft nominal)
│   ├── mosaic.py                         # Mosaic - merge zone COGs to final depth grid
│   ├── pipeline.py                       # Pipeline - orchestrate full workflow
│   ├── qa.py                             # QualityAssurance - stats, DuckDB spatial QA
│   ├── stac.py                           # StacCatalog - STAC item/collection generation
│   └── cli.py                            # Typer CLI (run, validate, dem, qa)
├── examples\
│   ├── 01_quickstart.py                  # Marimo: end-to-end pipeline run
│   ├── 02_step_by_step.py               # Marimo: each stage visualized
│   ├── 03_zone_strategies.py            # Marimo: per-zone processing explained
│   ├── 04_dem_acquisition.py            # Marimo: DEM from USGS 3DEP
│   └── 05_qa_dashboard.py              # Marimo: QA with DuckDB + depth map
├── tests\
│   ├── conftest.py                       # Synthetic NFHL fixtures, sample DEM
│   ├── test_config.py
│   ├── test_ingest.py
│   ├── test_validation.py
│   ├── test_zones.py
│   ├── test_cross_sections.py
│   ├── test_interpolate.py
│   ├── test_depth.py
│   ├── test_infill.py
│   ├── test_mosaic.py
│   └── test_pipeline.py
├── agent_tasks\
│   └── plans\
├── pyproject.toml
├── CLAUDE.md
├── AGENTS.md
├── LICENSE                               # MIT
└── .gitignore
```

## Module Specifications

### `config.py` - Core Dataclasses

```python
@dataclass(frozen=True)
class GridSpec:
    """Raster alignment spec derived from DEM. Every raster op aligns to this."""
    crs: CRS
    transform: Affine
    width: int
    height: int
    resolution: float       # cell size in CRS units
    bounds: tuple           # (left, bottom, right, top)
    nodata: float

@dataclass(frozen=True)
class ZoneConfig:
    zone_code: str          # "AE", "AH", "AO", "A", etc.
    method: str             # "tin", "idw", "constant_surface", "depth_above_ground", "skip"
    idw_power: float = 2.0
    idw_max_points: int = 12
    nominal_depth: float = 0.1  # ft for infill

@dataclass(frozen=True)
class PipelineConfig:
    aoi_path: Path
    nfhl_dir: Path          # Directory containing S_FLD_HAZ_AR, S_XS, optionally S_BFE
    dem_path: Path | None   # None = auto-download from USGS 3DEP
    output_dir: Path
    dem_resolution: int = 10
    zones: list[ZoneConfig] = field(default_factory=list)  # Empty = auto-detect
    vertical_unit: str = "feet"
    generate_stac: bool = False

    @classmethod
    def from_yaml(cls, path: str | Path) -> "PipelineConfig": ...
```

### `ingest.py` - NfhlIngest (static class)

| Method | Purpose |
|--------|---------|
| `load_hazard_areas(path)` | Load S_FLD_HAZ_AR from shapefile or GDB layer |
| `load_cross_sections(path)` | Load S_XS from shapefile or GDB layer |
| `load_bfe_lines(path)` | Load S_BFE from shapefile or GDB layer |
| `load_aoi(path)` | Load AOI polygon (shapefile, GeoJSON, GeoParquet) |
| `load_from_gdb(gdb_path)` | Load all NFHL layers from FEMA geodatabase |
| `save_geoparquet(gdf, path)` | Write GeoDataFrame as optimized GeoParquet (ZSTD, bbox metadata) |
| `validate(hazard, xs, aoi)` | Pre-flight validation returning ValidationReport |

### `dem.py` - DemAcquire (static class, adapted from Usgs3depAws)

| Method | Purpose |
|--------|---------|
| `from_file(path, aoi, output_dir)` | Clip existing DEM to AOI, convert to COG |
| `from_usgs_3dep(aoi, resolution, output_dir)` | Download from AWS S3, mosaic, clip, COG |
| `to_cog(input_path, output_path)` | Convert any raster to COG with overviews |
| `derive_grid_spec(dem_path)` | Read DEM metadata → GridSpec |
| `convert_vertical_units(dem_path, from_unit, to_unit)` | meters ↔ feet conversion |

Reference implementation: `C:\GH\ras-commander\ras_commander\terrain\Usgs3depAws.py` (lines 53-858)

### `zones.py` - FloodZones (static class)

| Method | Purpose |
|--------|---------|
| `clip_to_aoi(hazard_gdf, aoi_gdf)` | Spatial clip |
| `extract_zone(hazard_gdf, zone_code)` | Filter by FLD_ZONE field |
| `create_sfha_boundary(hazard_gdf)` | SFHA_TF='T' → dissolve → inundation boundary |
| `detect_zones(hazard_gdf)` | List unique zone codes with feature counts |
| `classify_zones(hazard_gdf)` | Assign processing tier/method per zone |
| `rasterize_zone(zone_gdf, grid_spec)` | Zone polygon → boolean mask array |

### `cross_sections.py` - CrossSections (static class)

| Method | Purpose |
|--------|---------|
| `clip_to_zone(xs_gdf, zone_gdf)` | Spatial clip XS lines to zone boundary |
| `densify_lines(xs_gdf, spacing)` | Add vertices at regular spacing along XS lines |
| `lines_to_points(xs_gdf)` | Convert line vertices to points |
| `assign_wsel(points_gdf, xs_gdf)` | Transfer WSEL_REG from source XS to points |
| `incorporate_bfe(points_gdf, bfe_gdf)` | Add S_BFE elevation points |
| `sample_dem(points_gdf, dem_path)` | Sample DEM at point locations (fallback) |
| `build_wse_points(xs_gdf, zone_gdf, dem_path, bfe_gdf)` | Complete workflow |

### `interpolate.py` - Interpolate (static class)

| Method | Purpose |
|--------|---------|
| `tin(wse_points, grid_spec, zone_mask)` | TIN interpolation via LinearNDInterpolator (default) |
| `idw(wse_points, grid_spec, power, k, zone_mask)` | IDW via cKDTree |
| `_build_grid_coordinates(grid_spec)` | Grid cell centers as (N,2) array |

**TIN approach** (default): `scipy.interpolate.LinearNDInterpolator` creates a Delaunay triangulation from XS/BFE elevation points and interpolates linearly within each triangle. This is the physically correct representation of water surface between cross-sections.

**IDW approach** (option): `scipy.spatial.cKDTree` with `query(k=max_points)` + inverse-distance weighting with configurable power parameter. Matches the ArcGIS IDW tool from the video tutorial.

### `depth.py` - DepthGrid (static class)

| Method | Purpose |
|--------|---------|
| `compute(wse_grid, dem_path, grid_spec, zone_mask)` | depth = WSE - DEM, clipped ≥ 0, masked to zone |
| `constant_surface(elevation, dem_path, grid_spec, zone_mask)` | For AH zones: depth = BFE - DEM |
| `constant_depth(depth_value, grid_spec, zone_mask)` | For AO zones: uniform depth within zone |
| `save_as_cog(array, grid_spec, output_path)` | Write depth array as COG |

### `infill.py` - Infill (static class)

| Method | Purpose |
|--------|---------|
| `fill_dry_patches(depth_grid, zone_mask, nominal)` | Pixels inside zone with depth=0 → nominal depth |

### `mosaic.py` - Mosaic (static class)

| Method | Purpose |
|--------|---------|
| `merge_zone_grids(zone_cogs, grid_spec, output_path)` | Merge all zone COGs → final depth grid COG |

### `pipeline.py` - Pipeline (static class, orchestrator)

| Method | Purpose |
|--------|---------|
| `run(config)` | Execute full workflow, returns path to final COG |
| `run_from_yaml(yaml_path)` | Load config and run |
| `run_zone(zone_config, hazard, xs, bfe, dem, grid_spec, output_dir)` | Process single zone |

### `cli.py` - Typer CLI

```
dfirm2depth run <config.yaml> [--zones AE A] [--verbose]
dfirm2depth validate <nfhl_dir> <aoi>
dfirm2depth dem <aoi> [--resolution 10] [--output-dir .]
dfirm2depth qa <depth_cog> [--nfhl-dir ...]
```

## Pipeline Flow

```
1. INGEST (ingest.py)
   aoi.shp ──→ aoi.parquet
   S_FLD_HAZ_AR.shp ──→ hazard.parquet
   S_XS.shp ──→ xs.parquet
   S_BFE.shp (optional) ──→ bfe.parquet

2. VALIDATE (validation.py + ingest.py)
   Check required fields, CRS, geometry validity, elevation sanity, datum consistency

3. DEM ACQUIRE + NORMALIZE (dem.py)
   Local DEM or USGS 3DEP → clip to AOI → convert units → COG → derive GridSpec
   (GridSpec governs ALL subsequent raster operations)

4. REPROJECT (zones.py)
   Reproject all vectors from NAD83 (EPSG:4269) to DEM CRS

5. ZONE PREP (zones.py)
   Clip hazard to AOI → detect zones → classify tier → extract each zone

6. PER-ZONE PROCESSING (cross_sections.py → interpolate.py → depth.py → infill.py)
   For each zone:
   ├── Tier 1 (AE/VE): clip XS → densify → points → assign WSEL_REG + BFE → TIN/IDW → depth → infill → COG
   ├── Tier 2 AH: constant_surface(STATIC_BFE) → depth → infill → COG
   ├── Tier 2 AO: constant_depth(DEPTH) → COG
   └── Tier 3 (A): skip or user-supplied WSEL

7. MOSAIC (mosaic.py)
   All zone COGs → final depth grid COG

8. QA + STAC (qa.py, stac.py)
   Summary stats, DuckDB spatial QA, optional STAC catalog
```

## CRS Management

- **NFHL data** always arrives in NAD83 geographic (EPSG:4269)
- **DEM** may be UTM, State Plane, or geographic
- **Strategy**: Reproject all vectors to DEM CRS immediately after loading. All processing happens in DEM's projected CRS.
- **Vertical datum**: Compare V_DATUM field (NAVD88/NGVD29) against DEM vertical datum. Warn if mismatch, offer pyproj compound CRS conversion.
- **Units**: Compare LEN_UNIT field against DEM elevation units. Convert if mismatched.

## Edge Cases Handled

1. **Missing WSEL_REG**: Skip XS, warn. If >50% missing, downgrade zone to Tier 3.
2. **Mixed vertical datums**: Detect and warn. Support pyproj VERTCON conversion.
3. **Zone A (no BFE)**: Default skip with warning. Optional user-supplied WSEL.
4. **Overlapping streams**: Group XS by WTR_NM, process separately, take max WSEL at overlap.
5. **DEM doesn't cover full NFHL extent**: Clip NFHL to DEM extent, warn about partial coverage.
6. **AO missing DEPTH**: Default to 1 ft with warning.
7. **AR zones**: Use BFE_REVERT as WSEL, process as AR_REVERT zone type.

## pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "dfirm2depth"
version = "0.1.0"
description = "Automated FEMA DFIRM to Depth Grid conversion using cloud-native GIS tools"
readme = "README.md"
license = {text = "MIT"}
requires-python = ">=3.10"
authors = [{name = "CLB Engineering Corporation"}]
keywords = ["FEMA", "DFIRM", "NFHL", "depth-grid", "flood", "GIS", "cloud-native", "COG", "GeoParquet"]

dependencies = [
    "geopandas>=1.0.0",
    "pyogrio>=0.7.0",
    "rasterio>=1.3.0",
    "rio-cogeo>=5.0.0",
    "scipy>=1.10.0",
    "shapely>=2.0.0",
    "numpy>=1.24.0",
    "rioxarray>=0.14.0",
    "pyproj>=3.5.0",
    "pyyaml>=6.0",
    "typer>=0.9.0",
    "rich>=13.0.0",
    "tqdm>=4.65.0",
    "requests>=2.28.0",
]

[project.optional-dependencies]
stac = ["pystac>=1.8.0"]
qa = ["duckdb>=0.9.0"]
examples = ["marimo>=0.3.0", "leafmap>=0.30.0"]
dev = ["pytest>=7.0.0", "pytest-cov>=4.0.0", "ruff>=0.3.0", "dfirm2depth[stac,qa,examples]"]
all = ["dfirm2depth[stac,qa,examples]"]

[project.scripts]
dfirm2depth = "dfirm2depth.cli:app"

[tool.hatch.build.targets.wheel]
packages = ["dfirm2depth"]

[tool.ruff]
target-version = "py310"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "W", "UP", "B", "SIM"]

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = ["integration: tests requiring network access or real NFHL data"]
```

## Implementation Sequence

Build incrementally, each step producing a committable unit:

| Step | Files | Description |
|------|-------|-------------|
| 1 | `pyproject.toml`, `.gitignore`, `LICENSE`, `CLAUDE.md`, `AGENTS.md` | Repo skeleton + UV init |
| 2 | `logging_config.py`, `decorators.py`, `validation.py`, `config.py` | Foundation: logging, decorators, validation framework, dataclasses |
| 3 | `ingest.py` | NFHL loading (shapefile + GDB) → GeoParquet |
| 4 | `zones.py` | Clip, filter, dissolve, zone classification |
| 5 | `cross_sections.py` | XS processing, WSEL assignment, BFE incorporation |
| 6 | `interpolate.py` | TIN + IDW interpolation (scipy) |
| 7 | `depth.py`, `infill.py` | Depth calculation, zone masking, dry patch fill |
| 8 | `mosaic.py` | Multi-zone merge to final COG |
| 9 | `pipeline.py` | Orchestrator wiring all modules together |
| 10 | `cli.py` | Typer CLI entry points |
| 11 | `dem.py` | DEM acquisition (adapted from Usgs3depAws) |
| 12 | `qa.py`, `stac.py` | Optional QA + STAC catalog |
| 13 | `nfhl_rest.py` | Optional FEMA REST API download |
| 14 | `.claude/rules/`, `.claude/agents/` | Agent infrastructure |
| 15 | `tests/` | Test suite with synthetic fixtures |
| 16 | `examples/` | Marimo notebooks |

## Critical Reference Files

| File | Why |
|------|-----|
| `C:\GH\ras-commander\ras_commander\terrain\Usgs3depAws.py` | DEM download logic to adapt |
| `C:\GH\ras-commander\ras_commander\LoggingConfig.py` | Logging pattern to replicate |
| `C:\GH\ras-commander\ras_commander\Decorators.py` | Decorator pattern to replicate |
| `C:\GH\ras-commander\.claude\rules\python\static-classes.md` | Static class pattern reference |
| `C:\GH\ras-commander\.claude\rules\validation\validation-patterns.md` | Validation framework reference |
| `H:\CLB_Claws\UberClaw\workspace\rules\gis-cloud-native.md` | Cloud-native GIS stack guidance |

## YAML Config Example

```yaml
aoi: "data/aoi.shp"

nfhl:
  directory: "data/NFHL"        # Expects S_FLD_HAZ_AR.shp, S_XS.shp, optionally S_BFE.shp
  # OR
  geodatabase: "data/NFHL_48201C.gdb"  # FEMA county geodatabase

dem:
  source: "usgs_3dep"           # "local" or "usgs_3dep"
  path: null                    # Required if source is "local"
  resolution: 10                # 1, 10, or 30 (meters) for usgs_3dep

output:
  directory: "output"
  generate_stac: false

zones:                          # Optional: auto-detect if omitted
  - code: "AE"
    method: "tin"               # "tin" (default) or "idw"
  - code: "AH"
    method: "constant_surface"
  - code: "AO"
    method: "depth_above_ground"

options:
  idw_power: 2.0
  idw_max_points: 12
  nominal_infill_depth: 0.1     # feet
  vertical_unit: "feet"
```

## Verification Plan

1. **Unit tests**: Run `uv run pytest tests/ -m "not integration"` - tests each module with synthetic NFHL data (small polygons, known XS elevations, tiny DEM raster)
2. **Integration test**: Download real NFHL county data + USGS 3DEP, run full pipeline, verify output COG opens in QGIS and shows plausible depths
3. **CLI test**: `dfirm2depth validate data/NFHL data/aoi.shp` should produce a clean validation report
4. **CLI test**: `dfirm2depth run config.yaml` should produce `output/depth_final.tif` (COG)
5. **QA test**: `dfirm2depth qa output/depth_final.tif` should report min/max/mean depth within expected ranges
6. **Marimo test**: `uv run marimo edit examples/01_quickstart.py` should render and execute
7. **COG validation**: `rio cogeo validate output/depth_final.tif` should report valid COG structure

## Data Gaps Identified

1. **No test NFHL data in repo**: Need to create synthetic fixtures in `tests/conftest.py` with correct FEMA field schemas (FLD_ZONE, SFHA_TF, WSEL_REG, etc.)
2. **FEMA REST API pagination**: Layer 28 maxRecordCount=2000; need offset-based pagination for large queries
3. **Vertical datum conversion**: pyproj supports NAVD88↔NGVD29 via compound CRS but requires PROJ grid files; document this dependency
4. **S_BFE availability**: Not all NFHL datasets include S_BFE.shp; must be optional in pipeline
5. **Marimo geospatial integration**: leafmap supports marimo but some interactive map widgets may need testing
