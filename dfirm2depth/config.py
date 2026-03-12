"""Core configuration dataclasses for dfirm2depth."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from affine import Affine
from pyproj import CRS


@dataclass(frozen=True)
class GridSpec:
    """Raster alignment spec derived from DEM. Every raster op aligns to this."""

    crs: CRS
    transform: Affine
    width: int
    height: int
    resolution: float
    bounds: tuple[float, float, float, float]  # (left, bottom, right, top)
    nodata: float = -9999.0


@dataclass(frozen=True)
class ZoneConfig:
    """Processing configuration for a single flood zone."""

    zone_code: str  # "AE", "AH", "AO", "A", etc.
    method: str  # "tin", "idw", "constant_surface", "depth_above_ground", "skip"
    idw_power: float = 2.0
    idw_max_points: int = 12
    nominal_depth: float = 0.1  # ft for infill


# Default zone method mapping
DEFAULT_ZONE_METHODS: dict[str, str] = {
    "AE": "tin",
    "VE": "tin",
    "AH": "constant_surface",
    "AO": "depth_above_ground",
    "A": "skip",
    "V": "skip",
    "AR": "tin",
    "A99": "skip",
    "X": "exclude",
    "D": "exclude",
}


@dataclass(frozen=True)
class PipelineConfig:
    """Full pipeline configuration."""

    aoi_path: Path
    nfhl_dir: Path | None = None
    nfhl_gdb: Path | None = None
    dem_path: Path | None = None  # None = auto-download from USGS 3DEP
    dem_source: str = "usgs_3dep"  # "local" or "usgs_3dep"
    output_dir: Path = Path("output")
    dem_resolution: int = 10
    zones: list[ZoneConfig] = field(default_factory=list)
    vertical_unit: str = "feet"
    generate_stac: bool = False
    idw_power: float = 2.0
    idw_max_points: int = 12
    nominal_infill_depth: float = 0.1

    @classmethod
    def from_yaml(cls, path: str | Path) -> PipelineConfig:
        """Load pipeline configuration from a YAML file."""
        path = Path(path)
        with open(path) as f:
            data = yaml.safe_load(f)

        zones = []
        if "zones" in data:
            for z in data["zones"]:
                zones.append(
                    ZoneConfig(
                        zone_code=z["code"],
                        method=z.get("method", DEFAULT_ZONE_METHODS.get(z["code"], "skip")),
                        idw_power=z.get("idw_power", data.get("options", {}).get("idw_power", 2.0)),
                        idw_max_points=z.get(
                            "idw_max_points",
                            data.get("options", {}).get("idw_max_points", 12),
                        ),
                        nominal_depth=z.get(
                            "nominal_depth",
                            data.get("options", {}).get("nominal_infill_depth", 0.1),
                        ),
                    )
                )

        nfhl = data.get("nfhl", {})
        dem = data.get("dem", {})
        output = data.get("output", {})
        options = data.get("options", {})

        dem_source = dem.get("source", "usgs_3dep")
        dem_path_str = dem.get("path")

        return cls(
            aoi_path=Path(data["aoi"]),
            nfhl_dir=Path(nfhl["directory"]) if "directory" in nfhl else None,
            nfhl_gdb=Path(nfhl["geodatabase"]) if "geodatabase" in nfhl else None,
            dem_path=Path(dem_path_str) if dem_path_str else None,
            dem_source=dem_source,
            output_dir=Path(output.get("directory", "output")),
            dem_resolution=dem.get("resolution", 10),
            zones=zones,
            vertical_unit=options.get("vertical_unit", "feet"),
            generate_stac=output.get("generate_stac", False),
            idw_power=options.get("idw_power", 2.0),
            idw_max_points=options.get("idw_max_points", 12),
            nominal_infill_depth=options.get("nominal_infill_depth", 0.1),
        )

    def get_zone_config(self, zone_code: str) -> ZoneConfig:
        """Get zone configuration, falling back to defaults."""
        for z in self.zones:
            if z.zone_code == zone_code:
                return z
        method = DEFAULT_ZONE_METHODS.get(zone_code, "skip")
        return ZoneConfig(
            zone_code=zone_code,
            method=method,
            idw_power=self.idw_power,
            idw_max_points=self.idw_max_points,
            nominal_depth=self.nominal_infill_depth,
        )
