"""Tests for pipeline module."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from shapely.geometry import box

from dfirm2depth.config import GridSpec, PipelineConfig, ZoneConfig
from dfirm2depth.pipeline import Pipeline


class TestPipeline:
    def test_derive_grid_spec(self, sample_dem):
        gs = Pipeline._derive_grid_spec(sample_dem)
        assert gs.width == 100
        assert gs.height == 100
        assert gs.resolution == 10.0
        assert gs.nodata == -9999.0

    def test_run_zone_ae(
        self, sample_hazard_areas, sample_cross_sections, sample_dem, sample_grid_spec, tmp_output
    ):
        from dfirm2depth.zones import FloodZones

        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        zc = ZoneConfig(zone_code="AE", method="tin")

        result = Pipeline.run_zone(
            zone_config=zc,
            hazard=ae,
            xs=sample_cross_sections,
            bfe=None,
            dem_path=sample_dem,
            grid_spec=sample_grid_spec,
            output_dir=tmp_output,
        )
        assert result is not None
        assert result.exists()

    def test_run_zone_ah(
        self, sample_hazard_areas, sample_dem, sample_grid_spec, tmp_output
    ):
        from dfirm2depth.zones import FloodZones

        ah = FloodZones.extract_zone(sample_hazard_areas, "AH")
        zc = ZoneConfig(zone_code="AH", method="constant_surface")

        result = Pipeline.run_zone(
            zone_config=zc,
            hazard=ah,
            xs=None,
            bfe=None,
            dem_path=sample_dem,
            grid_spec=sample_grid_spec,
            output_dir=tmp_output,
        )
        assert result is not None
        assert result.exists()

    def test_run_zone_ao(
        self, sample_hazard_areas, sample_dem, sample_grid_spec, tmp_output
    ):
        from dfirm2depth.zones import FloodZones

        ao = FloodZones.extract_zone(sample_hazard_areas, "AO")
        zc = ZoneConfig(zone_code="AO", method="depth_above_ground")

        result = Pipeline.run_zone(
            zone_config=zc,
            hazard=ao,
            xs=None,
            bfe=None,
            dem_path=sample_dem,
            grid_spec=sample_grid_spec,
            output_dir=tmp_output,
        )
        assert result is not None
        assert result.exists()

    def test_run_zone_skip(
        self, sample_hazard_areas, sample_dem, sample_grid_spec, tmp_output
    ):
        from dfirm2depth.zones import FloodZones

        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        zc = ZoneConfig(zone_code="AE", method="skip")

        result = Pipeline.run_zone(
            zone_config=zc,
            hazard=ae,
            xs=None,
            bfe=None,
            dem_path=sample_dem,
            grid_spec=sample_grid_spec,
            output_dir=tmp_output,
        )
        assert result is None
