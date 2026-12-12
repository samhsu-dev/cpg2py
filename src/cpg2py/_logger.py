"""Logger of the cpg2py package and its level setting."""

from __future__ import annotations

import logging

_NAME = "cpg2py"  # the package name, as logging names a package logger

# The only handler the package attaches: it writes nothing, so the
# caller's logging configuration decides what is shown.
logging.getLogger(_NAME).addHandler(logging.NullHandler())


def get_logger(name: str | None = None) -> logging.Logger:
    """Return the logger "cpg2py" or one of its child loggers.

    The package sets no level and no formatter on it.

    Args:
        name: The name of a child logger, or None for the logger
            "cpg2py" itself.

    Returns:
        The logger "cpg2py" when name is None or empty, else its child
        logger "cpg2py.<name>".
    """
    return logging.getLogger(f"{_NAME}.{name}" if name else _NAME)


def set_log_level(level: int) -> None:
    """Set the level of the logger "cpg2py"; no handler is changed.

    Args:
        level: A logging level, such as logging.DEBUG.
    """
    get_logger().setLevel(level)
