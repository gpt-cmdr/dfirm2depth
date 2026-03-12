# Cross-Section Processing

## Workflow
1. Clip XS lines to zone boundary
2. Filter to XS with valid WSEL_REG
3. Densify lines (add vertices at regular spacing)
4. Convert line vertices to points
5. Each point inherits WSEL_REG from parent XS
6. Optionally incorporate S_BFE elevation points
7. Result: point cloud of (x, y, wsel) for interpolation

## Key Considerations
- XS may span multiple zones; clip to zone boundary
- Missing WSEL_REG: skip XS, warn. If >50% missing, downgrade zone.
- Densify spacing should match DEM resolution
- Group XS by WTR_NM for overlapping streams
- BFE lines supplement XS data (same WSEL representation)
