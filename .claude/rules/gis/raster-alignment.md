# Raster Alignment

- GridSpec is derived from the DEM and governs ALL raster operations
- Every output raster matches GridSpec dimensions, transform, and CRS
- Zone masks are rasterized to GridSpec
- Interpolation grids are built from GridSpec cell centers
- Use rasterio reproject when source rasters don't match GridSpec
