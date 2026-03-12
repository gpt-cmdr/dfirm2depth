"""NFHL data ingestion - load shapefiles/GDB to GeoParquet."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import geopandas as gpd

from .logging_config import get_logger, log_call
from .validation import ValidationReport, ValidationResult, ValidationSeverity

logger = get_logger(__name__)

# Required fields per NFHL layer
HAZARD_REQUIRED_FIELDS = ["FLD_ZONE", "SFHA_TF"]
XS_REQUIRED_FIELDS = ["WTR_NM", "WSEL_REG"]
BFE_REQUIRED_FIELDS = ["ELEV"]


class NfhlIngest:
    """Load NFHL data from shapefiles or geodatabase layers."""

    @staticmethod
    @log_call
    def load_hazard_areas(path: str | Path) -> gpd.GeoDataFrame:
        """Load S_FLD_HAZ_AR from shapefile or GDB layer.

        Args:
            path: Path to shapefile or geodatabase.

        Returns:
            GeoDataFrame with flood hazard area polygons.
        """
        path = Path(path)
        gdf = gpd.read_file(path)
        logger.info(f"Loaded {len(gdf)} hazard area features from {path.name}")
        return gdf

    @staticmethod
    @log_call
    def load_cross_sections(path: str | Path) -> gpd.GeoDataFrame:
        """Load S_XS from shapefile or GDB layer.

        Args:
            path: Path to shapefile or geodatabase.

        Returns:
            GeoDataFrame with cross-section lines.
        """
        path = Path(path)
        gdf = gpd.read_file(path)
        logger.info(f"Loaded {len(gdf)} cross-section features from {path.name}")
        return gdf

    @staticmethod
    @log_call
    def load_bfe_lines(path: str | Path) -> gpd.GeoDataFrame:
        """Load S_BFE from shapefile or GDB layer.

        Args:
            path: Path to shapefile or geodatabase.

        Returns:
            GeoDataFrame with BFE lines.
        """
        path = Path(path)
        gdf = gpd.read_file(path)
        logger.info(f"Loaded {len(gdf)} BFE features from {path.name}")
        return gdf

    @staticmethod
    @log_call
    def load_aoi(path: str | Path) -> gpd.GeoDataFrame:
        """Load AOI polygon from shapefile, GeoJSON, or GeoParquet.

        Args:
            path: Path to AOI file.

        Returns:
            GeoDataFrame with AOI polygon(s).
        """
        path = Path(path)
        if path.suffix == ".parquet":
            gdf = gpd.read_parquet(path)
        else:
            gdf = gpd.read_file(path)
        logger.info(f"Loaded AOI with {len(gdf)} features from {path.name}")
        return gdf

    @staticmethod
    @log_call
    def load_from_gdb(gdb_path: str | Path) -> dict[str, gpd.GeoDataFrame]:
        """Load all NFHL layers from a FEMA geodatabase.

        Args:
            gdb_path: Path to .gdb directory.

        Returns:
            Dictionary mapping layer names to GeoDataFrames.
        """
        gdb_path = Path(gdb_path)
        import pyogrio

        layers = pyogrio.list_layers(gdb_path)
        layer_names = [l[0] for l in layers]
        logger.info(f"Found {len(layer_names)} layers in {gdb_path.name}")

        result = {}
        target_layers = {
            "S_FLD_HAZ_AR": "hazard_areas",
            "S_XS": "cross_sections",
            "S_BFE": "bfe_lines",
        }

        for layer_name, key in target_layers.items():
            if layer_name in layer_names:
                gdf = gpd.read_file(gdb_path, layer=layer_name)
                result[key] = gdf
                logger.info(f"Loaded {len(gdf)} features from {layer_name}")
            else:
                logger.warning(f"Layer {layer_name} not found in {gdb_path.name}")

        return result

    @staticmethod
    @log_call
    def save_geoparquet(gdf: gpd.GeoDataFrame, path: str | Path) -> Path:
        """Write GeoDataFrame as optimized GeoParquet.

        Args:
            gdf: GeoDataFrame to save.
            path: Output path.

        Returns:
            Path to written file.
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        gdf.to_parquet(path, compression="zstd")
        logger.info(f"Saved {len(gdf)} features to {path.name}")
        return path

    @staticmethod
    @log_call
    def validate(
        hazard: gpd.GeoDataFrame,
        xs: gpd.GeoDataFrame | None,
        aoi: gpd.GeoDataFrame,
    ) -> ValidationReport:
        """Pre-flight validation of NFHL data.

        Args:
            hazard: Flood hazard area GeoDataFrame.
            xs: Cross-section GeoDataFrame (may be None).
            aoi: Area of interest GeoDataFrame.

        Returns:
            ValidationReport with all check results.
        """
        report = ValidationReport(target="NFHL Data", timestamp=datetime.now())

        # Check hazard areas
        if hazard.empty:
            report.add(
                ValidationResult(
                    check_name="hazard_not_empty",
                    severity=ValidationSeverity.CRITICAL,
                    passed=False,
                    message="Hazard area GeoDataFrame is empty",
                )
            )
            return report

        report.add(
            ValidationResult(
                check_name="hazard_not_empty",
                severity=ValidationSeverity.INFO,
                passed=True,
                message=f"Hazard areas: {len(hazard)} features",
            )
        )

        # Check required fields in hazard
        for fld in HAZARD_REQUIRED_FIELDS:
            present = fld in hazard.columns
            report.add(
                ValidationResult(
                    check_name=f"hazard_field_{fld}",
                    severity=ValidationSeverity.ERROR if not present else ValidationSeverity.INFO,
                    passed=present,
                    message=f"Field {fld} {'present' if present else 'missing'} in hazard areas",
                )
            )

        # Check cross-sections
        if xs is not None and not xs.empty:
            report.add(
                ValidationResult(
                    check_name="xs_not_empty",
                    severity=ValidationSeverity.INFO,
                    passed=True,
                    message=f"Cross-sections: {len(xs)} features",
                )
            )
            for fld in XS_REQUIRED_FIELDS:
                present = fld in xs.columns
                report.add(
                    ValidationResult(
                        check_name=f"xs_field_{fld}",
                        severity=(
                            ValidationSeverity.WARNING if not present else ValidationSeverity.INFO
                        ),
                        passed=present,
                        message=f"Field {fld} {'present' if present else 'missing'} in XS",
                    )
                )

            # Check WSEL_REG nulls
            if "WSEL_REG" in xs.columns:
                null_count = xs["WSEL_REG"].isna().sum()
                null_pct = null_count / len(xs) * 100
                if null_pct > 50:
                    report.add(
                        ValidationResult(
                            check_name="xs_wsel_coverage",
                            severity=ValidationSeverity.WARNING,
                            passed=True,
                            message=f"{null_pct:.0f}% of XS missing WSEL_REG",
                            details={"null_count": int(null_count), "null_pct": null_pct},
                        )
                    )
        else:
            report.add(
                ValidationResult(
                    check_name="xs_not_empty",
                    severity=ValidationSeverity.WARNING,
                    passed=True,
                    message="No cross-sections provided; detailed zones (AE/VE) cannot be processed",
                )
            )

        # Check AOI
        if aoi.empty:
            report.add(
                ValidationResult(
                    check_name="aoi_not_empty",
                    severity=ValidationSeverity.CRITICAL,
                    passed=False,
                    message="AOI GeoDataFrame is empty",
                )
            )
        else:
            report.add(
                ValidationResult(
                    check_name="aoi_not_empty",
                    severity=ValidationSeverity.INFO,
                    passed=True,
                    message=f"AOI: {len(aoi)} features",
                )
            )

        # Check geometry validity
        invalid_hazard = (~hazard.is_valid).sum()
        if invalid_hazard > 0:
            report.add(
                ValidationResult(
                    check_name="hazard_geometry_valid",
                    severity=ValidationSeverity.WARNING,
                    passed=True,
                    message=f"{invalid_hazard} hazard features have invalid geometry",
                    details={"invalid_count": int(invalid_hazard)},
                )
            )

        # Check CRS
        if hazard.crs is None:
            report.add(
                ValidationResult(
                    check_name="hazard_crs",
                    severity=ValidationSeverity.ERROR,
                    passed=False,
                    message="Hazard areas have no CRS defined",
                )
            )
        else:
            report.add(
                ValidationResult(
                    check_name="hazard_crs",
                    severity=ValidationSeverity.INFO,
                    passed=True,
                    message=f"Hazard CRS: {hazard.crs}",
                )
            )

        return report

    @staticmethod
    @log_call
    def find_nfhl_files(directory: str | Path) -> dict[str, Path | None]:
        """Discover NFHL shapefiles in a directory.

        Args:
            directory: Directory to search.

        Returns:
            Dictionary with keys 'hazard_areas', 'cross_sections', 'bfe_lines'
            mapping to file paths or None if not found.
        """
        directory = Path(directory)
        result: dict[str, Path | None] = {
            "hazard_areas": None,
            "cross_sections": None,
            "bfe_lines": None,
        }

        patterns = {
            "hazard_areas": ["S_FLD_HAZ_AR.shp", "s_fld_haz_ar.shp"],
            "cross_sections": ["S_XS.shp", "s_xs.shp"],
            "bfe_lines": ["S_BFE.shp", "s_bfe.shp"],
        }

        for key, filenames in patterns.items():
            for fn in filenames:
                candidate = directory / fn
                if candidate.exists():
                    result[key] = candidate
                    break
            # Also check subdirectories one level deep
            if result[key] is None:
                for fn in filenames:
                    matches = list(directory.glob(f"*/{fn}"))
                    if matches:
                        result[key] = matches[0]
                        break

        found = [k for k, v in result.items() if v is not None]
        logger.info(f"Found NFHL files: {found}")
        return result
