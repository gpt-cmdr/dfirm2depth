# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "marimo",
#     "geopandas>=1.0.0",
#     "pyogrio>=0.7.0",
#     "pyarrow>=12.0.0",
#     "rasterio>=1.3.0",
#     "rio-cogeo>=5.0.0",
#     "scipy>=1.10.0",
#     "shapely>=2.0.0",
#     "numpy>=1.24.0",
#     "pyproj>=3.5.0",
#     "pyyaml>=6.0",
#     "matplotlib>=3.7.0",
#     "requests>=2.28.0",
#     "affine>=2.4.0",
# ]
# ///

import marimo

__generated_with = "0.20.4"
app = marimo.App(width="full")


# ---------------------------------------------------------------------------
# Cell 1: Title & FEMA FRISEL Link
# ---------------------------------------------------------------------------
@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # dfirm2depth — Calhoun County, FL (Holliman Branch)

        **Full pipeline demo**: FEMA DFIRM shapefiles + USGS 3DEP DEM → Depth Grid COG.

        This notebook processes **real NFHL data** from Calhoun County, Florida
        (FEMA Case `08-04-1044S`), focusing on **Holliman Branch** for detailed
        depth grid generation. Every processing step produces a figure so you
        can see exactly what the code does.

        ---

        ### Data Sources

        | Source | Description |
        |--------|-------------|
        | **NFHL Shapefiles** | `S_FLD_HAZ_AR`, `S_XS`, `S_BFE` from FEMA FRISEL |
        | **DEM** | USGS 3DEP 10 m (auto-downloaded) |
        | **HEC-RAS Model** | `Holliman_Branch_Hydraulics` from FEMA FRISEL |

        ### FEMA FRISEL Download

        The HEC-RAS models used to produce these DFIRMs are available from
        FEMA's Flood Risk Information System Engineering Library (FRISEL).
        Contact your FEMA Regional Office or visit
        [FEMA Risk MAP Products](https://www.fema.gov/flood-maps/tools-resources/risk-map/products)
        and request Case **08-04-1044S** (Calhoun County FL MapMod07).

        The Holliman Branch HEC-RAS model is located at:
        ```
        Calhoun/HEC-RAS/Hydraulic Models/Holliman_Branch/hec_RAS/Holliman_Branch_Hydraulics.prj
        ```
        """
    )
    return (mo,)


# ---------------------------------------------------------------------------
# Cell 2: Imports & Path Configuration
# ---------------------------------------------------------------------------
@app.cell
def _(mo):
    from pathlib import Path

    import geopandas as gpd
    import matplotlib.pyplot as plt
    import numpy as np

    # --- User-configurable base path ---
    base_path_input = mo.ui.text(
        value=r"H:\Data Library\FEMA Frisel\Florida\By County\Calhoun",
        label="Calhoun County base path",
        full_width=True,
    )
    base_path_input
    return Path, base_path_input, gpd, np, plt


# ---------------------------------------------------------------------------
# Cell 3: Derive Working Paths
# ---------------------------------------------------------------------------
@app.cell
def _(Path, base_path_input, mo):
    BASE = Path(base_path_input.value)
    NFHL_DIR = BASE / "HEC-RAS" / "Hydraulic Models" / "Spatial"
    RAS_DIR = BASE / "HEC-RAS" / "Hydraulic Models" / "Holliman_Branch" / "hec_RAS"
    OUTPUT_DIR = Path("output") / "calhoun_demo"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    mo.md(
        f"""
        ### Working Paths

        | Path | Value |
        |------|-------|
        | **NFHL Shapefiles** | `{NFHL_DIR}` |
        | **HEC-RAS Model** | `{RAS_DIR}` |
        | **Output Directory** | `{OUTPUT_DIR.resolve()}` |
        | **Shapefiles exist?** | `{NFHL_DIR.exists()}` |
        """
    )
    return BASE, NFHL_DIR, OUTPUT_DIR, RAS_DIR


# ---------------------------------------------------------------------------
# Cell 4: Step 1 — Load NFHL Data (Ingest)
# ---------------------------------------------------------------------------
@app.cell
def _(NFHL_DIR, gpd, mo, np, plt):
    from dfirm2depth.ingest import NfhlIngest

    # Discover and load shapefiles
    nfhl_files = NfhlIngest.find_nfhl_files(NFHL_DIR)

    hazard_raw = NfhlIngest.load_hazard_areas(nfhl_files["hazard_areas"])
    xs_raw = NfhlIngest.load_cross_sections(nfhl_files["cross_sections"])
    bfe_raw = NfhlIngest.load_bfe_lines(nfhl_files["bfe_lines"])

    # --- Figure: County-wide overview ---
    fig1, ax1 = plt.subplots(1, 1, figsize=(12, 10))
    hazard_raw.plot(
        ax=ax1, column="FLD_ZONE", cmap="Set2", edgecolor="gray",
        linewidth=0.3, alpha=0.6, legend=True,
        legend_kwds={"title": "FLD_ZONE", "loc": "lower left", "fontsize": 7},
    )
    xs_raw.plot(ax=ax1, color="red", linewidth=0.8, label="S_XS")
    bfe_raw.plot(ax=ax1, color="blue", linewidth=0.8, label="S_BFE")
    ax1.legend(fontsize=8)
    ax1.set_title("Calhoun County — All NFHL Layers", fontsize=14)
    ax1.set_xlabel("Longitude")
    ax1.set_ylabel("Latitude")
    plt.tight_layout()

    summary_md = mo.md(
        f"""
        ## Step 1: Load NFHL Data

        | Layer | Features | CRS |
        |-------|----------|-----|
        | S_FLD_HAZ_AR (Hazard Areas) | {len(hazard_raw)} | {hazard_raw.crs} |
        | S_XS (Cross Sections) | {len(xs_raw)} | {xs_raw.crs} |
        | S_BFE (BFE Lines) | {len(bfe_raw)} | {bfe_raw.crs} |

        **Hazard area columns**: {', '.join(hazard_raw.columns[:12].tolist())}
        """
    )
    mo.vstack([summary_md, fig1])
    return NfhlIngest, bfe_raw, fig1, hazard_raw, nfhl_files, xs_raw


# ---------------------------------------------------------------------------
# Cell 5: Step 2 — Validate NFHL Data
# ---------------------------------------------------------------------------
@app.cell
def _(NfhlIngest, hazard_raw, mo, xs_raw):
    # Create a temporary AOI from hazard areas total bounds
    _bounds = hazard_raw.total_bounds
    from shapely.geometry import box as shapely_box
    import geopandas as _gpd

    _aoi_temp = _gpd.GeoDataFrame(
        geometry=[shapely_box(*_bounds)], crs=hazard_raw.crs
    )

    report = NfhlIngest.validate(hazard_raw, xs_raw, _aoi_temp)

    rows = []
    for r in report.results:
        icon = "+" if r.passed else "x"
        rows.append(f"| {icon} | {r.severity.name} | {r.check_name} | {r.message} |")
    table = "\n".join(rows)

    mo.md(
        f"""
        ## Step 2: Validate NFHL Data

        | Pass | Severity | Check | Message |
        |------|----------|-------|---------|
        {table}

        **Overall valid**: `{report.is_valid}`
        """
    )
    return (report,)


# ---------------------------------------------------------------------------
# Cell 6: Step 3 — Zone Detection & Classification
# ---------------------------------------------------------------------------
@app.cell
def _(hazard_raw, mo, plt):
    from dfirm2depth.zones import FloodZones
    from dfirm2depth.config import DEFAULT_ZONE_METHODS

    zone_counts = FloodZones.detect_zones(hazard_raw)
    zone_configs = FloodZones.classify_zones(hazard_raw)

    # --- Figure 1: Bar chart of zone counts ---
    fig2, (ax2a, ax2b) = plt.subplots(1, 2, figsize=(14, 5))

    codes = list(zone_counts.keys())
    counts = list(zone_counts.values())
    colors_map = {
        "AE": "#1f77b4", "VE": "#2ca02c", "AH": "#ff7f0e", "AO": "#d62728",
        "A": "#9467bd", "X": "#c7c7c7", "D": "#bcbd22", "AR": "#17becf",
    }
    bar_colors = [colors_map.get(c, "#888888") for c in codes]

    ax2a.bar(codes, counts, color=bar_colors, edgecolor="black", linewidth=0.5)
    ax2a.set_title("Zone Feature Counts")
    ax2a.set_xlabel("FLD_ZONE")
    ax2a.set_ylabel("Feature Count")
    for i, v in enumerate(counts):
        ax2a.text(i, v + 0.5, str(v), ha="center", fontsize=9)

    # --- Figure 2: Map colored by zone ---
    hazard_raw.plot(
        ax=ax2b, column="FLD_ZONE", cmap="Set2", edgecolor="gray",
        linewidth=0.3, alpha=0.7, legend=True,
        legend_kwds={"title": "FLD_ZONE", "loc": "lower left", "fontsize": 7},
    )
    ax2b.set_title("County-wide Zone Map")
    plt.tight_layout()

    method_rows = "\n".join(
        f"| {zc.zone_code} | {zc.method} |" for zc in zone_configs
    )
    mo.vstack([
        mo.md(f"""
        ## Step 3: Zone Detection & Classification

        | Zone | Method |
        |------|--------|
        {method_rows}
        """),
        fig2,
    ])
    return DEFAULT_ZONE_METHODS, FloodZones, fig2, zone_configs, zone_counts


# ---------------------------------------------------------------------------
# Cell 7: AOI Selection — Focus on Holliman Branch
# ---------------------------------------------------------------------------
@app.cell
def _(FloodZones, bfe_raw, gpd, hazard_raw, mo, plt, xs_raw):
    from shapely.geometry import box as _box
    from shapely.ops import unary_union

    # Filter cross-sections for Holliman Branch by WTR_NM
    if "WTR_NM" in xs_raw.columns:
        holliman_xs = xs_raw[
            xs_raw["WTR_NM"].str.contains("HOLLIMAN|Holliman|holliman", na=False)
        ].copy()
    else:
        holliman_xs = xs_raw.copy()

    if holliman_xs.empty:
        # Fallback: use first few XS features as demo
        holliman_xs = xs_raw.head(10).copy()

    # Build AOI from buffered union of Holliman XS lines
    _union = unary_union(holliman_xs.geometry)
    # Buffer in CRS units — EPSG:2883 is US feet, so 2000 ft ≈ 600 m
    # If CRS is geographic (degrees), use 0.005 instead
    _crs = xs_raw.crs
    _buf_dist = 2000 if _crs and _crs.is_projected else 0.005
    _aoi_geom = _union.buffer(_buf_dist)
    aoi = gpd.GeoDataFrame(geometry=[_aoi_geom], crs=xs_raw.crs)

    # Clip all layers to AOI
    hazard_clipped = FloodZones.clip_to_aoi(hazard_raw, aoi)
    xs_clipped = gpd.clip(xs_raw, aoi)
    bfe_clipped = gpd.clip(bfe_raw, aoi)

    # --- Figure: Zoomed map of Holliman Branch ---
    fig3, ax3 = plt.subplots(1, 1, figsize=(10, 8))
    aoi.boundary.plot(ax=ax3, color="black", linewidth=2, linestyle="--", label="AOI")
    hazard_clipped.plot(
        ax=ax3, column="FLD_ZONE", cmap="Set2", edgecolor="gray",
        linewidth=0.3, alpha=0.6, legend=True,
        legend_kwds={"title": "FLD_ZONE", "loc": "lower left", "fontsize": 8},
    )
    xs_clipped.plot(ax=ax3, color="red", linewidth=1.2, label="Cross Sections")
    if not bfe_clipped.empty:
        bfe_clipped.plot(ax=ax3, color="blue", linewidth=1.2, label="BFE Lines")
    ax3.legend(fontsize=9)
    ax3.set_title("Holliman Branch — Clipped NFHL Layers", fontsize=14)
    plt.tight_layout()

    zone_counts_clipped = FloodZones.detect_zones(hazard_clipped)
    zc_rows = "\n".join(f"| {k} | {v} |" for k, v in zone_counts_clipped.items())

    mo.vstack([
        mo.md(f"""
        ## AOI Selection: Holliman Branch

        Filtered cross-sections by `WTR_NM` containing "Holliman" and buffered
        by ~500 m to create AOI.

        **Holliman Branch XS count**: {len(holliman_xs)}

        | Zone | Clipped Features |
        |------|-----------------|
        {zc_rows}
        """),
        fig3,
    ])
    return aoi, bfe_clipped, fig3, hazard_clipped, holliman_xs, xs_clipped


# ---------------------------------------------------------------------------
# Cell 8: Step 4 — DEM Acquisition (Cache-Aware)
# ---------------------------------------------------------------------------
@app.cell
def _(OUTPUT_DIR, Path, aoi, mo, np, plt):
    from dfirm2depth.dem import DemAcquire

    import math
    import rasterio
    from rasterio.windows import from_bounds as window_from_bounds

    dem_path = OUTPUT_DIR / "dem_10m_ft.tif"

    # Cache-aware: skip download if DEM already exists
    if dem_path.exists():
        _dem_status = "Using cached DEM (feet)"
    else:
        _dem_status = "Downloading DEM from USGS 3DEP S3 and converting to feet..."
        # Download 1/3 arc-second (~10m) DEM directly from USGS S3 COG
        # Tile naming: USGS_13_n{lat}w{lon}.tif where lat/lon are ceiling integers
        aoi_4269 = aoi.to_crs("EPSG:4269")
        b = aoi_4269.total_bounds  # minx, miny, maxx, maxy
        # Determine which 1x1 degree tiles we need
        lat_min, lat_max = int(math.floor(b[1])), int(math.ceil(b[3]))
        lon_min, lon_max = int(math.floor(abs(b[2]))), int(math.ceil(abs(b[0])))
        tile_urls = []
        for lat in range(lat_min + 1, lat_max + 1):
            for lon in range(lon_min, lon_max + 1):
                tile_url = (
                    f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation"
                    f"/13/TIFF/current/n{lat:02d}w{lon:03d}/USGS_13_n{lat:02d}w{lon:03d}.tif"
                )
                tile_urls.append(tile_url)

        # Read and clip from cloud COG (windowed read)
        with rasterio.open(tile_urls[0]) as src:
            aoi_src = aoi.to_crs(src.crs)
            bounds = aoi_src.total_bounds
            window = src.window(*bounds).round_offsets().round_lengths()
            transform = src.window_transform(window)
            data = src.read(1, window=window).astype(np.float32)

            # Convert meters to feet (NFHL WSEL_REG is in feet)
            nodata_val = src.nodata
            if nodata_val is not None:
                valid = data != nodata_val
                data[valid] = data[valid] * 3.28084
            else:
                data = data * 3.28084

            profile = src.profile.copy()
            profile.update(
                width=int(window.width), height=int(window.height),
                transform=transform, driver="GTiff", dtype="float32",
                compress="deflate", tiled=True, blockxsize=512, blockysize=512,
            )

        with rasterio.open(dem_path, "w", **profile) as dst:
            dst.write(data, 1)

    grid_spec = DemAcquire.derive_grid_spec(dem_path)

    # --- Figure: DEM with hillshade effect ---
    with rasterio.open(dem_path) as src:
        dem_data = src.read(1).astype(float)
        dem_nodata = src.nodata
        dem_bounds = src.bounds

    # Mask nodata
    if dem_nodata is not None:
        dem_data[dem_data == dem_nodata] = np.nan

    fig4, (ax4a, ax4b) = plt.subplots(1, 2, figsize=(14, 6))

    # Left: DEM elevation
    extent = [dem_bounds.left, dem_bounds.right, dem_bounds.bottom, dem_bounds.top]
    im4a = ax4a.imshow(dem_data, cmap="terrain", extent=extent, aspect="auto")
    aoi.to_crs(grid_spec.crs).boundary.plot(ax=ax4a, color="red", linewidth=2)
    plt.colorbar(im4a, ax=ax4a, label="Elevation (ft)", shrink=0.8)
    ax4a.set_title("DEM Elevation (ft)")

    # Right: Simple hillshade
    dy, dx = np.gradient(np.nan_to_num(dem_data, nan=0.0))
    slope = np.sqrt(dx**2 + dy**2)
    aspect = np.arctan2(-dy, dx)
    altitude = np.pi / 4
    azimuth = np.pi * 5 / 4
    hillshade = (np.sin(altitude) * np.cos(slope)
                 + np.cos(altitude) * np.sin(slope) * np.cos(azimuth - aspect))
    ax4b.imshow(hillshade, cmap="gray", extent=extent, aspect="auto", clim=(0, 1))
    aoi.to_crs(grid_spec.crs).boundary.plot(ax=ax4b, color="red", linewidth=2)
    ax4b.set_title("Hillshade")
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 4: DEM Acquisition

        {_dem_status}

        | Property | Value |
        |----------|-------|
        | CRS | `{grid_spec.crs}` |
        | Resolution | {grid_spec.resolution:.6f} deg (~10 m / ~33 ft) |
        | Dimensions | {grid_spec.width} x {grid_spec.height} px |
        | Bounds | {grid_spec.bounds[0]:.4f}, {grid_spec.bounds[1]:.4f}, {grid_spec.bounds[2]:.4f}, {grid_spec.bounds[3]:.4f} |
        | Elevation range | {np.nanmin(dem_data):.1f} – {np.nanmax(dem_data):.1f} ft |
        """),
        fig4,
    ])
    return DemAcquire, dem_data, dem_path, fig4, grid_spec, rasterio


