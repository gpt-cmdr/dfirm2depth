"""Tests for cross_sections module."""

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import LineString, Point

from dfirm2depth.cross_sections import CrossSections


class TestCrossSections:
    def test_clip_to_zone(self, sample_cross_sections, sample_hazard_areas):
        from dfirm2depth.zones import FloodZones

        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        clipped = CrossSections.clip_to_zone(sample_cross_sections, ae)
        assert len(clipped) > 0
        assert len(clipped) <= len(sample_cross_sections)

    def test_densify_lines(self, sample_cross_sections):
        densified = CrossSections.densify_lines(sample_cross_sections, spacing=50.0)
        assert len(densified) == len(sample_cross_sections)
        # Each line should have more vertices after densification
        for orig, dense in zip(
            sample_cross_sections.geometry, densified.geometry, strict=False
        ):
            assert len(list(dense.coords)) >= len(list(orig.coords))

    def test_lines_to_points(self, sample_cross_sections):
        points = CrossSections.lines_to_points(sample_cross_sections)
        assert len(points) > len(sample_cross_sections)
        assert all(p.geom_type == "Point" for p in points.geometry)

    def test_lines_to_points_preserves_wsel(self, sample_cross_sections):
        points = CrossSections.lines_to_points(sample_cross_sections)
        assert "WSEL_REG" in points.columns
        assert not points["WSEL_REG"].isna().all()

    def test_assign_wsel_already_present(self, sample_cross_sections):
        points = CrossSections.lines_to_points(sample_cross_sections)
        result = CrossSections.assign_wsel(points, sample_cross_sections)
        assert "WSEL_REG" in result.columns

    def test_sample_dem(self, sample_cross_sections, sample_dem):
        points = CrossSections.lines_to_points(sample_cross_sections)
        result = CrossSections.sample_dem(points, sample_dem)
        assert "dem_elev" in result.columns
        assert not result["dem_elev"].isna().all()

    def test_build_wse_points(self, sample_cross_sections, sample_hazard_areas, sample_dem):
        from dfirm2depth.zones import FloodZones

        ae = FloodZones.extract_zone(sample_hazard_areas, "AE")
        points = CrossSections.build_wse_points(
            xs_gdf=sample_cross_sections,
            zone_gdf=ae,
            dem_path=sample_dem,
            densify_spacing=50.0,
        )
        assert len(points) > 0
        assert "WSEL_REG" in points.columns
