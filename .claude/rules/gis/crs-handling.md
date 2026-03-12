# CRS Handling

- NFHL data arrives in NAD83 geographic (EPSG:4269)
- DEM may be any projected or geographic CRS
- **Strategy**: Reproject all vectors to DEM CRS immediately after loading
- All processing happens in DEM's projected CRS
- GridSpec (from DEM) governs all raster operations

## Vertical Datum
- Compare V_DATUM field (NAVD88/NGVD29) against DEM vertical datum
- Warn if mismatch; support pyproj compound CRS conversion
- LEN_UNIT field should match DEM elevation units
