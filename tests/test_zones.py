"""Tests for zones module."""

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from dfirm2depth.zones import FloodZones


class TestFloodZones:
    def test_clip_to_aoi(self, sample_hazard_areas, sample_aoi):
        clipped = FloodZones.clip_to_aoi(sample_hazard_areas, sample_aoi)
        assert len(clipped) > 0
        assert len(clipped) <= len(sample_hazard_areas)

    def test_extract_zone(self, sample_hazard_areas):
        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        assert len(ae) == 1
        assert ae.iloc[0]["FLD_ZONE"] == "AE"

    def test_extract_zone_empty(self, sample_hazard_areas):
        missing = FloodZones.extract_zone(sample_hazard_areas, "VE")
        assert len(missing) == 0

    def test_create_sfha_boundary(self, sample_hazard_areas):
        sfha = FloodZones.create_sfha_boundary(sample_hazard_areas)
        assert len(sfha) > 0

    def test_detect_zones(self, sample_hazard_areas):
        zones = FloodZones.detect_zones(sample_hazard_areas)
        assert "AE" in zones
        assert "AH" in zones
        assert "AO" in zones
        assert "X" in zones

    def test_classify_zones(self, sample_hazard_areas):
        configs = FloodZones.classify_zones(sample_hazard_areas)
        codes = [c.zone_code for c in configs]
        # X should be excluded (method="exclude")
        assert "X" not in codes
        assert "AE" in codes

    def test_rasterize_zone(self, sample_hazard_areas, sample_grid_spec):
        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        mask = FloodZones.rasterize_zone(ae, sample_grid_spec)
        assert mask.shape == (sample_grid_spec.height, sample_grid_spec.width)
        assert mask.dtype == bool
        assert mask.any()  # Some pixels should be True

    def test_get_zone_elevation_source_ae(self, sample_hazard_areas):
        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        info = FloodZones.get_zone_elevation_source("AE", ae)
        assert info["source"] == "cross_sections"

    def test_get_zone_elevation_source_ah(self, sample_hazard_areas):
        ah = FloodZones.extract_zone(sample_hazard_areas, "AH")
        info = FloodZones.get_zone_elevation_source("AH", ah)
        assert info["source"] == "static_bfe"
        assert 35.0 in info["values"]

    def test_get_zone_elevation_source_ao(self, sample_hazard_areas):
        ao = FloodZones.extract_zone(sample_hazard_areas, "AO")
        info = FloodZones.get_zone_elevation_source("AO", ao)
        assert info["source"] == "depth_field"
        assert 2.0 in info["values"]
