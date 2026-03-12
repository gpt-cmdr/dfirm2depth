# DFIRM Schema

## S_FLD_HAZ_AR (Flood Hazard Areas)
Key fields:
- `FLD_ZONE`: Flood zone designation (AE, AH, AO, A, VE, X, etc.)
- `SFHA_TF`: Special Flood Hazard Area flag (T/F)
- `STATIC_BFE`: Static Base Flood Elevation (for AH zones)
- `DEPTH`: Flood depth (for AO zones, typically 1, 2, or 3 ft)
- `V_DATUM`: Vertical datum (NAVD88 or NGVD29)
- `LEN_UNIT`: Length unit
- `BFE_REVERT`: BFE for AR zones (levee revert scenario)

## S_XS (Cross Sections)
Key fields:
- `WTR_NM`: Water body name
- `WSEL_REG`: Regulatory water surface elevation (1% annual chance)
- `XS_LN_TYP`: Cross-section line type
- `LEN_UNIT`: Length unit

## S_BFE (Base Flood Elevation Lines)
Key fields:
- `ELEV`: Base flood elevation
- `LEN_UNIT`: Length unit
