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
#     "rioxarray>=0.14.0",
#     "pyproj>=3.5.0",
#     "pyyaml>=6.0",
#     "typer>=0.9.0",
#     "rich>=13.0.0",
#     "tqdm>=4.65.0",
#     "requests>=2.28.0",
# ]
# ///

import marimo

__generated_with = "0.3.0"
app = marimo.App()


@app.cell
def __():
    import marimo as mo

    mo.md(
        """
        # Step-by-Step DFIRM to Depth

        Walk through each pipeline stage with visualization.
        """
    )
    return (mo,)


@app.cell
def __(mo):
    mo.md("## Step 1: Load NFHL Data")
    return ()


@app.cell
def __(mo):
    from dfirm2depth import NfhlIngest

    mo.md(
        """
        ```python
        files = NfhlIngest.find_nfhl_files("data/NFHL")
        hazard = NfhlIngest.load_hazard_areas(files["hazard_areas"])
        xs = NfhlIngest.load_cross_sections(files["cross_sections"])
        ```
        """
    )
    return (NfhlIngest,)


@app.cell
def __(mo):
    mo.md("## Step 2: Validate")
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ```python
        report = NfhlIngest.validate(hazard, xs, aoi)
        report.print_report()
        ```
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md("## Step 3: Zone Classification")
    return ()


@app.cell
def __(mo):
    from dfirm2depth import FloodZones

    mo.md(
        """
        ```python
        zones = FloodZones.detect_zones(hazard)
        configs = FloodZones.classify_zones(hazard)
        for c in configs:
            print(f"  {c.zone_code}: {c.method}")
        ```
        """
    )
    return (FloodZones,)


@app.cell
def __(mo):
    mo.md("## Step 4: Interpolation")
    return ()


@app.cell
def __(mo):
    from dfirm2depth import Interpolate

    mo.md(
        """
        Two methods available:

        - **TIN** (default): `Interpolate.tin(wse_points, grid_spec)`
          - Delaunay triangulation with linear interpolation
          - Physically correct for WSE between cross-sections

        - **IDW**: `Interpolate.idw(wse_points, grid_spec, power=2.0)`
          - Inverse distance weighting
          - Matches ArcGIS IDW tool from FEMA tutorial
        """
    )
    return (Interpolate,)


@app.cell
def __(mo):
    mo.md("## Step 5: Depth Calculation")
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ```python
        depth = DepthGrid.compute(wse_grid, dem_path, grid_spec, zone_mask)
        # depth = max(WSE - DEM, 0), masked to zone boundary
        ```
        """
    )
    return ()


if __name__ == "__main__":
    app.run()