# ---------------------------------------------------------------------------
# Cell 9: Step 5 — Reproject Vectors to DEM CRS
# ---------------------------------------------------------------------------
@app.cell
def _(FloodZones, bfe_clipped, grid_spec, hazard_clipped, mo, plt, xs_clipped):
    crs_before = str(hazard_clipped.crs)

    hazard_proj = FloodZones.reproject_to_crs(hazard_clipped, grid_spec.crs)
    xs_proj = FloodZones.reproject_to_crs(xs_clipped, grid_spec.crs)
    bfe_proj = FloodZones.reproject_to_crs(bfe_clipped, grid_spec.crs) if not bfe_clipped.empty else bfe_clipped

    crs_after = str(hazard_proj.crs)

    # --- Figure: Reprojected vectors ---
    fig5, ax5 = plt.subplots(1, 1, figsize=(10, 8))
    hazard_proj.plot(
        ax=ax5, column="FLD_ZONE", cmap="Set2", edgecolor="gray",
        linewidth=0.3, alpha=0.6, legend=True,
        legend_kwds={"title": "FLD_ZONE", "loc": "lower left", "fontsize": 8},
    )
    xs_proj.plot(ax=ax5, color="red", linewidth=1.2, label="XS (projected)")
    if not bfe_proj.empty:
        bfe_proj.plot(ax=ax5, color="blue", linewidth=1.2, label="BFE (projected)")
    ax5.legend(fontsize=9)
    ax5.set_title(f"Reprojected to {crs_after}", fontsize=12)
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 5: Reproject to DEM CRS

        | | CRS |
        |--|-----|
        | Before | `{crs_before}` |
        | After | `{crs_after}` |
        """),
        fig5,
    ])
    return bfe_proj, crs_after, fig5, hazard_proj, xs_proj


# ---------------------------------------------------------------------------
# Cell 10: Step 6a — Extract AE Zone & Rasterize
# ---------------------------------------------------------------------------
@app.cell
def _(FloodZones, dem_data, grid_spec, hazard_proj, mo, np, plt):
    ae_gdf = FloodZones.extract_zone(hazard_proj, "AE")
    ae_mask = FloodZones.rasterize_zone(ae_gdf, grid_spec)

    fig6, (ax6a, ax6b) = plt.subplots(1, 2, figsize=(14, 6))

    # Left: AE polygons
    ae_gdf.plot(ax=ax6a, color="#1f77b4", edgecolor="black", linewidth=0.5, alpha=0.5)
    ax6a.set_title(f"AE Zone Polygons ({len(ae_gdf)} features)")

    # Right: Rasterized mask overlaid on DEM
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]
    ax6b.imshow(dem_data, cmap="terrain", extent=extent, aspect="auto", alpha=0.5)
    mask_display = np.ma.masked_where(~ae_mask, ae_mask.astype(float))
    ax6b.imshow(mask_display, cmap="Blues", extent=extent, aspect="auto", alpha=0.6)
    ax6b.set_title(f"AE Rasterized Mask ({ae_mask.sum():,} pixels)")
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 6a: Extract AE Zone & Rasterize

        - **AE features**: {len(ae_gdf)}
        - **Mask pixels inside zone**: {ae_mask.sum():,} / {ae_mask.size:,}
          ({ae_mask.sum() / ae_mask.size * 100:.1f}%)
        """),
        fig6,
    ])
    return ae_gdf, ae_mask, fig6


