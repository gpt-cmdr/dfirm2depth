# Run Pipeline Skill

Run the dfirm2depth pipeline from a YAML config file.

## Usage
```
/run-pipeline <config.yaml>
```

## Steps
1. Read and validate the YAML config
2. Check that required input files exist
3. Run `Pipeline.run(config)`
4. Report results and any warnings

## Example
```bash
uv run dfirm2depth run config.yaml --verbose
```
