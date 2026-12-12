"""Tests of the phpjoern CSV reader (cpg2py._loaders).

test_load_cpg_graph_loads_csv_builds_nodes_and_edges:
    Each CSV column becomes a property of its node or edge.
test_load_cpg_graph_loads_csv_returns_cpg_graph:
    The result is a CpgGraph over a new storage.
test_load_cpg_graph_skips_rows_without_id_node_is_not_added:
    A node row without an identifier adds no node.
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
test_load_cpg_graph_key_column_sets_edge_key:
    A key:int cell sets the edge key and is no property; empty is 0.
test_load_cpg_graph_key_column_not_integer_raises_value_error:
    A key:int cell that is not an integer raises ValueError.
test_load_cpg_graph_key_column_repeated_key_overwrites_properties:
    A second row with the same nonzero key adds no edge and its cells
    replace the properties.
test_load_storage_phpjoern_csv_matches_load_cpg_graph:
    A folder with nodes.csv and rels.csv, detected or named
    "phpjoern-csv", loads as load_cpg_graph loads the pair.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import CpgGraph, GraphFormat, load_cpg_graph, load_storage
from cpg2py._abc import Storage


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _expected(directory: Path) -> Any:
    return json.loads((directory / "expected.json").read_text(encoding="utf-8"))


def _snapshot(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return a copy of every node and edge of a storage with its
    properties, which a later change of the storage leaves as it is."""
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
    return copy.deepcopy((nodes, edges))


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
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    case: str,
) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", case)

    graph = _load(directory)

    assert graph_snapshot(graph.storage) == _expected(directory)


def test_load_cpg_graph_loads_csv_returns_cpg_graph(data_dir: Path) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")

    graph = _load(directory)

    assert isinstance(graph, CpgGraph)
    assert graph.node("1").name == "node1"
    assert graph.edge("1", "2", "PARENT_OF").variable == "x"


@pytest.mark.parametrize(
    "case",
    [
        "short_row",  # row with fewer cells than the header
        "no_id_column",  # neither id:int nor id in the header
    ],
)
def test_load_cpg_graph_skips_rows_without_id_node_is_not_added(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_skips_rows_without_id", case)

    graph = _load(directory)

    assert sorted(graph.storage.nodes()) == _expected(directory)["nodes"]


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
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_warns", case)
    expected = _expected(directory)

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
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_warns", case)
    expected = _expected(directory)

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
    data_dir: Path, tmp_path: Path, missing: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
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
        "no_edge_columns",  # neither header: each part is "None"
        "both_forms",  # plain and :str header per column: plain wins
        "mixed_forms",  # start and type plain, end:str
    ],
)
def test_load_cpg_graph_typed_edge_columns_reads_endpoints(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_typed_edge_columns", case)

    graph = _load(directory)

    assert _edge_ids(graph.storage) == _expected(directory)["edges"]


# load_cpg_graph: edge key column


def _write_pair(tmp_path: Path, nodes: str, edges: str) -> tuple[Path, Path]:
    node_csv, edge_csv = tmp_path / "nodes.csv", tmp_path / "edges.csv"
    node_csv.write_text(nodes, encoding="utf-8")
    edge_csv.write_text(edges, encoding="utf-8")
    return node_csv, edge_csv


def test_load_cpg_graph_key_column_sets_edge_key(tmp_path: Path) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        "start\tend\ttype\tkey:int\n1\t2\tR\t0\n1\t2\tR\t3\n1\t2\tS\t\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert _edge_ids(storage) == [
        ["1", "2", "R", 0],
        ["1", "2", "R", 3],
        ["1", "2", "S", 0],
    ]
    assert storage.edge_properties(("1", "2", "R", 3)) == {
        "start": "1",
        "end": "2",
        "type": "R",
    }


def test_load_cpg_graph_key_column_not_integer_raises_value_error(
    tmp_path: Path,
) -> None:
    pair = _write_pair(
        tmp_path, "id:int\n1\n", "start\tend\ttype\tkey:int\n1\t1\tR\tx\n"
    )

    with pytest.raises(ValueError):
        load_cpg_graph(*pair)


def test_load_cpg_graph_key_column_repeated_key_overwrites_properties(
    tmp_path: Path,
) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        "start\tend\ttype\tkey:int\tvar\n1\t2\tR\t2\ta\n1\t2\tR\t2\tb\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert list(storage.edges()) == [("1", "2", "R", 2)]
    assert storage.edge_property(("1", "2", "R", 2), "var") == "b"


# load_storage: CSV pair


@pytest.mark.parametrize("fmt", [None, "phpjoern-csv", GraphFormat.PHPJOERN_CSV])
def test_load_storage_phpjoern_csv_matches_load_cpg_graph(
    data_dir: Path, tmp_path: Path, fmt: GraphFormat | str | None
) -> None:
    source = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    shutil.copy(source / "nodes.csv", tmp_path / "nodes.csv")
    shutil.copy(source / "edges.csv", tmp_path / "rels.csv")

    loaded = load_storage(tmp_path, fmt)

    assert loaded.node_count() > 0
    assert _snapshot(loaded) == _snapshot(_load(source).storage)