# ---------------------------------------------------------------------------
# Cell 11: Step 6b — Cross-Section Processing
# ---------------------------------------------------------------------------
@app.cell
def _(ae_gdf, bfe_proj, grid_spec, mo, np, plt, xs_proj):
    from dfirm2depth.cross_sections import CrossSections

    # Clip XS to AE zone
    xs_clipped_ae = CrossSections.clip_to_zone(xs_proj, ae_gdf)

    # Densify at DEM resolution
    spacing = grid_spec.resolution
    xs_densified = CrossSections.densify_lines(xs_clipped_ae, spacing=spacing)

    # Convert to points
    wse_points_gdf = CrossSections.lines_to_points(xs_densified)

    # Incorporate BFE points
    if not bfe_proj.empty:
        wse_points_gdf = CrossSections.incorporate_bfe(
            wse_points_gdf, bfe_proj, spacing=spacing
        )

    # Drop null WSEL_REG
    if "WSEL_REG" in wse_points_gdf.columns:
        wse_points_gdf = wse_points_gdf[wse_points_gdf["WSEL_REG"].notna()].copy()

    # --- Figures ---
    fig7, (ax7a, ax7b) = plt.subplots(1, 2, figsize=(14, 6))

    # Left: XS lines before/after clipping
    xs_proj.plot(ax=ax7a, color="lightgray", linewidth=0.5, label="All XS")
    xs_clipped_ae.plot(ax=ax7a, color="red", linewidth=1.5, label="Clipped to AE")
    ae_gdf.boundary.plot(ax=ax7a, color="blue", linewidth=0.8, linestyle="--")
    ax7a.legend(fontsize=8)
    ax7a.set_title("XS Clipping")

    # Right: WSE point cloud colored by elevation
    if "WSEL_REG" in wse_points_gdf.columns and not wse_points_gdf.empty:
        im7 = wse_points_gdf.plot(
            ax=ax7b, column="WSEL_REG", cmap="plasma", markersize=2,
            legend=True, legend_kwds={"label": "WSEL_REG (ft)", "shrink": 0.8},
        )
    else:
        wse_points_gdf.plot(ax=ax7b, color="red", markersize=2)
    ae_gdf.boundary.plot(ax=ax7b, color="gray", linewidth=0.5, linestyle="--")
    ax7b.set_title(f"WSE Point Cloud ({len(wse_points_gdf):,} points)")
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 6b: Cross-Section Processing

        | Step | Count |
        |------|-------|
        | XS clipped to AE | {len(xs_clipped_ae)} lines |
        | Densify spacing | {spacing:.1f} m |
        | WSE points generated | {len(wse_points_gdf):,} points |
        | WSEL_REG range | {wse_points_gdf['WSEL_REG'].min():.1f} – {wse_points_gdf['WSEL_REG'].max():.1f} ft |
        """),
        fig7,
    ])
    return CrossSections, fig7, wse_points_gdf, xs_clipped_ae


# ---------------------------------------------------------------------------
# Cell 12: Step 6c — TIN Interpolation
# ---------------------------------------------------------------------------
@app.cell
def _(ae_mask, grid_spec, mo, np, plt, wse_points_gdf):
    from dfirm2depth.interpolate import Interpolate

    # Build (x, y, wsel) array
    xs_arr = wse_points_gdf.geometry.x.values
    ys_arr = wse_points_gdf.geometry.y.values
    ws_arr = wse_points_gdf["WSEL_REG"].values.astype(float)
    wse_coords = np.column_stack([xs_arr, ys_arr, ws_arr])

    # TIN interpolation
    wse_tin = Interpolate.tin(wse_coords, grid_spec, zone_mask=ae_mask)

    # --- Figure: TIN surface ---
    fig8, (ax8a, ax8b) = plt.subplots(1, 2, figsize=(14, 6))
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]

    im8a = ax8a.imshow(wse_tin, cmap="viridis", extent=extent, aspect="auto")
    plt.colorbar(im8a, ax=ax8a, label="WSE (ft)", shrink=0.8)
    ax8a.set_title("TIN-Interpolated WSE Surface")

    # Overlay points on surface
    im8b = ax8b.imshow(wse_tin, cmap="viridis", extent=extent, aspect="auto", alpha=0.7)
    ax8b.scatter(xs_arr, ys_arr, c=ws_arr, cmap="plasma", s=3, edgecolors="none")
    plt.colorbar(im8b, ax=ax8b, label="WSE (ft)", shrink=0.8)
    ax8b.set_title("WSE Points on TIN Surface")
    plt.tight_layout()

    valid_tin = np.count_nonzero(~np.isnan(wse_tin))
    mo.vstack([
        mo.md(f"""
        ## Step 6c: TIN Interpolation (Default)

        Triangulated Irregular Network via `scipy.interpolate.LinearNDInterpolator`.
        This is the physically correct method per FEMA guidance.

        - **Valid pixels**: {valid_tin:,}
        - **WSE range**: {np.nanmin(wse_tin):.1f} – {np.nanmax(wse_tin):.1f} ft
        """),
        fig8,
    ])
    return Interpolate, fig8, wse_coords, wse_tin


# ---------------------------------------------------------------------------
# Cell 13: Step 6d — IDW Interpolation (Comparison)
# ---------------------------------------------------------------------------
@app.cell
def _(Interpolate, ae_mask, grid_spec, mo, np, plt, wse_coords, wse_tin):
    wse_idw = Interpolate.idw(wse_coords, grid_spec, power=2.0, k=12, zone_mask=ae_mask)

    # Difference map: TIN minus IDW
    diff = wse_tin - wse_idw

    fig9, (ax9a, ax9b, ax9c) = plt.subplots(1, 3, figsize=(18, 6))
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]

    im9a = ax9a.imshow(wse_tin, cmap="viridis", extent=extent, aspect="auto")
    plt.colorbar(im9a, ax=ax9a, label="WSE (ft)", shrink=0.8)
    ax9a.set_title("TIN")

    im9b = ax9b.imshow(wse_idw, cmap="viridis", extent=extent, aspect="auto")
    plt.colorbar(im9b, ax=ax9b, label="WSE (ft)", shrink=0.8)
    ax9b.set_title("IDW (p=2, k=12)")

    vmax_diff = max(abs(np.nanmin(diff)), abs(np.nanmax(diff)), 0.1)
    im9c = ax9c.imshow(diff, cmap="RdBu_r", extent=extent, aspect="auto",
                        vmin=-vmax_diff, vmax=vmax_diff)
    plt.colorbar(im9c, ax=ax9c, label="TIN - IDW (ft)", shrink=0.8)
    ax9c.set_title("Difference (TIN - IDW)")
    plt.tight_layout()

    valid_diff = diff[~np.isnan(diff)]
    mo.vstack([
        mo.md(f"""
        ## Step 6d: TIN vs IDW Comparison

        | Statistic | Value |
        |-----------|-------|
        | Mean Abs Difference | {np.mean(np.abs(valid_diff)):.3f} ft |
        | Max Abs Difference | {np.max(np.abs(valid_diff)):.3f} ft |
        | Std Difference | {np.std(valid_diff):.3f} ft |

        TIN is the default method (physically correct for linear water surfaces
        between cross-sections). IDW produces smoother surfaces but may not
        honor the planar behavior between XS.
        """),
        fig9,
    ])
    return fig9, wse_idw


# ---------------------------------------------------------------------------
# Cell 14: Step 7 — Depth Grid Computation
# ---------------------------------------------------------------------------
@app.cell
def _(ae_mask, dem_data, dem_path, grid_spec, mo, np, plt, wse_tin):
    from dfirm2depth.depth import DepthGrid

    depth_ae = DepthGrid.compute(wse_tin, dem_path, grid_spec, zone_mask=ae_mask)

    # --- Figure: Three-panel WSE | DEM | Depth ---
    fig10, (ax10a, ax10b, ax10c) = plt.subplots(1, 3, figsize=(18, 6))
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]

    im10a = ax10a.imshow(wse_tin, cmap="viridis", extent=extent, aspect="auto")
    plt.colorbar(im10a, ax=ax10a, label="WSE (ft)", shrink=0.7)
    ax10a.set_title("Water Surface (TIN)")

    im10b = ax10b.imshow(dem_data, cmap="terrain", extent=extent, aspect="auto")
    plt.colorbar(im10b, ax=ax10b, label="Elev (ft)", shrink=0.7)
    ax10b.set_title("DEM (ft)")

    im10c = ax10c.imshow(depth_ae, cmap="Blues", extent=extent, aspect="auto")
    plt.colorbar(im10c, ax=ax10c, label="Depth (ft)", shrink=0.7)
    ax10c.set_title("Depth = WSE - DEM")
    plt.tight_layout()

    # Depth histogram
    valid_depth = depth_ae[~np.isnan(depth_ae)]
    fig10h, ax10h = plt.subplots(figsize=(8, 4))
    ax10h.hist(valid_depth, bins=50, color="#1f77b4", edgecolor="black", linewidth=0.3)
    ax10h.axvline(np.median(valid_depth), color="red", linestyle="--", label=f"Median={np.median(valid_depth):.2f}")
    ax10h.axvline(np.mean(valid_depth), color="orange", linestyle="--", label=f"Mean={np.mean(valid_depth):.2f}")
    ax10h.legend()
    ax10h.set_xlabel("Depth (ft)")
    ax10h.set_ylabel("Pixel Count")
    ax10h.set_title("Depth Distribution — AE Zone")
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 7: Depth Grid (WSE - DEM)

        | Statistic | Value |
        |-----------|-------|
        | Valid pixels | {len(valid_depth):,} |
        | Min depth | {valid_depth.min():.2f} ft |
        | Max depth | {valid_depth.max():.2f} ft |
        | Mean depth | {valid_depth.mean():.2f} ft |
        | Median depth | {np.median(valid_depth):.2f} ft |
        | % zero depth | {(valid_depth == 0).sum() / len(valid_depth) * 100:.1f}% |
        """),
        fig10,
        fig10h,
    ])
    return DepthGrid, depth_ae, fig10, fig10h


