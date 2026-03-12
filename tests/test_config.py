"""Tests for config module."""

from pathlib import Path

import pytest
import yaml

from dfirm2depth.config import (
    DEFAULT_ZONE_METHODS,
    GridSpec,
    PipelineConfig,
    ZoneConfig,
)


class TestZoneConfig:
    def test_defaults(self):
        zc = ZoneConfig(zone_code="AE", method="tin")
        assert zc.zone_code == "AE"
        assert zc.method == "tin"
        assert zc.idw_power == 2.0
        assert zc.idw_max_points == 12
        assert zc.nominal_depth == 0.1

    def test_frozen(self):
        zc = ZoneConfig(zone_code="AE", method="tin")
        with pytest.raises(AttributeError):
            zc.method = "idw"


class TestPipelineConfig:
    def test_from_yaml(self, tmp_path):
        config_data = {
            "aoi": "data/aoi.shp",
            "nfhl": {"directory": "data/NFHL"},
            "dem": {"source": "local", "path": "data/dem.tif", "resolution": 10},
            "output": {"directory": "output", "generate_stac": False},
            "zones": [
                {"code": "AE", "method": "tin"},
                {"code": "AH", "method": "constant_surface"},
            ],
            "options": {
                "idw_power": 3.0,
                "vertical_unit": "feet",
            },
        }
        yaml_path = tmp_path / "config.yaml"
        with open(yaml_path, "w") as f:
            yaml.dump(config_data, f)

        config = PipelineConfig.from_yaml(yaml_path)
        assert config.aoi_path == Path("data/aoi.shp")
        assert config.nfhl_dir == Path("data/NFHL")
        assert config.dem_source == "local"
        assert len(config.zones) == 2
        assert config.zones[0].zone_code == "AE"
        assert config.zones[0].method == "tin"

    def test_get_zone_config_explicit(self):
        zc = ZoneConfig(zone_code="AE", method="idw", idw_power=3.0)
        config = PipelineConfig(
            aoi_path=Path("aoi.shp"),
            nfhl_dir=Path("nfhl"),
            zones=[zc],
        )
        result = config.get_zone_config("AE")
        assert result.method == "idw"
        assert result.idw_power == 3.0

    def test_get_zone_config_default(self):
        config = PipelineConfig(aoi_path=Path("aoi.shp"), nfhl_dir=Path("nfhl"))
        result = config.get_zone_config("AH")
        assert result.method == "constant_surface"


class TestDefaultZoneMethods:
    def test_detailed_zones_use_tin(self):
        assert DEFAULT_ZONE_METHODS["AE"] == "tin"
        assert DEFAULT_ZONE_METHODS["VE"] == "tin"

    def test_ah_uses_constant_surface(self):
        assert DEFAULT_ZONE_METHODS["AH"] == "constant_surface"

    def test_ao_uses_depth(self):
        assert DEFAULT_ZONE_METHODS["AO"] == "depth_above_ground"

    def test_non_sfha_excluded(self):
        assert DEFAULT_ZONE_METHODS["X"] == "exclude"
        assert DEFAULT_ZONE_METHODS["D"] == "exclude"
