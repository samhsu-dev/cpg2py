"""Tests of the package logger and its level setting (cpg2py._logger).

test_logger_get_logger_without_name_returns_package_logger:
    Without a name, and with an empty one, the logger is the standard
    logger "cpg2py".
test_logger_get_logger_with_name_returns_child_logger:
    A name gives a child logger of the package logger.
test_logger_get_logger_repeated_call_returns_same_logger:
    Repeated calls give the same logger object.
test_logger_import_attaches_only_a_null_handler_and_no_level:
    In a new interpreter, importing cpg2py leaves the logger "cpg2py"
    at level NOTSET with one NullHandler and the root logger without
    a handler.
test_logger_unconfigured_program_shows_no_warning:
    In a new interpreter without logging configuration a load that
    warns writes nothing to standard error or standard output.
test_logger_set_log_level_sets_logger_level_only:
    set_log_level changes the level of the logger and of no handler.
test_logger_set_log_level_emits_records_up_to_level:
    After set_log_level(INFO) an info and a warning record are
    emitted and a debug record is not.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from cpg2py import get_logger, set_log_level

_IMPORT_STATE = (
    "import logging, cpg2py\n"
    "log = logging.getLogger('cpg2py')\n"
    "print(log.level, [type(h).__name__ for h in log.handlers],"
    " logging.getLogger().handlers)\n"
)

_LOAD = "import sys, cpg2py\ncpg2py.load_cpg_graph(sys.argv[1], sys.argv[2])\n"


def _run(code: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-c", code, *arguments]
    return subprocess.run(command, capture_output=True, text=True, check=True)


@pytest.fixture
def restored_level() -> Iterator[None]:
    """Restore the level of the package logger."""
    package_logger = get_logger()
    level = package_logger.level
    yield
    package_logger.setLevel(level)


@pytest.mark.parametrize(
    "name",
    [
        None,  # no name
        "",  # empty name
    ],
)
def test_logger_get_logger_without_name_returns_package_logger(
    name: str | None,
) -> None:
    assert get_logger(name) is logging.getLogger("cpg2py")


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
    assert child is logging.getLogger(f"cpg2py.{name}")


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


def test_logger_import_attaches_only_a_null_handler_and_no_level() -> None:
    done = _run(_IMPORT_STATE)

    assert done.stdout == "0 ['NullHandler'] []\n"
    assert done.stderr == ""


def test_logger_unconfigured_program_shows_no_warning(data_dir: Path) -> None:
    directory = data_dir / "load_cpg_graph_warns" / "duplicate_node"

    done = _run(_LOAD, str(directory / "nodes.csv"), str(directory / "edges.csv"))

    assert (done.stdout, done.stderr) == ("", "")


@pytest.mark.parametrize(
    "level",
    [
        logging.DEBUG,  # lowest named level
        logging.INFO,  # between debug and warning
        logging.ERROR,  # above warning
    ],
)
def test_logger_set_log_level_sets_logger_level_only(
    restored_level: None, level: int
) -> None:
    set_log_level(level)

    package_logger = get_logger()
    assert package_logger.level == level
    assert [h.level for h in package_logger.handlers] == [logging.NOTSET]


def test_logger_set_log_level_emits_records_up_to_level(
    restored_level: None, caplog: pytest.LogCaptureFixture
) -> None:
    logger = get_logger("mod")

    set_log_level(logging.INFO)
    logger.debug("below")
    logger.info("at")
    logger.warning("above")

    assert [r.getMessage() for r in caplog.records] == ["at", "above"]