# ---------------------------------------------------------------------------
# Cell 15: Step 8 — Infill Dry Patches
# ---------------------------------------------------------------------------
@app.cell
def _(ae_mask, depth_ae, mo, np, plt, grid_spec):
    from dfirm2depth.infill import Infill

    depth_filled = Infill.fill_dry_patches(depth_ae, ae_mask, nominal=0.1)

    # Count changes
    was_nan = np.isnan(depth_ae) & ae_mask
    was_zero = (depth_ae == 0.0) & ae_mask
    filled_count = was_nan.sum() + was_zero.sum()

    fig11, (ax11a, ax11b) = plt.subplots(1, 2, figsize=(14, 6))
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]

    im11a = ax11a.imshow(depth_ae, cmap="Blues", extent=extent, aspect="auto")
    plt.colorbar(im11a, ax=ax11a, label="Depth (ft)", shrink=0.7)
    ax11a.set_title("Before Infill")

    im11b = ax11b.imshow(depth_filled, cmap="Blues", extent=extent, aspect="auto")
    plt.colorbar(im11b, ax=ax11b, label="Depth (ft)", shrink=0.7)
    ax11b.set_title("After Infill (0.1 ft nominal)")
    plt.tight_layout()

    mo.vstack([
        mo.md(f"""
        ## Step 8: Infill Dry Patches

        Pixels inside the AE zone boundary but with zero or NaN depth are
        assigned a nominal depth of **0.1 ft** to indicate they are within
        the flood boundary.

        - **Pixels filled**: {filled_count:,} ({was_nan.sum():,} NaN + {was_zero.sum():,} zero)
        """),
        fig11,
    ])
    return Infill, depth_filled, fig11


