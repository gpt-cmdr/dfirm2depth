# Naming Conventions

- **Modules**: snake_case (e.g. `cross_sections.py`, `nfhl_rest.py`)
- **Classes**: PascalCase (e.g. `NfhlIngest`, `DepthGrid`)
- **Methods**: snake_case (e.g. `load_hazard_areas`, `compute_stats`)
- **Constants**: UPPER_SNAKE_CASE (e.g. `SFHA_ZONES`, `DEFAULT_ZONE_METHODS`)
- **Dataclasses**: PascalCase, frozen (e.g. `GridSpec`, `ZoneConfig`)
- **NFHL fields**: Match FEMA schema exactly (e.g. `FLD_ZONE`, `WSEL_REG`, `SFHA_TF`)
