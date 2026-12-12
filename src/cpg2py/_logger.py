"""Logger of the cpg2py package and its level setting."""

from __future__ import annotations

import logging
import sys

_logger: logging.Logger | None = None


def get_logger(name: str | None = None) -> logging.Logger:
    """Return the logger "cpg2py" or one of its child loggers.

    The first call sets the logger "cpg2py" to level WARNING and gives
    it one handler that writes to standard error.

    Args:
        name: The name of a child logger, or None for the logger
            "cpg2py" itself.

    Returns:
        The logger "cpg2py" when name is None or empty, else its child
        logger "cpg2py.<name>".
    """
    global _logger

    if _logger is None:
        _logger = logging.getLogger("cpg2py")
        _logger.setLevel(logging.WARNING)

        if not _logger.handlers:
            handler = logging.StreamHandler(sys.stderr)
            handler.setLevel(logging.WARNING)

            formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            handler.setFormatter(formatter)
            _logger.addHandler(handler)

    if name:
        return _logger.getChild(name)
    return _logger


def set_log_level(level: int) -> None:
    """Set the level of the logger "cpg2py" and of its handlers.

    Args:
        level: A logging level, such as logging.DEBUG.
    """
    logger = get_logger()
    logger.setLevel(level)
    for handler in logger.handlers:
        handler.setLevel(level)