# ---------------------------------------------------------------------------
# Cell 16: Step 9 — Save AE COG & Process Other Zones
# ---------------------------------------------------------------------------
@app.cell
def _(DepthGrid, FloodZones, OUTPUT_DIR, depth_filled, grid_spec, hazard_proj,
      mo, np):
    # Save AE zone as COG
    ae_cog_path = OUTPUT_DIR / "depth_AE.tif"
    DepthGrid.save_as_cog(depth_filled, grid_spec, ae_cog_path)

    zone_cogs = [ae_cog_path]
    zone_stats = [("AE", np.nanmin(depth_filled), np.nanmax(depth_filled),
                   np.nanmean(depth_filled))]

    # Process other SFHA zones
    for zone_code in ["AH", "AO"]:
        z_gdf = FloodZones.extract_zone(hazard_proj, zone_code)
        if z_gdf.empty:
            continue

        z_mask = FloodZones.rasterize_zone(z_gdf, grid_spec)
        if z_mask.sum() == 0:
            continue

        if zone_code == "AH" and "STATIC_BFE" in z_gdf.columns:
            bfe_val = z_gdf["STATIC_BFE"].dropna().mean()
            if not np.isnan(bfe_val):
                z_depth = DepthGrid.constant_surface(bfe_val, OUTPUT_DIR / "dem_10m_ft.tif",
                                                      grid_spec, zone_mask=z_mask)
            else:
                continue
        elif zone_code == "AO" and "DEPTH" in z_gdf.columns:
            d_val = z_gdf["DEPTH"].dropna().mean()
            d_val = d_val if not np.isnan(d_val) else 1.0
            z_depth = DepthGrid.constant_depth(d_val, grid_spec, zone_mask=z_mask)
        else:
            continue

        cog_path = OUTPUT_DIR / f"depth_{zone_code}.tif"
        DepthGrid.save_as_cog(z_depth, grid_spec, cog_path)
        zone_cogs.append(cog_path)
        valid_z = z_depth[~np.isnan(z_depth)]
        if len(valid_z) > 0:
            zone_stats.append((zone_code, valid_z.min(), valid_z.max(), valid_z.mean()))

    stat_rows = "\n".join(
        f"| {z} | {mn:.2f} | {mx:.2f} | {avg:.2f} |"
        for z, mn, mx, avg in zone_stats
    )
    mo.md(f"""
    ## Step 9: Save COGs & Process All Zones

    | Zone | Min Depth | Max Depth | Mean Depth |
    |------|-----------|-----------|------------|
    {stat_rows}

    **COGs written**: {len(zone_cogs)}
    """)
    return ae_cog_path, zone_cogs, zone_stats


