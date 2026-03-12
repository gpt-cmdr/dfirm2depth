"""Tests for validation module."""

from datetime import datetime

from dfirm2depth.validation import ValidationReport, ValidationResult, ValidationSeverity


class TestValidationSeverity:
    def test_ordering(self):
        assert ValidationSeverity.INFO < ValidationSeverity.WARNING
        assert ValidationSeverity.WARNING < ValidationSeverity.ERROR
        assert ValidationSeverity.ERROR < ValidationSeverity.CRITICAL

    def test_values(self):
        assert ValidationSeverity.INFO == 0
        assert ValidationSeverity.CRITICAL == 3


class TestValidationResult:
    def test_create(self):
        r = ValidationResult(
            check_name="test",
            severity=ValidationSeverity.INFO,
            passed=True,
            message="All good",
        )
        assert r.passed
        assert r.severity == ValidationSeverity.INFO

    def test_str(self):
        r = ValidationResult(
            check_name="test",
            severity=ValidationSeverity.ERROR,
            passed=False,
            message="Failed",
        )
        s = str(r)
        assert "ERROR" in s
        assert "FAIL" in s
        assert "Failed" in s

    def test_frozen(self):
        r = ValidationResult("test", ValidationSeverity.INFO, True, "ok")
        # Frozen dataclass - can't modify
        import pytest

        with pytest.raises(AttributeError):
            r.passed = False


class TestValidationReport:
    def test_is_valid_with_no_errors(self):
        results = [
            ValidationResult("c1", ValidationSeverity.INFO, True, "ok"),
            ValidationResult("c2", ValidationSeverity.WARNING, True, "warn"),
        ]
        report = ValidationReport("test", datetime.now(), results)
        assert report.is_valid

    def test_is_valid_with_error(self):
        results = [
            ValidationResult("c1", ValidationSeverity.INFO, True, "ok"),
            ValidationResult("c2", ValidationSeverity.ERROR, False, "fail"),
        ]
        report = ValidationReport("test", datetime.now(), results)
        assert not report.is_valid

    def test_has_warnings(self):
        results = [
            ValidationResult("c1", ValidationSeverity.WARNING, True, "warn"),
        ]
        report = ValidationReport("test", datetime.now(), results)
        assert report.has_warnings

    def test_summary(self):
        results = [
            ValidationResult("c1", ValidationSeverity.INFO, True, "ok"),
            ValidationResult("c2", ValidationSeverity.WARNING, True, "warn"),
            ValidationResult("c3", ValidationSeverity.ERROR, False, "fail"),
        ]
        report = ValidationReport("test", datetime.now(), results)
        assert "1 info" in report.summary
        assert "1 warning" in report.summary
        assert "1 error" in report.summary

    def test_get_failed_checks(self):
        results = [
            ValidationResult("c1", ValidationSeverity.INFO, True, "ok"),
            ValidationResult("c2", ValidationSeverity.ERROR, False, "fail"),
        ]
        report = ValidationReport("test", datetime.now(), results)
        failed = report.get_failed_checks()
        assert len(failed) == 1
        assert failed[0].check_name == "c2"

    def test_add(self):
        report = ValidationReport("test", datetime.now())
        assert len(report.results) == 0
        report.add(ValidationResult("c1", ValidationSeverity.INFO, True, "ok"))
        assert len(report.results) == 1
