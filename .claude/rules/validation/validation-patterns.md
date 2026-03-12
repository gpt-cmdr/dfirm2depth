# Validation Patterns

## Core Classes
- `ValidationSeverity`: INFO < WARNING < ERROR < CRITICAL
- `ValidationResult`: Single check result (check_name, severity, passed, message, details)
- `ValidationReport`: Aggregation with is_valid, has_warnings, summary properties

## Severity Guide
- **INFO**: Metadata, successful checks, statistics
- **WARNING**: Missing optional data, unusual values, performance concerns
- **ERROR**: Required data missing, invalid format, CRS undefined
- **CRITICAL**: File not found, corrupted data, blocking issues

## Patterns
- `check_*` methods return ValidationResult/ValidationReport (detailed)
- `is_valid_*` methods return bool (quick check)
- Always validate BEFORE expensive operations
- Collect all issues before failing (don't fail on first error)