# ---------------------------------------------------------------------------
# Cell 17: Step 10 — Mosaic
# ---------------------------------------------------------------------------
@app.cell
def _(OUTPUT_DIR, grid_spec, hazard_proj, mo, np, plt, zone_cogs):
    from dfirm2depth.mosaic import Mosaic

    final_cog = OUTPUT_DIR / "depth_mosaic.tif"
    Mosaic.merge_zone_grids(zone_cogs, grid_spec, final_cog)

    # Read back for display
    import rasterio as _rio

    with _rio.open(final_cog) as src:
        mosaic_data = src.read(1).astype(float)
        _nd = src.nodata
        if _nd is not None:
            mosaic_data[mosaic_data == _nd] = np.nan

    fig12, ax12 = plt.subplots(1, 1, figsize=(10, 8))
    extent = [grid_spec.bounds[0], grid_spec.bounds[2],
              grid_spec.bounds[1], grid_spec.bounds[3]]
    im12 = ax12.imshow(mosaic_data, cmap="Blues", extent=extent, aspect="auto")
    # Overlay zone boundaries
    hazard_proj.boundary.plot(ax=ax12, color="red", linewidth=0.5, alpha=0.5)
    plt.colorbar(im12, ax=ax12, label="Depth (ft)", shrink=0.8)
    ax12.set_title("Final Depth Mosaic — All Zones", fontsize=14)
    plt.tight_layout()

    valid_mosaic = mosaic_data[~np.isnan(mosaic_data)]
    mo.vstack([
        mo.md(f"""
        ## Step 10: Mosaic

        Merged {len(zone_cogs)} zone COGs. Overlapping pixels use the maximum depth.

        - **Output**: `{final_cog}`
        - **Valid pixels**: {len(valid_mosaic):,}
        - **Depth range**: {valid_mosaic.min():.2f} – {valid_mosaic.max():.2f} ft
        """),
        fig12,
    ])
    return Mosaic, fig12, final_cog, mosaic_data


