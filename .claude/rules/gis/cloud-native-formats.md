# Cloud-Native GIS Formats

## Raster: Cloud Optimized GeoTIFF (COG)
- All raster outputs are COG format
- Use rio-cogeo for conversion with deflate compression
- Include overviews (4 levels)
- Tiled with 512x512 block size

## Vector: GeoParquet
- Internal vector storage uses GeoParquet
- ZSTD compression for optimal size
- Preserves bbox metadata for spatial filtering
- Use `gdf.to_parquet(path, compression="zstd")`

## Input Support
- Accept shapefile, GDB, GeoJSON, GeoParquet for vectors
- Accept any rasterio-compatible format for rasters
- Use pyogrio as the vector I/O engine via geopandas
