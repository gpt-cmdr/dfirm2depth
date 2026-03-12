# Static Class Pattern

All processing modules in dfirm2depth use static classes:

- Every class uses `@staticmethod` methods - no instantiation
- Every public method gets `@log_call` decorator
- Accept `str | Path`, convert to `Path` at method entry
- No class-level state; all state flows through parameters

```python
class MyProcessor:
    @staticmethod
    @log_call
    def process(input_path: str | Path, output_path: str | Path) -> Path:
        input_path = Path(input_path)
        output_path = Path(output_path)
        # ... implementation
        return output_path
```

Classes following this pattern:
- NfhlIngest, DemAcquire, FloodZones, CrossSections
- Interpolate, DepthGrid, Infill, Mosaic
- Pipeline, QualityAssurance, StacCatalog, NfhlRest
