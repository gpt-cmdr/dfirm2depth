"""Decorators for dfirm2depth."""

from functools import wraps
from pathlib import Path
import logging


def validate_paths(*path_args: str):
    """Decorator to convert string path arguments to Path objects and validate existence.

    Args:
        *path_args: Names of keyword arguments that should be converted to Path.
            If the argument value is None, it is left as None.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            for arg_name in path_args:
                if arg_name in kwargs and kwargs[arg_name] is not None:
                    p = Path(kwargs[arg_name])
                    if not p.exists():
                        raise FileNotFoundError(f"{arg_name}: path does not exist: {p}")
                    kwargs[arg_name] = p
                    logger.debug(f"Validated path {arg_name}: {p}")
            return func(*args, **kwargs)

        return wrapper

    return decorator
