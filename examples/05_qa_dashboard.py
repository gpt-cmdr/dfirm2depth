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
#     "duckdb>=0.9.0",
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
        # QA Dashboard

        Quality assurance for depth grid outputs using DuckDB spatial analysis.
        """
    )
    return (mo,)


@app.cell
def __(mo):
    mo.md(
        """
        ## Depth Grid Statistics

        ```python
        from dfirm2depth import QualityAssurance

        stats = QualityAssurance.compute_stats("output/depth_final.tif")
        ```

        Key metrics:
        - **min/max/mean depth**: Sanity check against expected ranges
        - **coverage_pct**: How much of the raster has valid data
        - **pct_zero**: Pixels with exactly 0 depth (boundary effects)
        - **pct_gt_10ft**: Deep flooding areas (check against known conditions)
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## COG Validation

        ```python
        cog_info = QualityAssurance.validate_cog("output/depth_final.tif")
        print(f"Valid COG: {cog_info['is_valid_cog']}")
        ```
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## CLI Usage

        ```bash
        # Basic stats
        dfirm2depth qa output/depth_final.tif

        # With spatial QA against NFHL
        dfirm2depth qa output/depth_final.tif --nfhl-dir data/NFHL
        ```
        """
    )
    return ()


if __name__ == "__main__":
    app.run()
