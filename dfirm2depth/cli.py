"""Typer CLI for dfirm2depth."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from .logging_config import setup_logging

app = typer.Typer(
    name="dfirm2depth",
    help="Automated FEMA DFIRM to Depth Grid conversion.",
    rich_markup_mode="rich",
)
console = Console()


@app.command()
def run(
    config: Path = typer.Argument(..., help="Path to YAML config file"),
    zones: Optional[list[str]] = typer.Option(None, help="Zone codes to process (e.g. AE AH)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
) -> None:
    """Run the full DFIRM-to-depth pipeline."""
    import logging

    setup_logging(log_level=logging.DEBUG if verbose else logging.INFO)

    from .config import PipelineConfig, ZoneConfig, DEFAULT_ZONE_METHODS
    from .pipeline import Pipeline

    pipeline_config = PipelineConfig.from_yaml(config)

    # Override zones if specified on command line
    if zones:
        zone_configs = [
            ZoneConfig(
                zone_code=z,
                method=DEFAULT_ZONE_METHODS.get(z, "skip"),
            )
            for z in zones
        ]
        # Create new config with overridden zones (frozen dataclass workaround)
        pipeline_config = PipelineConfig(
            aoi_path=pipeline_config.aoi_path,
            nfhl_dir=pipeline_config.nfhl_dir,
            nfhl_gdb=pipeline_config.nfhl_gdb,
            dem_path=pipeline_config.dem_path,
            dem_source=pipeline_config.dem_source,
            output_dir=pipeline_config.output_dir,
            dem_resolution=pipeline_config.dem_resolution,
            zones=zone_configs,
            vertical_unit=pipeline_config.vertical_unit,
            generate_stac=pipeline_config.generate_stac,
            idw_power=pipeline_config.idw_power,
            idw_max_points=pipeline_config.idw_max_points,
            nominal_infill_depth=pipeline_config.nominal_infill_depth,
        )

    result = Pipeline.run(pipeline_config)
    console.print(f"[green]Pipeline complete:[/green] {result}")


@app.command()
def validate(
    nfhl_dir: Path = typer.Argument(..., help="Directory containing NFHL shapefiles"),
    aoi: Path = typer.Argument(..., help="Path to AOI file"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Validate NFHL data before running pipeline."""
    import logging

    setup_logging(log_level=logging.DEBUG if verbose else logging.INFO)

    from .ingest import NfhlIngest
    from .zones import FloodZones

    aoi_gdf = NfhlIngest.load_aoi(aoi)
    files = NfhlIngest.find_nfhl_files(nfhl_dir)

    if files["hazard_areas"] is None:
        console.print("[red]Error:[/red] S_FLD_HAZ_AR not found in NFHL directory")
        raise typer.Exit(1)

    hazard = NfhlIngest.load_hazard_areas(files["hazard_areas"])
    xs = NfhlIngest.load_cross_sections(files["cross_sections"]) if files["cross_sections"] else None

    report = NfhlIngest.validate(hazard, xs, aoi_gdf)
    report.print_report()

    if report.is_valid:
        console.print("[green]Validation passed[/green]")

        # Show detected zones
        zone_counts = FloodZones.detect_zones(hazard)
        console.print("\nDetected zones:")
        for zone, count in sorted(zone_counts.items()):
            console.print(f"  {zone}: {count} features")
    else:
        console.print("[red]Validation failed[/red]")
        raise typer.Exit(1)


@app.command()
def dem(
    aoi: Path = typer.Argument(..., help="Path to AOI file"),
    resolution: int = typer.Option(10, "--resolution", "-r", help="DEM resolution (1, 10, 30)"),
    output_dir: Path = typer.Option(Path("."), "--output-dir", "-o"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Download DEM from USGS 3DEP for an area of interest."""
    import logging

    setup_logging(log_level=logging.DEBUG if verbose else logging.INFO)

    from .dem import DemAcquire
    from .ingest import NfhlIngest

    aoi_gdf = NfhlIngest.load_aoi(aoi)
    dem_path = DemAcquire.from_usgs_3dep(aoi_gdf, resolution, output_dir)
    console.print(f"[green]DEM saved:[/green] {dem_path}")


@app.command()
def qa(
    depth_cog: Path = typer.Argument(..., help="Path to depth grid COG"),
    nfhl_dir: Optional[Path] = typer.Option(None, help="NFHL directory for spatial QA"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Run quality assurance on a depth grid."""
    import logging

    setup_logging(log_level=logging.DEBUG if verbose else logging.INFO)

    from .qa import QualityAssurance

    stats = QualityAssurance.compute_stats(depth_cog)
    console.print("\n[bold]Depth Grid Statistics[/bold]")
    for key, value in stats.items():
        if isinstance(value, float):
            console.print(f"  {key}: {value:.4f}")
        else:
            console.print(f"  {key}: {value}")

    if nfhl_dir:
        try:
            qa_report = QualityAssurance.spatial_qa(depth_cog, nfhl_dir)
            console.print("\n[bold]Spatial QA[/bold]")
            for key, value in qa_report.items():
                console.print(f"  {key}: {value}")
        except Exception as e:
            console.print(f"[yellow]Spatial QA failed:[/yellow] {e}")


if __name__ == "__main__":
    app()