# ---------------------------------------------------------------------------
# Cell 18: Step 11 — QA Dashboard
# ---------------------------------------------------------------------------
@app.cell
def _(final_cog, mo, mosaic_data, np, plt):
    from dfirm2depth.qa import QualityAssurance

    stats = QualityAssurance.compute_stats(final_cog)
    cog_check = QualityAssurance.validate_cog(final_cog)

    # Stats table
    stat_rows = "\n".join(f"| {k} | {v} |" for k, v in stats.items())

    # Histogram
    valid = mosaic_data[~np.isnan(mosaic_data)]
    fig13, (ax13a, ax13b) = plt.subplots(1, 2, figsize=(14, 5))

    ax13a.hist(valid, bins=60, color="#1f77b4", edgecolor="black", linewidth=0.3)
    ax13a.set_xlabel("Depth (ft)")
    ax13a.set_ylabel("Pixel Count")
    ax13a.set_title("Depth Distribution")

    # Cumulative distribution
    sorted_v = np.sort(valid)
    cdf = np.arange(1, len(sorted_v) + 1) / len(sorted_v)
    ax13b.plot(sorted_v, cdf, color="#ff7f0e", linewidth=1.5)
    ax13b.set_xlabel("Depth (ft)")
    ax13b.set_ylabel("Cumulative Fraction")
    ax13b.set_title("Cumulative Depth Distribution")
    ax13b.grid(True, alpha=0.3)
    plt.tight_layout()

    cog_valid = cog_check.get("is_valid_cog", "unknown")

    mo.vstack([
        mo.md(f"""
        ## Step 11: QA Dashboard

        ### Statistics
        | Metric | Value |
        |--------|-------|
        {stat_rows}

        ### COG Validation
        - **Valid COG**: `{cog_valid}`
        """),
        fig13,
    ])
    return QualityAssurance, fig13, stats


