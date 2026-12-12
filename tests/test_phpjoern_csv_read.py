"""Tests of the phpjoern CSV reader (cpg2py._phpjoern_csv), through
load_cpg_graph and load_storage.

test_load_cpg_graph_loads_csv_builds_nodes_and_edges:
    Each CSV column becomes a property of its node or edge.
test_load_cpg_graph_loads_csv_returns_cpg_graph:
    The result is a CpgGraph over a new storage.
test_load_cpg_graph_warns_logs_each_anomaly:
    Each duplicate node, duplicate edge and created edge endpoint logs
    one warning to the cpg2py logger.
test_load_cpg_graph_warns_logger_above_warning_shows_nothing:
    With the cpg2py logger at ERROR the same graph loads and no record
    is emitted.
test_load_cpg_graph_missing_file_raises_os_error:
    An absent node file or edge file raises OSError.
test_load_cpg_graph_typed_edge_columns_reads_endpoints:
    start, end and type name the edge, each by its plain header or
    else by its :str header; with both, the plain header wins.
test_load_cpg_graph_typed_edge_columns_relations_follow_the_edge:
    children follows the PARENT_OF edge of each such file, the one
    whose type comes from type:str included.
test_load_storage_phpjoern_csv_matches_load_cpg_graph:
    A folder with nodes.csv and rels.csv, detected or named
    "phpjoern-csv", loads as load_cpg_graph loads the pair.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import CpgGraph, GraphFormat, load_cpg_graph, load_storage
from cpg2py._abc import Storage

_CaseDir = Callable[..., Path]
_ExpectedJson = Callable[[Path], Any]


def _load(directory: Path) -> CpgGraph:
    return load_cpg_graph(directory / "nodes.csv", directory / "edges.csv")


def _edge_ids(storage: Storage) -> list[list[str | int]]:
    return [list(eid) for eid in sorted(storage.edges())]


# load_cpg_graph: loading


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
def test_load_cpg_graph_loads_csv_builds_nodes_and_edges(
    data_dir: Path,
    case_dir: _CaseDir,
    expected_json: _ExpectedJson,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    case: str,
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_loads_csv", case)

    graph = _load(directory)

    assert graph_snapshot(graph.storage) == expected_json(directory)


def test_load_cpg_graph_loads_csv_returns_cpg_graph(
    data_dir: Path, case_dir: _CaseDir
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_loads_csv", "basic_columns")

    graph = _load(directory)

    assert isinstance(graph, CpgGraph)
    assert graph.node("1").name == "node1"
    assert graph.edge("1", "2", "PARENT_OF").variable == "x"


# load_cpg_graph: warnings


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_load_cpg_graph_warns_logs_each_anomaly(
    data_dir: Path,
    case_dir: _CaseDir,
    expected_json: _ExpectedJson,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_warns", case)
    expected = expected_json(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory)

    assert sorted(graph.storage.nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]
    assert [r.levelno for r in caplog.records] == [logging.WARNING] * len(
        expected["warning_mentions"]
    )
    for record, mentions in zip(caplog.records, expected["warning_mentions"]):
        assert record.name == "cpg2py"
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
def test_load_cpg_graph_warns_logger_above_warning_shows_nothing(
    data_dir: Path,
    case_dir: _CaseDir,
    expected_json: _ExpectedJson,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_warns", case)
    expected = expected_json(directory)

    with caplog.at_level(logging.ERROR, logger="cpg2py"):
        graph = _load(directory)

    assert caplog.records == []
    assert sorted(graph.storage.nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]


# load_cpg_graph: errors


@pytest.mark.parametrize(
    "missing",
    [
        "nodes.csv",  # node file absent
        "edges.csv",  # edge file absent
    ],
)
def test_load_cpg_graph_missing_file_raises_os_error(
    data_dir: Path, tmp_path: Path, case_dir: _CaseDir, missing: str
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    files = {"nodes.csv": directory / "nodes.csv", "edges.csv": directory / "edges.csv"}
    files[missing] = tmp_path / "absent.csv"

    with pytest.raises(OSError):
        load_cpg_graph(files["nodes.csv"], files["edges.csv"])


# load_cpg_graph: edge columns


@pytest.mark.parametrize(
    "case",
    [
        "plain_headers",  # start, end, type
        "str_headers",  # start:str, end:str, type:str
        "both_forms",  # plain and :str header per column: plain wins
        "mixed_forms",  # start and type plain, end:str
    ],
)
def test_load_cpg_graph_typed_edge_columns_reads_endpoints(
    data_dir: Path, case_dir: _CaseDir, expected_json: _ExpectedJson, case: str
) -> None:
    directory = case_dir(data_dir, "load_cpg_graph_typed_edge_columns", case)

    graph = _load(directory)

    assert _edge_ids(graph.storage) == expected_json(directory)["edges"]


@pytest.mark.parametrize(
    "case",
    [
        "plain_headers",  # type column: the edge also has the property
        "str_headers",  # type:str column only: no "type" property
    ],
)
def test_load_cpg_graph_typed_edge_columns_relations_follow_the_edge(
    data_dir: Path, case_dir: _CaseDir, case: str
) -> None:
    graph = _load(case_dir(data_dir, "load_cpg_graph_typed_edge_columns", case))

    children = [node.node_id for node in graph.children(graph.node("1"))]

    assert children == ["2"]
    assert [node.node_id for node in graph.parents(graph.node("2"))] == ["1"]


# load_storage: CSV pair


@pytest.mark.parametrize("fmt", [None, "phpjoern-csv", GraphFormat.PHPJOERN_CSV])
def test_load_storage_phpjoern_csv_matches_load_cpg_graph(
    data_dir: Path,
    tmp_path: Path,
    case_dir: _CaseDir,
    storage_copy: Callable[[Storage], Any],
    fmt: GraphFormat | str | None,
) -> None:
    source = case_dir(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    shutil.copy(source / "nodes.csv", tmp_path / "nodes.csv")
    shutil.copy(source / "edges.csv", tmp_path / "rels.csv")

    loaded = load_storage(tmp_path, fmt)

    assert loaded.node_count() > 0
    assert storage_copy(loaded) == storage_copy(_load(source).storage)
