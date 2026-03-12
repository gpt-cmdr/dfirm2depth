"""Synthetic NFHL fixtures and sample DEM for testing."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from affine import Affine
from pyproj import CRS
from shapely.geometry import LineString, Point, Polygon, box


@pytest.fixture
def tmp_output(tmp_path):
    """Temporary output directory."""
    out = tmp_path / "output"
    out.mkdir()
    return out


@pytest.fixture
def sample_aoi():
    """Small AOI polygon in UTM Zone 15N."""
    polygon = box(500000, 3300000, 501000, 3301000)
    return gpd.GeoDataFrame(geometry=[polygon], crs="EPSG:32615")


@pytest.fixture
def sample_aoi_4269():
    """Small AOI polygon in EPSG:4269 (NAD83)."""
    polygon = box(-95.5, 29.7, -95.4, 29.8)
    return gpd.GeoDataFrame(geometry=[polygon], crs="EPSG:4269")


@pytest.fixture
def sample_hazard_areas():
    """Synthetic S_FLD_HAZ_AR with AE, AH, AO, and X zones."""
    zones = [
        {"FLD_ZONE": "AE", "SFHA_TF": "T", "STATIC_BFE": None, "DEPTH": None},
        {"FLD_ZONE": "AH", "SFHA_TF": "T", "STATIC_BFE": 35.0, "DEPTH": None},
        {"FLD_ZONE": "AO", "SFHA_TF": "T", "STATIC_BFE": None, "DEPTH": 2.0},
        {"FLD_ZONE": "X", "SFHA_TF": "F", "STATIC_BFE": None, "DEPTH": None},
    ]
    geometries = [
        box(500000, 3300000, 500500, 3300500),  # AE
        box(500500, 3300000, 501000, 3300500),  # AH
        box(500000, 3300500, 500500, 3301000),  # AO
        box(500500, 3300500, 501000, 3301000),  # X
    ]
    gdf = gpd.GeoDataFrame(zones, geometry=geometries, crs="EPSG:32615")
    return gdf


@pytest.fixture
def sample_cross_sections():
    """Synthetic S_XS cross-section lines with WSEL_REG."""
    lines = [
        LineString([(500000, 3300100), (500500, 3300100)]),
        LineString([(500000, 3300200), (500500, 3300200)]),
        LineString([(500000, 3300300), (500500, 3300300)]),
        LineString([(500000, 3300400), (500500, 3300400)]),
    ]
    data = {
        "WTR_NM": ["CREEK", "CREEK", "CREEK", "CREEK"],
        "WSEL_REG": [30.0, 31.0, 32.0, 33.0],
    }
    return gpd.GeoDataFrame(data, geometry=lines, crs="EPSG:32615")


@pytest.fixture
def sample_bfe_lines():
    """Synthetic S_BFE lines with ELEV."""
    lines = [
        LineString([(500000, 3300150), (500500, 3300150)]),
        LineString([(500000, 3300350), (500500, 3300350)]),
    ]
    data = {"ELEV": [30.5, 32.5]}
    return gpd.GeoDataFrame(data, geometry=lines, crs="EPSG:32615")


@pytest.fixture
def sample_dem(tmp_path):
    """Create a small synthetic DEM raster (100x100 pixels, 10m resolution)."""
    dem_path = tmp_path / "dem.tif"
    height, width = 100, 100
    transform = Affine(10.0, 0.0, 500000.0, 0.0, -10.0, 3301000.0)

    # Create a gentle slope from north to south (elevation 20-40)
    rows = np.arange(height)
    elevation = np.tile(20.0 + rows * 0.2, (width, 1)).T
    # Add some noise
    rng = np.random.default_rng(42)
    elevation += rng.normal(0, 0.5, elevation.shape)

    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "width": width,
        "height": height,
        "count": 1,
        "crs": "EPSG:32615",
        "transform": transform,
        "nodata": -9999.0,
    }

    with rasterio.open(dem_path, "w", **profile) as dst:
        dst.write(elevation.astype(np.float32), 1)

    return dem_path


@pytest.fixture
def sample_grid_spec():
    """GridSpec matching the sample DEM."""
    from dfirm2depth.config import GridSpec

    return GridSpec(
        crs=CRS.from_epsg(32615),
        transform=Affine(10.0, 0.0, 500000.0, 0.0, -10.0, 3301000.0),
        width=100,
        height=100,
        resolution=10.0,
        bounds=(500000.0, 3300000.0, 501000.0, 3301000.0),
        nodata=-9999.0,
    )
