"""Tests of the JSON file reader (cpg2py._json_file), through
load_storage.

Test index:

test_load_storage_json_valid_file_gives_graph:
    Each valid file becomes a storage with the documented graph.
test_load_storage_json_endpoint_without_node_creates_node:
    An edge endpoint with no node entry becomes a node.
test_load_storage_json_edge_key_kept:
    An edge object with "key" keeps that edge key; without it, key 0.
test_load_storage_json_incoming_orders_named_edges_first:
    The edges "incoming" names come first in pair order; the k-th
    pair of a source and type names the k-th such edge.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py import Storage, load_storage

Snapshot = Callable[[Storage], "dict[str, Any]"]


def _read_json_case(data_dir: Path, behaviour: str) -> Any:
    expected = data_dir / behaviour / "expected.json"
    return json.loads(expected.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# load_storage on a JSON file


@pytest.mark.parametrize(
    "case",
    [
        "empty_graph",  # no node and no edge
        "edge_without_props",  # "props" key omitted
        "node_and_edge_props",  # properties of both kinds
        "parallel_typed_edges",  # two types between one node pair
        "integer_edge_endpoints",  # JSON numbers as endpoints
    ],
)
def test_load_storage_json_valid_file_gives_graph(
    graph_snapshot: Snapshot, data_dir: Path, case: str
) -> None:
    behaviour = "load_storage_json_accepts"
    expected = _read_json_case(data_dir, behaviour)[case]

    loaded = load_storage(data_dir / behaviour / f"{case}.json")

    assert graph_snapshot(loaded) == expected


def test_load_storage_json_endpoint_without_node_creates_node(
    graph_snapshot: Snapshot, data_dir: Path
) -> None:
    behaviour = "load_storage_json_edge_endpoints"
    case = "endpoints_not_in_nodes"
    expected = _read_json_case(data_dir, behaviour)[case]

    loaded = load_storage(data_dir / behaviour / f"{case}.json")

    snapshot = graph_snapshot(loaded)
    assert snapshot["nodes"] == expected["nodes"]
    assert [
        [e["from"], e["to"], e["type"], e["key"]] for e in snapshot["edges"]
    ] == expected["edges"]
    assert list(loaded.out_edges("8")) == [("8", "9", "T", 0)]
    assert list(loaded.in_edges("9")) == [("1", "9", "T", 0), ("8", "9", "T", 0)]


def test_load_storage_json_edge_key_kept(tmp_path: Path) -> None:
    path = _write_json(
        tmp_path / "graph.json",
        {
            "nodes": {"1": {}, "2": {}},
            "edges": [
                {"from": "1", "to": "2", "type": "T", "key": 3},
                {"from": "1", "to": "2", "type": "T"},
            ],
        },
    )

    loaded = load_storage(path)

    assert list(loaded.edges()) == [("1", "2", "T", 3), ("1", "2", "T", 0)]


def test_load_storage_json_incoming_orders_named_edges_first(
    tmp_path: Path,
) -> None:
    edges = [
        {"from": "1", "to": "4", "type": "T", "key": 0},
        {"from": "1", "to": "4", "type": "T", "key": 1},
        {"from": "2", "to": "4", "type": "T"},
        {"from": "3", "to": "4", "type": "U"},
    ]
    document = {
        "nodes": {"1": {}, "2": {}, "3": {}, "4": {}},
        "edges": edges,
        "incoming": {"4": [["U", "3"], ["T", "1"], ["T", "2"]]},
    }
    path = _write_json(tmp_path / "graph.json", document)

    loaded = load_storage(path)

    found = [(e[0], e[2], e[3]) for e in loaded.in_edges("4")]
    assert found == [("3", "U", 0), ("1", "T", 0), ("2", "T", 0), ("1", "T", 1)]
    assert all(e[1] == "4" for e in loaded.in_edges("4"))
