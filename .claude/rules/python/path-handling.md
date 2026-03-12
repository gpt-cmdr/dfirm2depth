# Path Handling

- Accept `str | Path` for all path parameters
- Convert to `Path` at method entry: `path = Path(path)`
- Use `pathlib.Path` everywhere internally
- Create parent directories with `path.parent.mkdir(parents=True, exist_ok=True)`
- Return `Path` objects from methods that produce files
