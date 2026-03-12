# dfirm2depth Agent Guide

## Available Agents

### pipeline-specialist
Orchestrates the full DFIRM-to-depth pipeline. Understands module dependencies, zone processing tiers, and CRS management. Use for end-to-end pipeline debugging or configuration issues.

### gis-raster-specialist
Handles raster operations: DEM acquisition, COG creation, grid alignment, interpolation surface generation. Familiar with rasterio, rio-cogeo, scipy interpolation, and GridSpec management.

### fema-domain-specialist
FEMA DFIRM domain expert. Understands NFHL schema (S_FLD_HAZ_AR, S_XS, S_BFE), flood zone classification, WSEL assignment, vertical datum management, and FEMA regulatory requirements.

## Module Ownership

| Module | Primary Agent |
|--------|--------------|
| `ingest.py` | fema-domain-specialist |
| `dem.py` | gis-raster-specialist |
| `zones.py` | fema-domain-specialist |
| `cross_sections.py` | fema-domain-specialist |
| `interpolate.py` | gis-raster-specialist |
| `depth.py` | gis-raster-specialist |
| `infill.py` | gis-raster-specialist |
| `mosaic.py` | gis-raster-specialist |
| `pipeline.py` | pipeline-specialist |
| `cli.py` | pipeline-specialist |
| `qa.py` | pipeline-specialist |

## Patterns All Agents Must Follow

1. Static class pattern with `@staticmethod` + `@log_call`
2. Accept `str | Path`, convert to `Path` at method entry
3. Frozen dataclasses for all config/result containers
4. ValidationSeverity/ValidationResult/ValidationReport for all validation
5. GeoParquet for internal vector I/O, COG for all raster output
6. All raster operations align to GridSpec derived from DEM
