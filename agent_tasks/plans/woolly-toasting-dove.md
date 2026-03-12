# Plan: Comprehensive dfirm2depth Marimo Notebook - Calhoun County, FL (Holliman Branch)

## Context

The existing marimo notebooks (examples/01-05) are threadbare documentation-only stubs with no actual data loading, processing, or visualization. We need a single, well-organized marimo notebook that:

1. Runs the full dfirm2depth pipeline on **real FEMA data** (Calhoun County, FL — focused on Holliman Branch)
2. Produces **figures at every step** so a human can see exactly what each operation does
3. Includes a link to FEMA FRISEL for downloading the HEC-RAS model for comparison
4. Demonstrates the complete workflow from raw NFHL shapefiles to final depth grid COG

### Scope Decision
- **County-wide overview** for data exploration (load all shapefiles, show zone distribution)
- **Zoom into Holliman Branch** for actual processing — faster execution, cleaner figures, direct comparison with HEC-RAS model at `Holliman_Branch/hec_RAS/`
- **Cache-aware DEM**: check output dir for existing DEM before downloading from USGS 3DEP

### Why Calhoun County / Holliman Branch?
- Complete DFIRM spatial data: `s_fld_haz_ar.shp`, `s_xs.shp`, `s_bfe.shp` (county-wide, unified)
- Holliman Branch has a complete HEC-RAS model (`.prj`, `.g01`, `.g02`, `.p01`, `.p02`, `.f01`) for direct comparison
- Small stream = fast processing, clear visualizations
- FEMA Case: `08-04-1044S` (Calhoun County FL MapMod07)

### Data Paths
- **DFIRM Spatial**: `H:/Data Library/FEMA Frisel/Florida/By County/Calhoun/HEC-RAS/Hydraulic Models/Spatial/`
  - `s_fld_haz_ar.shp` - Flood hazard areas
  - `s_xs.shp` - Cross-sections
  - `s_bfe.shp` - BFE lines
- **HEC-RAS Model**: `H:/Data Library/FEMA Frisel/Florida/By County/Calhoun/HEC-RAS/Hydraulic Models/Holliman_Branch/hec_RAS/`
  - `Holliman_Branch_Hydraulics.prj` / `.g01` / `.p01` / `.f01`

---

## Implementation: Single Notebook

### File
`examples/06_calhoun_county_demo.py` - Comprehensive marimo notebook

### Dependencies (PEP 723 script header)
```
marimo, geopandas, pyogrio, pyarrow, rasterio, rio-cogeo, scipy, shapely,
numpy, pyproj, pyyaml, matplotlib, contextily, folium, requests
```

### Cell Structure (18 cells)

#### Cell 1: Title & FEMA FRISEL Link
- Markdown: title, purpose, FEMA FRISEL download link
- Link format: `https://www.fema.gov/flood-maps/tools-resources/risk-map/products` (general) + specific reference to FEMA Case `08-04-1044S`
- Note that HEC-RAS models can be downloaded from FEMA's Engineering Library (FRISEL)

#### Cell 2: Imports & Path Configuration
- Import all dfirm2depth modules + matplotlib + contextily
- Define data paths as variables pointing to `H:/Data Library/FEMA Frisel/Florida/By County/Calhoun/`
- Define output directory (temp or `output/calhoun_demo/`)
- Use `mo.ui.text` for user-editable base path

#### Cell 3: Step 1 - Load NFHL Data (Ingest)
- `NfhlIngest.find_nfhl_files(nfhl_dir)` to discover shapefiles
- `NfhlIngest.load_hazard_areas()`, `load_cross_sections()`, `load_bfe_lines()`
- Print feature counts, column names, CRS info
- **Figure**: Multi-panel map showing all three layers overlaid (hazard areas colored by FLD_ZONE, XS lines in red, BFE lines in blue)

