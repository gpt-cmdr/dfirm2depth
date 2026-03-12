"""Validation framework for dfirm2depth."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Any


class ValidationSeverity(IntEnum):
    """Severity levels for validation results."""

    INFO = 0
    WARNING = 1
    ERROR = 2
    CRITICAL = 3


@dataclass(frozen=True)
class ValidationResult:
    """Single validation check result."""

    check_name: str
    severity: ValidationSeverity
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"[{self.severity.name}] [{status}] {self.check_name}: {self.message}"


@dataclass
class ValidationReport:
    """Aggregation of multiple validation results."""

    target: str
    timestamp: datetime
    results: list[ValidationResult] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """True if no ERROR or CRITICAL results that failed."""
        return not any(
            not r.passed and r.severity >= ValidationSeverity.ERROR for r in self.results
        )

    @property
    def has_warnings(self) -> bool:
        """True if any WARNING results."""
        return any(r.severity == ValidationSeverity.WARNING for r in self.results)

    @property
    def summary(self) -> str:
        """Summary string of result counts by severity."""
        counts = {s: 0 for s in ValidationSeverity}
        for r in self.results:
            counts[r.severity] += 1
        parts = [f"{counts[s]} {s.name.lower()}" for s in ValidationSeverity]
        return ", ".join(parts)

    def get_results_by_severity(self, severity: ValidationSeverity) -> list[ValidationResult]:
        """Filter results by severity level."""
        return [r for r in self.results if r.severity == severity]

    def get_failed_checks(self) -> list[ValidationResult]:
        """Get all failed checks."""
        return [r for r in self.results if not r.passed]

    def add(self, result: ValidationResult) -> None:
        """Add a validation result."""
        self.results.append(result)

    def print_report(self, show_passed: bool = True) -> None:
        """Print formatted validation report."""
        print(f"\nValidation Report: {self.target}")
        print(f"Timestamp: {self.timestamp.isoformat()}")
        print(f"Summary: {self.summary}")
        print(f"Valid: {self.is_valid}")
        print("-" * 60)
        for r in self.results:
            if show_passed or not r.passed:
                print(f"  {r}")
        print()
