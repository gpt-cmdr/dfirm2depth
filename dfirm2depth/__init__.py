"""dfirm2depth - Automated FEMA DFIRM to Depth Grid conversion."""

__version__ = "0.1.0"

# Core imports (always available)
from .config import GridSpec, PipelineConfig, ZoneConfig
from .logging_config import get_logger, log_call, setup_logging
from .validation import ValidationReport, ValidationResult, ValidationSeverity

# Processing modules (lazy-loaded for faster import)
from .cross_sections import CrossSections
from .depth import DepthGrid
from .infill import Infill
from .ingest import NfhlIngest
from .interpolate import Interpolate
from .mosaic import Mosaic
from .pipeline import Pipeline
from .zones import FloodZones


def __getattr__(name: str):
    """Lazy loading for optional modules."""
    if name == "DemAcquire":
        from .dem import DemAcquire

        return DemAcquire
    elif name == "NfhlRest":
        from .nfhl_rest import NfhlRest

        return NfhlRest
    elif name == "QualityAssurance":
        from .qa import QualityAssurance

        return QualityAssurance
    elif name == "StacCatalog":
        from .stac import StacCatalog

        return StacCatalog
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    # Config
    "GridSpec",
    "PipelineConfig",
    "ZoneConfig",
    # Logging
    "get_logger",
    "log_call",
    "setup_logging",
    # Validation
    "ValidationReport",
    "ValidationResult",
    "ValidationSeverity",
    # Processing
    "CrossSections",
    "DepthGrid",
    "Infill",
    "NfhlIngest",
    "Interpolate",
    "Mosaic",
    "Pipeline",
    "FloodZones",
    # Lazy-loaded
    "DemAcquire",
    "NfhlRest",
    "QualityAssurance",
    "StacCatalog",
]
