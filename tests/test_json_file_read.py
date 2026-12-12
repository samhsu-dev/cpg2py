"""Tests of the JSON file reader (cpg2py._json_file), through
load_storage.

Test index:

test_load_storage_json_valid_file_gives_graph:
    Each valid file becomes a storage with the documented graph.
test_load_storage_json_endpoint_without_node_creates_node:
    An edge endpoint with no node entry becomes a node.
test_load_storage_json_invalid_file_raises:
    Each invalid file raises its documented exception.
test_load_storage_json_empty_file_raises_json_decode_error:
    A file of no bytes read as JSON raises json.JSONDecodeError.
test_load_storage_json_edge_key_kept:
    An edge object with "key" keeps that edge key; without it, key 0.
test_load_storage_json_incoming_orders_named_edges_first:
    The edges "incoming" names come first in pair order; the k-th
    pair of a source and type names the k-th such edge.
test_load_storage_json_incoming_bad_pair_raises:
    A pair naming an unknown node raises KeyError, and one naming more
    edges than the file holds raises ValueError.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import Storage, load_storage

Snapshot = Callable[[Storage], "dict[str, Any]"]

# The exception classes that expected.json names.
_ERRORS: dict[str, type[Exception]] = {
    "JSONDecodeError": json.JSONDecodeError,
    "ValueError": ValueError,
    "KeyError": KeyError,
}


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


@pytest.mark.parametrize(
    "case",
    [
        "only_edges",  # "nodes" key missing
        "only_nodes",  # "edges" key missing
        "empty_object",  # both keys missing
        "malformed_json",  # text is not JSON
        "edge_without_from",  # edge object lacks "from"
        "edge_without_to",  # edge object lacks "to"
        "edge_without_type",  # edge object lacks "type"
        "duplicate_edge",  # one edge identifier named twice
    ],
)
def test_load_storage_json_invalid_file_raises(data_dir: Path, case: str) -> None:
    behaviour = "load_storage_json_rejects"
    expected = _read_json_case(data_dir, behaviour)[case]
    error_type = _ERRORS[expected["error"]]

    with pytest.raises(error_type, match=expected["match"]):
        load_storage(data_dir / behaviour / f"{case}.json", "json")


def test_load_storage_json_empty_file_raises_json_decode_error(
    tmp_path: Path,
) -> None:
    path = tmp_path / "graph.json"
    path.write_bytes(b"")

    with pytest.raises(json.JSONDecodeError) as excinfo:
        load_storage(path, "json")

    assert (excinfo.value.doc, excinfo.value.pos) == ("", 0)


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
    path = _write_json(
        tmp_path / "graph.json",
        {
            "nodes": {"1": {}, "2": {}, "3": {}, "4": {}},
            "edges": [
                {"from": "1", "to": "4", "type": "T", "key": 0},
                {"from": "1", "to": "4", "type": "T", "key": 1},
                {"from": "2", "to": "4", "type": "T"},
                {"from": "3", "to": "4", "type": "U"},
            ],
            "incoming": {"4": [["U", "3"], ["T", "1"], ["T", "2"]]},
        },
    )

    loaded = load_storage(path)

    assert list(loaded.in_edges("4")) == [
        ("3", "4", "U", 0),
        ("1", "4", "T", 0),
        ("2", "4", "T", 0),
        ("1", "4", "T", 1),
    ]


@pytest.mark.parametrize(
    ("pairs", "error"),
    [
        ({"9": [["T", "1"]]}, KeyError),  # unknown target
        ({"2": [["T", "9"]]}, KeyError),  # unknown source
        ({"2": [["T", "1"], ["T", "1"]]}, ValueError),  # one edge, named twice
        ({"2": [["U", "1"]]}, ValueError),  # no edge of that type
    ],
)
def test_load_storage_json_incoming_bad_pair_raises(
    tmp_path: Path, pairs: dict[str, Any], error: type[Exception]
) -> None:
    path = _write_json(
        tmp_path / "graph.json",
        {
            "nodes": {"1": {}, "2": {}},
            "edges": [{"from": "1", "to": "2", "type": "T"}],
            "incoming": pairs,
        },
    )

    with pytest.raises(error):
        load_storage(path)
