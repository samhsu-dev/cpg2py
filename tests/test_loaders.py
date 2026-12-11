"""Tests of the graph loaders (cpg2py._loaders).

test_storage_from_json_populates_storage_from_path_or_str:
    storage_from_json accepts a Path or a str and loads the graph.
test_storage_from_json_missing_file_raises_os_error:
    An absent file raises OSError.
test_cpg_graph_loads_csv_builds_nodes_and_edges:
    Each CSV column becomes a property of its node or edge.
test_cpg_graph_loads_csv_returns_cpg_graph:
    The result is a CpgGraph over a new storage.
test_cpg_graph_skips_rows_without_id_node_is_not_added:
    A node row without an identifier adds no node.
test_cpg_graph_warns_when_verbose_logs_each_anomaly:
    verbose=True logs a warning per duplicate or missing node.
test_cpg_graph_warns_when_quiet_logs_nothing:
    verbose=False builds the same graph and logs nothing.
test_cpg_graph_missing_file_raises_os_error:
    An absent node file or edge file raises OSError.
test_cpg_graph_typed_edge_columns_reads_endpoints:
    start, end and type name the edge, each by its plain header or
    else by its :str header; with both, the plain header wins.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import CpgGraph, cpg_graph, storage_from_json
from cpg2py._abc import Storage


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _expected(directory: Path) -> Any:
    return json.loads((directory / "expected.json").read_text(encoding="utf-8"))


def _load(directory: Path, verbose: bool = False) -> CpgGraph:
    return cpg_graph(directory / "nodes.csv", directory / "edges.csv", verbose=verbose)


def _edge_ids(target: Storage) -> list[list[str | int]]:
    return [list(eid) for eid in sorted(target.get_edges())]


# storage_from_json


@pytest.mark.parametrize(
    "as_type",
    [
        Path,  # path object
        str,  # path text
    ],
)
def test_storage_from_json_populates_storage_from_path_or_str(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    as_type: Callable[[Path], Any],
) -> None:
    directory = _case(data_dir, "storage_from_json_populates")

    loaded = storage_from_json(as_type(directory / "graph.json"))

    assert isinstance(loaded, Storage)
    assert graph_snapshot(loaded) == _expected(directory)["graph"]


def test_storage_from_json_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        storage_from_json(tmp_path / "absent.json")


# cpg_graph: loading


@pytest.mark.parametrize(
    "case",
    [
        "basic_columns",  # id:int column, typed rows
        "id_column_without_type",  # plain id column
        "parallel_edges",  # two edge types between one pair
        "header_only",  # no data row in either file
        "duplicate_rows_overwrite",  # repeated node and edge rows
        "endpoints_without_node_rows",  # edge ends missing from nodes
        "both_id_columns",  # id:int wins over id
    ],
)
def test_cpg_graph_loads_csv_builds_nodes_and_edges(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    case: str,
) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", case)

    graph = _load(directory)

    assert graph_snapshot(graph.storage) == _expected(directory)


def test_cpg_graph_loads_csv_returns_cpg_graph(data_dir: Path) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", "basic_columns")

    graph = _load(directory)

    assert isinstance(graph, CpgGraph)
    assert graph.node("1").name == "node1"
    assert graph.edge("1", "2", "PARENT_OF").var == "x"


@pytest.mark.parametrize(
    "case",
    [
        "short_row",  # row with fewer cells than the header
        "no_id_column",  # neither id:int nor id in the header
    ],
)
def test_cpg_graph_skips_rows_without_id_node_is_not_added(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_skips_rows_without_id", case)

    graph = _load(directory)

    assert sorted(graph.storage.get_nodes()) == _expected(directory)["nodes"]


# cpg_graph: warnings


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_cpg_graph_warns_when_verbose_logs_each_anomaly(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_warns_when_verbose", case)
    expected = _expected(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory, verbose=True)

    assert sorted(graph.storage.get_nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]
    assert [r.levelno for r in caplog.records] == [logging.WARNING] * len(
        expected["warning_mentions"]
    )
    for record, mentions in zip(caplog.records, expected["warning_mentions"]):
        assert all(text in record.getMessage() for text in mentions)


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_cpg_graph_warns_when_quiet_logs_nothing(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_warns_when_verbose", case)
    expected = _expected(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory)

    assert caplog.records == []
    assert sorted(graph.storage.get_nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]


# cpg_graph: errors


@pytest.mark.parametrize(
    "missing",
    [
        "nodes.csv",  # node file absent
        "edges.csv",  # edge file absent
    ],
)
def test_cpg_graph_missing_file_raises_os_error(
    data_dir: Path, tmp_path: Path, missing: str
) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", "basic_columns")
    files = {"nodes.csv": directory / "nodes.csv", "edges.csv": directory / "edges.csv"}
    files[missing] = tmp_path / "absent.csv"

    with pytest.raises(OSError):
        cpg_graph(files["nodes.csv"], files["edges.csv"])


# cpg_graph: edge columns


@pytest.mark.parametrize(
    "case",
    [
        "plain_headers",  # start, end, type
        "str_headers",  # start:str, end:str, type:str
        "no_edge_columns",  # neither header: each part is "None"
        "both_forms",  # plain and :str header per column: plain wins
        "mixed_forms",  # start and type plain, end:str
    ],
)
def test_cpg_graph_typed_edge_columns_reads_endpoints(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_typed_edge_columns", case)

    graph = _load(directory)

    assert _edge_ids(graph.storage) == _expected(directory)["edges"]
