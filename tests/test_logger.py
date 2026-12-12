"""Tests of the package logger and its level setting (cpg2py._logger).

test_logger_get_logger_without_name_returns_package_logger:
    Without a name the logger is called "cpg2py".
test_logger_get_logger_with_name_returns_child_logger:
    A name gives a child logger of the package logger.
test_logger_get_logger_repeated_call_returns_same_logger:
    Repeated calls give the same logger object.
test_logger_get_logger_default_level_is_warning:
    The package logger starts at WARNING level.
test_logger_get_logger_writes_to_standard_error:
    The package logger has one handler that writes to stderr.
test_logger_set_log_level_sets_logger_and_handlers:
    set_log_level changes the logger and every handler level.
test_logger_set_log_level_emits_records_up_to_level:
    After set_log_level(INFO) an info and a warning record are
    emitted and a debug record is not.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator

import pytest

from cpg2py._logger import get_logger, set_log_level


@pytest.fixture
def restored_level() -> Iterator[None]:
    """Restore the level of the package logger and its handlers."""
    package_logger = get_logger()
    level = package_logger.level
    handler_levels = [(h, h.level) for h in package_logger.handlers]
    yield
    package_logger.setLevel(level)
    for handler, handler_level in handler_levels:
        handler.setLevel(handler_level)


def test_logger_get_logger_without_name_returns_package_logger() -> None:
    assert get_logger().name == "cpg2py"


@pytest.mark.parametrize(
    "name",
    [
        "mod",  # plain name
        "pkg.mod",  # dotted name
    ],
)
def test_logger_get_logger_with_name_returns_child_logger(name: str) -> None:
    child = get_logger(name)

    assert child.name == f"cpg2py.{name}"
    assert child.parent is get_logger()


@pytest.mark.parametrize(
    "name",
    [
        None,  # package logger
        "mod",  # child logger
    ],
)
def test_logger_get_logger_repeated_call_returns_same_logger(
    name: str | None,
) -> None:
    assert get_logger(name) is get_logger(name)


def test_logger_get_logger_default_level_is_warning() -> None:
    assert get_logger().level == logging.WARNING


def test_logger_get_logger_writes_to_standard_error() -> None:
    handlers = get_logger().handlers

    assert len(handlers) == 1
    assert isinstance(handlers[0], logging.StreamHandler)
    assert handlers[0].stream is sys.stderr


@pytest.mark.parametrize(
    "level",
    [
        logging.DEBUG,  # lowest named level
        logging.INFO,  # between debug and warning
        logging.ERROR,  # above warning
    ],
)
def test_logger_set_log_level_sets_logger_and_handlers(
    restored_level: None, level: int
) -> None:
    set_log_level(level)

    package_logger = get_logger()
    assert package_logger.level == level
    assert [h.level for h in package_logger.handlers] == [level]


def test_logger_set_log_level_emits_records_up_to_level(
    restored_level: None, caplog: pytest.LogCaptureFixture
) -> None:
    logger = get_logger("mod")

    set_log_level(logging.INFO)
    logger.debug("below")
    logger.info("at")
    logger.warning("above")

    assert [r.getMessage() for r in caplog.records] == ["at", "above"]