#### Cell 4: Step 2 - Validate NFHL Data
- `NfhlIngest.validate(hazard, xs, aoi)`
- Display validation report as formatted table
- Show WSEL_REG coverage statistics
- Create AOI from hazard areas total bounds (or use a specific stream's extent)
- **Figure**: Table/summary of validation results with color-coded severity

#### Cell 5: Step 3 - Zone Detection & Classification
- `FloodZones.detect_zones(hazard)` - show zone distribution
- `FloodZones.classify_zones(hazard)` - show method assignments
- **Figure 1**: Bar chart of zone feature counts
- **Figure 2**: Map colored by FLD_ZONE with legend showing processing method per zone

#### Cell 6: AOI Selection - Focus on Holliman Branch
- Filter XS by `WTR_NM` containing "Holliman" (or spatial filter using Holliman Branch hazard areas)
- Create AOI by buffering the union of matching XS/hazard features (e.g., 500m buffer)
- `FloodZones.clip_to_aoi(hazard, aoi)` - clip county hazard data to Holliman Branch area
- **Figure**: Zoomed map showing AOI with clipped hazard areas, XS, BFE

#### Cell 7: Step 4 - DEM Acquisition (Cache-Aware)
- Check if DEM already exists at `output_dir / "dem_10m.tif"`
- If cached: load directly with `DemAcquire.derive_grid_spec()`
- If not: `DemAcquire.from_usgs_3dep(aoi, resolution=10, output_dir)` to download 10m DEM
- `DemAcquire.derive_grid_spec(dem_path)` to get GridSpec
- Display GridSpec metadata (CRS, resolution, dimensions, bounds)
- **Figure**: DEM shaded relief / hillshade with AOI boundary overlay

#### Cell 8: Step 5 - Reproject Vectors to DEM CRS
- `FloodZones.reproject_to_crs(hazard, grid_spec.crs)` for all layers
- Show CRS before/after
- **Figure**: Reprojected vectors overlaid on DEM extent (confirm alignment)

#### Cell 9: Step 6a - Extract AE Zone & Rasterize
- `FloodZones.extract_zone(hazard_clipped, "AE")` - filter to AE polygons
- `FloodZones.rasterize_zone(ae_gdf, grid_spec)` - create boolean mask
- **Figure 1**: AE zone polygons on the map
- **Figure 2**: Rasterized zone mask (boolean grid) overlaid on DEM

#### Cell 10: Step 6b - Cross-Section Processing
- `CrossSections.clip_to_zone(xs, ae_gdf)` - clip XS to AE boundary
- `CrossSections.densify_lines(clipped_xs, spacing=grid_spec.resolution)` - add vertices
- `CrossSections.lines_to_points(densified)` - convert to point cloud
- `CrossSections.incorporate_bfe(points, bfe)` - merge BFE data
- **Figure 1**: XS lines before/after clipping (side by side)
- **Figure 2**: WSE point cloud colored by WSEL_REG elevation value

#### Cell 11: Step 6c - TIN Interpolation
- Convert points to numpy array `(x, y, wsel)`
- `Interpolate.tin(coords, grid_spec, zone_mask)` - TIN surface
- **Figure 1**: Interpolated WSE surface (colormap with contours)
- **Figure 2**: WSE point cloud overlaid on interpolated surface (validation)

#### Cell 12: Step 6d - IDW Interpolation (Comparison)
- `Interpolate.idw(coords, grid_spec, power=2.0, k=12, zone_mask)` - IDW surface
- **Figure**: Side-by-side TIN vs IDW difference map
- Show statistics: mean absolute difference, max difference

#### Cell 13: Step 7 - Depth Grid Computation
- `DepthGrid.compute(wse_grid, dem_path, grid_spec, zone_mask)` - WSE minus DEM
- **Figure 1**: Three-panel: WSE surface | DEM | Depth grid
- **Figure 2**: Depth histogram with statistics annotation

#### Cell 14: Step 8 - Infill Dry Patches
- `Infill.fill_dry_patches(depth, zone_mask, nominal=0.1)`
- **Figure**: Before/after infill with dry patches highlighted

#### Cell 15: Step 9 - Save as COG & Process All Zones
- `DepthGrid.save_as_cog(depth, grid_spec, cog_path)` for AE zone
- Loop through remaining zones (AH, AO) using appropriate methods
- Show per-zone statistics table
- **Figure**: Small multiples - one depth grid per zone

#### Cell 16: Step 10 - Mosaic
- `Mosaic.merge_zone_grids(zone_cogs, grid_spec, final_path)`
- **Figure**: Final merged depth grid with zone boundaries overlaid

#### Cell 17: Step 11 - QA Dashboard
- `QualityAssurance.compute_stats(final_path)` - summary statistics
- `QualityAssurance.validate_cog(final_path)` - COG validation
- **Figure 1**: Statistics dashboard (min/max/mean depth, coverage %, zero-depth %)
- **Figure 2**: Depth distribution histogram

#### Cell 18: HEC-RAS Comparison Note
- Markdown explaining where to find the HEC-RAS model files for comparison
- Path to Holliman Branch: `H:/Data Library/FEMA Frisel/Florida/By County/Calhoun/HEC-RAS/Hydraulic Models/Holliman_Branch/hec_RAS/`
- Note: Full comparison requires running the HEC-RAS model or extracting results from .r02/.O02 files
- Link to ras-commander for automated HEC-RAS result extraction
- Placeholder for future comparison cell

---

## Key Code Patterns

### Reuse existing dfirm2depth API
Every cell uses the library's public static methods directly. No custom implementations.

### Visualization approach
- **matplotlib** for static figures (best for marimo)
- `contextily` for basemap tiles on vector maps
- Color schemes: viridis for elevation/depth, categorical for zones
- All figures use `fig, ax = plt.subplots()` pattern with `plt.gca()` returned for marimo

### Marimo cell return pattern
```python
@app.cell
def _(hazard, mo):
    fig, ax = plt.subplots(...)
    hazard.plot(ax=ax, ...)
    mo.md("## Step description")
    return (fig,)
```

---

## Critical Files to Modify/Create

| File | Action | Purpose |
|------|--------|---------|
| `examples/06_calhoun_county_demo.py` | **CREATE** | Main comprehensive notebook |

## Existing Functions to Reuse

| Function | File | Purpose |
|----------|------|---------|
| `NfhlIngest.find_nfhl_files()` | `ingest.py:300` | Discover shapefiles |
| `NfhlIngest.load_hazard_areas()` | `ingest.py:26` | Load S_FLD_HAZ_AR |
| `NfhlIngest.load_cross_sections()` | `ingest.py:42` | Load S_XS |
| `NfhlIngest.load_bfe_lines()` | `ingest.py:58` | Load S_BFE |
| `NfhlIngest.validate()` | `ingest.py:146` | Pre-flight validation |
| `FloodZones.detect_zones()` | `zones.py:90` | Zone distribution |
| `FloodZones.classify_zones()` | `zones.py:108` | Method assignment |
| `FloodZones.clip_to_aoi()` | `zones.py:37` | Spatial clip |
| `FloodZones.extract_zone()` | `zones.py:55` | Filter by FLD_ZONE |
| `FloodZones.rasterize_zone()` | `zones.py:128` | Boolean mask |
| `FloodZones.reproject_to_crs()` | `zones.py:160` | CRS reprojection |
| `FloodZones.get_zone_elevation_source()` | `zones.py:182` | Elevation lookup |
| `CrossSections.build_wse_points()` | `cross_sections.py:226` | Full XS workflow |
| `CrossSections.clip_to_zone()` | `cross_sections.py:24` | Clip XS to zone |
| `CrossSections.densify_lines()` | `cross_sections.py:42` | Add vertices |
| `CrossSections.lines_to_points()` | `cross_sections.py:77` | Lines → points |
| `CrossSections.incorporate_bfe()` | `cross_sections.py:146` | Merge BFE data |
| `Interpolate.tin()` | `interpolate.py:20` | TIN interpolation |
| `Interpolate.idw()` | `interpolate.py:58` | IDW interpolation |
| `DepthGrid.compute()` | `depth.py:22` | WSE − DEM |
| `DepthGrid.constant_surface()` | `depth.py:95` | AH zones |
| `DepthGrid.constant_depth()` | `depth.py:118` | AO zones |
| `DepthGrid.save_as_cog()` | `depth.py:144` | Write COG |
| `Infill.fill_dry_patches()` | `infill.py:17` | Dry patch fill |
| `Mosaic.merge_zone_grids()` | `mosaic.py:22` | Zone merge |
| `QualityAssurance.compute_stats()` | `qa.py:20` | Depth statistics |
| `QualityAssurance.validate_cog()` | `qa.py:129` | COG check |
| `DemAcquire.from_usgs_3dep()` | `dem.py:89` | USGS 3DEP download |
| `DemAcquire.derive_grid_spec()` | `dem.py:194` | GridSpec from DEM |

---

## Verification

1. **Run the notebook**: `marimo run examples/06_calhoun_county_demo.py`
2. **Check each cell executes** without error and produces figures
3. **Verify data loads**: Confirm shapefile counts match expected (hazard areas, XS, BFE)
4. **Check depth grid output**: Verify COG exists at output path with reasonable statistics
5. **Visual QA**: Depth values should be positive, within expected range for Florida (0-30 ft typical)
6. **Zone coverage**: AE zones should have TIN-interpolated surfaces; any AH/AO zones use appropriate methods
