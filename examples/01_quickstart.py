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

__generated_with = "0.20.4"
app = marimo.App()


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # dfirm2depth Quickstart

        End-to-end pipeline: NFHL data + DEM -> Depth Grid COG.

        ## Configuration

        Point this notebook at your data by editing the paths below.
        """
    )
    return (mo,)


@app.cell
def _(mo):
    config_yaml = mo.ui.text_area(
        value="""aoi: "data/aoi.shp"

    nfhl:
      directory: "data/NFHL"

    dem:
      source: "usgs_3dep"
      resolution: 10

    output:
      directory: "output"
    """,
        label="Pipeline Config (YAML)",
    )
    config_yaml
    return (config_yaml,)


@app.cell
def _(config_yaml):
    import yaml
    from pathlib import Path

    config_data = yaml.safe_load(config_yaml.value)
    print(f"AOI: {config_data['aoi']}")
    print(f"NFHL: {config_data['nfhl']}")
    print(f"DEM: {config_data['dem']}")
    return


@app.cell
def _(mo):
    mo.md("""
    ## Running the Pipeline

    ```python
    from dfirm2depth import Pipeline, PipelineConfig

    config = PipelineConfig.from_yaml("config.yaml")
    result = Pipeline.run(config)
    print(f"Output: {result}")
    ```

    The pipeline will:
    1. Load NFHL data (S_FLD_HAZ_AR, S_XS, S_BFE)
    2. Validate inputs
    3. Acquire DEM (local or USGS 3DEP)
    4. Reproject to DEM CRS
    5. Process each flood zone
    6. Mosaic zone grids
    7. Output final depth COG
    """)
    return


if __name__ == "__main__":
    app.run()
