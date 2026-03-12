# Decorators

## @log_call
Applied to every public static method. Logs function entry/exit with timing.

```python
from dfirm2depth.logging_config import log_call

class MyClass:
    @staticmethod
    @log_call
    def my_method(arg):
        ...
```

## @validate_paths
Optional decorator for methods that accept file paths. Converts strings to Path and validates existence.

```python
from dfirm2depth.decorators import validate_paths

@validate_paths("dem_path", "output_path")
def process(dem_path=None, output_path=None):
    ...
```
