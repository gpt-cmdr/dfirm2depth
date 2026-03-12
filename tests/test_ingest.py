"""Tests for ingest module."""

import geopandas as gpd
import pytest
from shapely.geometry import box

from dfirm2depth.ingest import NfhlIngest
from dfirm2depth.validation import ValidationSeverity


class TestNfhlIngest:
    def test_validate_valid_data(self, sample_hazard_areas, sample_cross_sections, sample_aoi):
        report = NfhlIngest.validate(sample_hazard_areas, sample_cross_sections, sample_aoi)
        assert report.is_valid

    def test_validate_empty_hazard(self, sample_aoi):
        empty = gpd.GeoDataFrame(columns=["FLD_ZONE", "SFHA_TF", "geometry"])
        report = NfhlIngest.validate(empty, None, sample_aoi)
        assert not report.is_valid

    def test_validate_no_cross_sections(self, sample_hazard_areas, sample_aoi):
        report = NfhlIngest.validate(sample_hazard_areas, None, sample_aoi)
        assert report.is_valid  # Warning but not error
        assert report.has_warnings

    def test_validate_empty_aoi(self, sample_hazard_areas):
        empty_aoi = gpd.GeoDataFrame(columns=["geometry"])
        report = NfhlIngest.validate(sample_hazard_areas, None, empty_aoi)
        assert not report.is_valid

    def test_save_and_load_geoparquet(self, sample_hazard_areas, tmp_path):
        path = tmp_path / "hazard.parquet"
        NfhlIngest.save_geoparquet(sample_hazard_areas, path)
        assert path.exists()

        loaded = gpd.read_parquet(path)
        assert len(loaded) == len(sample_hazard_areas)

    def test_find_nfhl_files_empty(self, tmp_path):
        result = NfhlIngest.find_nfhl_files(tmp_path)
        assert result["hazard_areas"] is None
        assert result["cross_sections"] is None
        assert result["bfe_lines"] is None
