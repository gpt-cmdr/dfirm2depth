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
        # DEM Acquisition from USGS 3DEP

        Download elevation data from the USGS 3D Elevation Program (3DEP)
        hosted on AWS S3.

        ## Available Resolutions

        | Resolution | Source | Coverage |
        |-----------|--------|----------|
        | 1m | LiDAR-derived | Partial CONUS |
        | 10m | 1/3 arc-second | Good CONUS |
        | 30m | 1 arc-second | Full CONUS |
        """
    )
    return (mo,)


@app.cell
def __(mo):
    mo.md(
        """
        ## Usage

        ```python
        from dfirm2depth import DemAcquire, NfhlIngest

        # Load AOI
        aoi = NfhlIngest.load_aoi("data/aoi.shp")

        # Download 10m DEM
        dem_path = DemAcquire.from_usgs_3dep(aoi, resolution=10, output_dir="output")

        # Or use a local DEM
        dem_path = DemAcquire.from_file("data/dem.tif", aoi, output_dir="output")

        # Derive GridSpec (governs all raster operations)
        grid_spec = DemAcquire.derive_grid_spec(dem_path)
        print(f"CRS: {grid_spec.crs}")
        print(f"Resolution: {grid_spec.resolution}")
        print(f"Size: {grid_spec.width} x {grid_spec.height}")
        ```
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## Vertical Unit Conversion

        NFHL elevations are typically in feet (NAVD88).
        USGS 3DEP DEMs are in meters.

        ```python
        # Convert DEM from meters to feet
        DemAcquire.convert_vertical_units(dem_path, "meters", "feet")
        ```
        """
    )
    return ()


if __name__ == "__main__":
    app.run()
