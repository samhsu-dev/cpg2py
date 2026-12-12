"""Tests of the warnings of the phpjoern CSV reader
(cpg2py._phpjoern_csv), through load_cpg_graph.

test_load_cpg_graph_warns_logs_one_record_for_the_file:
    A repeated node row, a repeated edge row and a source or target
    without a node row each give one WARNING record that names the
    file, the count and the first case.
test_load_cpg_graph_warns_logger_above_warning_shows_nothing:
    With the cpg2py logger at ERROR the same graph loads and no record
    is emitted.
test_load_cpg_graph_many_such_rows_log_one_record_per_file:
    Three repeated node rows, two repeated edge rows and two created
    nodes give one record for the node file and one for the edge file.
test_load_cpg_graph_without_such_rows_logs_nothing:
    A pair without such rows logs no record at level DEBUG.
test_load_cpg_graph_refused_file_logs_nothing:
    An edge file with a short row after a repeated edge row raises
    FormatError and logs no record for that file.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py import CpgGraph, FormatError, load_cpg_graph

_CaseDir = Callable[..., Path]
_ExpectedJson = Callable[[Path], Any]
_LoadPair = Callable[[Path], CpgGraph]

_CASES = [
    "duplicate_node",  # node identifier repeated
    "duplicate_edge",  # edge row repeated
    "missing_start_node",  # edge start has no node row
    "missing_end_node",  # edge end has no node row
]


def _write(path: Path, rows: list[list[str]]) -> None:
    path.write_text("".join("\t".join(row) + "\n" for row in rows), "utf-8")


@pytest.mark.parametrize("case", _CASES)
def test_load_cpg_graph_warns_logs_one_record_for_the_file(
    data_dir: Path,
    case_dir: _CaseDir,
    expected_json: _ExpectedJson,
    caplog: pytest.LogCaptureFixture,
    load_csv_pair: _LoadPair,
    case: str,
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_warns", case)
    expected = expected_json(directory)

    with caplog.at_level(logging.DEBUG, logger="cpg2py"):
        graph = load_csv_pair(directory)

    assert sorted(graph.storage.nodes()) == expected["nodes"]
    assert [list(eid) for eid in graph.storage.edges()] == expected["edges"]
    assert [(r.name, r.levelno, r.getMessage()) for r in caplog.records] == [
        ("cpg2py", logging.WARNING, f"{directory / name}: {text}")
        for name, text in expected["warnings"]
    ]


@pytest.mark.parametrize("case", _CASES)
def test_load_cpg_graph_warns_logger_above_warning_shows_nothing(
    data_dir: Path,
    case_dir: _CaseDir,
    expected_json: _ExpectedJson,
    caplog: pytest.LogCaptureFixture,
    load_csv_pair: _LoadPair,
    case: str,
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_warns", case)
    expected = expected_json(directory)

    with caplog.at_level(logging.ERROR, logger="cpg2py"):
        graph = load_csv_pair(directory)

    assert caplog.records == []
    assert sorted(graph.storage.nodes()) == expected["nodes"]


def test_load_cpg_graph_many_such_rows_log_one_record_per_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    nodes, edges = tmp_path / "n.csv", tmp_path / "e.csv"
    _write(nodes, [["id:int"], ["1"], ["2"], ["2"], ["1"], ["1"]])
    _write(
        edges,
        [["start", "end", "type"]]
        + [["1", "2", "T"]] * 3
        + [["8", "2", "T"], ["1", "9", "T"]],
    )

    with caplog.at_level(logging.DEBUG, logger="cpg2py"):
        load_cpg_graph(nodes, edges)

    assert [r.getMessage() for r in caplog.records] == [
        f"{nodes}: rows that repeat a node identifier: 3 (first: '2')",
        f"{edges}: rows that repeat an edge: 2 (first: ('1', '2', 'T', 0)); "
        "nodes created for a source or target without a node row: 2 "
        "(first: '8')",
    ]


def test_load_cpg_graph_without_such_rows_logs_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    nodes, edges = tmp_path / "n.csv", tmp_path / "e.csv"
    _write(nodes, [["id:int"], ["1"], ["2"]])
    _write(edges, [["start", "end", "type"], ["1", "2", "T"], ["1", "2", "U"]])

    with caplog.at_level(logging.DEBUG, logger="cpg2py"):
        load_cpg_graph(nodes, edges)

    assert caplog.records == []


def test_load_cpg_graph_refused_file_logs_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    nodes, edges = tmp_path / "n.csv", tmp_path / "e.csv"
    _write(nodes, [["id:int"], ["1"], ["2"]])
    _write(edges, [["start", "end", "type"]] + [["1", "2", "T"]] * 2 + [["1"]])

    at_debug = caplog.at_level(logging.DEBUG, logger="cpg2py")
    with at_debug, pytest.raises(FormatError) as excinfo:
        load_cpg_graph(nodes, edges)

    assert excinfo.value.path == str(edges)
    assert caplog.records == []
