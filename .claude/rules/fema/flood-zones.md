# Flood Zone Classification

## Processing Tiers

### Tier 1 - Detailed (AE, VE)
- Have cross-sections with WSEL_REG
- Use TIN (default) or IDW interpolation
- Elevation from S_XS WSEL_REG + S_BFE ELEV

### Tier 2a - Flat/Shallow (AH)
- Constant water surface elevation
- Elevation from STATIC_BFE polygon attribute
- depth = STATIC_BFE - DEM

### Tier 2b - Sheet Flow (AO)
- Depth above ground
- Depth from DEPTH polygon attribute (1, 2, or 3 ft)
- No DEM subtraction needed

### Tier 3 - Approximate (A, V, A99)
- No BFE data available
- Default: skip with warning
- Optional: user-supplied WSEL

### Tier 4 - Non-SFHA (X, D, B, C)
- Excluded from processing
- Not within Special Flood Hazard Area

### Special - AR (Areas of Reduced Risk)
- Levee-dependent zones
- Use BFE_REVERT as WSEL
