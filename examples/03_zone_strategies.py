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
        # Zone Processing Strategies

        Each FEMA flood zone type requires a different approach to
        depth grid generation.
        """
    )
    return (mo,)


@app.cell
def __(mo):
    mo.md(
        """
        ## Tier 1: Detailed Study (AE, VE)

        **Method**: TIN or IDW interpolation from cross-sections

        These zones have detailed hydraulic study data:
        - `S_XS` cross-section lines with `WSEL_REG` (regulatory WSE)
        - Optionally `S_BFE` base flood elevation contour lines

        **Process**:
        1. Clip cross-sections to zone boundary
        2. Densify lines (add vertices at DEM resolution)
        3. Convert to point cloud (x, y, WSEL_REG)
        4. Interpolate WSE surface (TIN default, IDW option)
        5. Depth = WSE - DEM, clipped to >= 0
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## Tier 2a: Flat/Shallow (AH)

        **Method**: Constant water surface elevation

        AH zones have a static BFE across the entire zone:
        - `STATIC_BFE` attribute on the polygon

        **Process**:
        1. Read STATIC_BFE value from polygon
        2. Depth = STATIC_BFE - DEM for every pixel in zone
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## Tier 2b: Sheet Flow (AO)

        **Method**: Depth above ground (no DEM subtraction)

        AO zones have a uniform depth value:
        - `DEPTH` attribute on the polygon (1, 2, or 3 ft)

        **Process**:
        1. Read DEPTH value from polygon
        2. Assign constant depth to all pixels in zone
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## Tier 3: Approximate Study (A, V)

        **Method**: Skip (no BFE data available)

        These zones have no detailed study data:
        - Zone A = riverine approximate
        - Zone V = coastal approximate

        Options:
        - Skip with warning (default)
        - User-supplied WSEL (optional)
        """
    )
    return ()


@app.cell
def __(mo):
    mo.md(
        """
        ## Special: AR (Areas of Reduced Risk)

        **Method**: TIN interpolation using BFE_REVERT

        AR zones are behind levees that don't meet FEMA standards:
        - `BFE_REVERT` attribute gives the pre-accreditation BFE
        - Processed similarly to AE zones but using BFE_REVERT as WSEL
        """
    )
    return ()


if __name__ == "__main__":
    app.run()