# ---------------------------------------------------------------------------
# Cell 19: HEC-RAS Comparison Reference
# ---------------------------------------------------------------------------
@app.cell
def _(RAS_DIR, mo):
    import os

    ras_files = []
    if RAS_DIR.exists():
        ras_files = [f for f in os.listdir(RAS_DIR) if not f.startswith(".")]

    file_list = "\n".join(f"- `{f}`" for f in sorted(ras_files))

    mo.md(
        f"""
        ## HEC-RAS Model — Holliman Branch

        The FEMA HEC-RAS model that produced these DFIRM cross-sections is
        available for direct comparison at:

        ```
        {RAS_DIR}
        ```

        ### Model Files
        {file_list}

        ### Comparison Approach

        To compare the DFIRM depth approximation against actual HEC-RAS results:

        1. **Open the model** in HEC-RAS and run the 1% annual chance plan (`.p01`)
        2. **Export the water surface profile** as a raster or extract WSEL at XS
        3. Use [`ras-commander`](https://github.com/fema-ffrd/ras-commander) for
           automated result extraction:

        ```python
        from ras_commander import RasProject
        prj = RasProject("{RAS_DIR / 'Holliman_Branch_Hydraulics.prj'}")
        # Extract WSEL from results...
        ```

        4. Difference the HEC-RAS WSE surface against the dfirm2depth TIN surface
           to quantify the approximation error
        """
    )
    return ()


if __name__ == "__main__":
    app.run()
