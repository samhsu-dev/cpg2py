"""Tests for the JSON file of a storage: save_json and load_storage.

Test index:

test_save_json_writes_documented_layout:
    The file holds "nodes" and "edges" with from, to, type, key, props.
test_save_json_non_ascii_value_written_unescaped:
    Non-ASCII text is written as is with two-space indentation.
test_save_json_unserializable_value_raises_type_error:
    A property value that JSON cannot encode raises TypeError.
test_save_json_unwritable_path_raises_os_error:
    A path in a missing directory raises OSError.
test_save_json_base_layer_writes_merged_state:
    save_json writes the merged state of both layers with keys.
test_save_json_writes_incoming_only_where_order_differs:
    "incoming" lists the nodes whose incoming order the file would
    not give back without it, and is absent when no node needs it.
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
test_save_json_then_load_storage_restores_graph:
    A saved graph loads back equal.
test_save_json_then_load_storage_empty_storage_stays_empty:
    An empty storage loads back with no node and no edge.
test_save_json_then_load_storage_keeps_property_value:
    A node and an edge property value loads back equal, with its type.
test_save_json_then_load_storage_keeps_flatgraph_sample:
    The flatgraph sample, saved as JSON, loads back with the same
    nodes, edges, edge keys and properties in the same order.
test_save_json_then_load_storage_keeps_incoming_order:
    After changes in both layers, every node gets its incoming order
    and every edge its key and properties back.
test_save_json_value_holding_itself_raises_type_error:
    Disabled reproduction: a list value that holds itself raises
    TypeError.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import Storage, load_storage, save_json
from cpg2py._abc.base import GraphBuilder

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


def _reordered() -> Storage:
    """Base nodes 1, 2, 3 with edges into 3 from 1 (A), 1 (A), 2 (B),
    whose incoming order at 3 is 2, 1, 1."""
    builder = GraphBuilder()
    for nid in ("1", "2", "3"):
        builder.add_node(nid, {})
    builder.add_edge("1", "3", "A", {"w": 1})
    builder.add_edge("1", "3", "A", {"w": 2})
    builder.add_edge("2", "3", "B", {})
    builder.add_edge("1", "2", "A", {})
    builder.add_in_edges("3", "B", ["2"])
    builder.add_in_edges("3", "A", ["1", "1"])
    return Storage(builder.freeze())


# save_json


def test_save_json_writes_documented_layout(storage: Storage, tmp_path: Path) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.set_node_property("1", "name", "a")
    storage.add_edge("1", "2", "CONNECTS")
    storage.set_edge_property(("1", "2", "CONNECTS"), "w", 1)
    path = tmp_path / "graph.json"

    save_json(storage, path)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "nodes": {"1": {"name": "a"}, "2": {}},
        "edges": [
            {
                "from": "1",
                "to": "2",
                "type": "CONNECTS",
                "key": 0,
                "props": {"w": 1},
            }
        ],
    }


def test_save_json_non_ascii_value_written_unescaped(
    storage: Storage, tmp_path: Path
) -> None:
    storage.add_node("1")
    storage.set_node_property("1", "name", "café")
    path = tmp_path / "graph.json"

    save_json(storage, str(path))

    text = path.read_text(encoding="utf-8")
    assert "café" in text
    assert text.startswith('{\n  "nodes": {\n    "1": {\n      "name"')


def test_save_json_unserializable_value_raises_type_error(
    storage: Storage, tmp_path: Path
) -> None:
    storage.add_node("1")
    storage.set_node_property("1", "k", object())

    with pytest.raises(TypeError):
        save_json(storage, tmp_path / "graph.json")


def test_save_json_unwritable_path_raises_os_error(
    storage: Storage, tmp_path: Path
) -> None:
    with pytest.raises(OSError):
        save_json(storage, tmp_path / "missing_dir" / "graph.json")


def test_save_json_base_layer_writes_merged_state(
    based_storage: Storage, tmp_path: Path
) -> None:
    based_storage.remove_node("3")
    based_storage.set_node_property("2", "name", "c")
    path = tmp_path / "graph.json"

    save_json(based_storage, path)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "nodes": {"1": {"name": "a"}, "2": {"name": "c"}},
        "edges": [
            {"from": "1", "to": "2", "type": "A", "key": 0, "props": {"w": 1}},
            {"from": "1", "to": "2", "type": "A", "key": 1, "props": {"w": 2}},
        ],
    }


def test_save_json_writes_incoming_only_where_order_differs(
    based_storage: Storage, tmp_path: Path
) -> None:
    plain, reordered = tmp_path / "plain.json", tmp_path / "reordered.json"
    save_json(based_storage, plain)
    save_json(_reordered(), reordered)

    assert "incoming" not in json.loads(plain.read_text(encoding="utf-8"))
    assert json.loads(reordered.read_text(encoding="utf-8"))["incoming"] == {
        "3": [["B", "2"], ["A", "1"], ["A", "1"]]
    }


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

    with pytest.raises(json.JSONDecodeError):
        load_storage(path, "json")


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


# save_json, then load_storage


def test_save_json_then_load_storage_restores_graph(
    storage_with_single_edge: Storage,
    graph_snapshot: Snapshot,
    tmp_path: Path,
) -> None:
    storage_with_single_edge.set_node_property("1", "name", "a")
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "w", 1)
    path = tmp_path / "graph.json"
    expected = {
        "nodes": {"1": {"name": "a"}, "2": {}},
        "edges": [{"from": "1", "to": "2", "type": "T", "key": 0, "props": {"w": 1}}],
    }
    save_json(storage_with_single_edge, path)

    restored = load_storage(path)

    assert graph_snapshot(storage_with_single_edge) == expected
    assert graph_snapshot(restored) == expected


def test_save_json_then_load_storage_empty_storage_stays_empty(
    storage: Storage, tmp_path: Path
) -> None:
    path = tmp_path / "graph.json"
    save_json(storage, path)

    restored = load_storage(path)

    assert list(restored.nodes()) == []
    assert list(restored.edges()) == []


@pytest.mark.parametrize(
    "value",
    [
        False,  # boolean false
        0,  # integer zero
        None,  # null
        [],  # empty list
        ["é", "日本"],  # list of non-ASCII strings
        "é" * 131_073,  # string longer than the csv field limit
    ],
)
def test_save_json_then_load_storage_keeps_property_value(
    storage_with_single_edge: Storage, tmp_path: Path, value: Any
) -> None:
    storage_with_single_edge.set_node_property("1", "k", value)
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "k", value)
    path = tmp_path / "graph.json"
    save_json(storage_with_single_edge, path)

    restored = load_storage(path)

    node_value = restored.node_properties("1")["k"]
    edge_value = restored.edge_properties(("1", "2", "T"))["k"]
    assert node_value == value
    assert edge_value == value
    assert type(node_value) is type(value)
    assert type(edge_value) is type(value)


def test_save_json_then_load_storage_keeps_flatgraph_sample(
    data_dir: Path, tmp_path: Path
) -> None:
    source = load_storage(data_dir / "tiny-fg.bin")
    path = tmp_path / "graph.json"
    save_json(source, path)

    restored = load_storage(path)

    assert list(restored.nodes()) == list(source.nodes())
    assert list(restored.edges()) == list(source.edges())
    assert [restored.node_properties(n) for n in restored.nodes()] == [
        source.node_properties(n) for n in source.nodes()
    ]
    assert [restored.edge_properties(e) for e in restored.edges()] == [
        source.edge_properties(e) for e in source.edges()
    ]


def test_save_json_then_load_storage_keeps_incoming_order(
    tmp_path: Path,
) -> None:
    storage = _reordered()
    storage.add_node("0")
    storage.add_edge("0", "3", "A")
    storage.remove_edge(("1", "3", "A", 0))
    storage.add_edge("1", "3", "A")
    storage.add_edge("3", "1", "A")
    path = tmp_path / "graph.json"
    incoming = {
        "1": [("3", "1", "A", 0)],
        "2": [("1", "2", "A", 0)],
        "3": [
            ("2", "3", "B", 0),
            ("1", "3", "A", 1),
            ("0", "3", "A", 0),
            ("1", "3", "A", 0),
        ],
        "0": [],
    }
    properties = {
        ("1", "3", "A", 1): {"w": 2},
        ("1", "2", "A", 0): {},
        ("2", "3", "B", 0): {},
        ("0", "3", "A", 0): {},
        ("1", "3", "A", 0): {},
        ("3", "1", "A", 0): {},
    }

    save_json(storage, path)
    restored = load_storage(path)

    for graph in (storage, restored):
        assert {n: list(graph.in_edges(n)) for n in graph.nodes()} == incoming
        assert {e: graph.edge_properties(e) for e in graph.edges()} == properties


@pytest.mark.xfail(
    strict=True,
    reason="save_json raises the ValueError of json.dumps for a value that "
    "holds itself",
)
def test_save_json_value_holding_itself_raises_type_error(
    storage: Storage, tmp_path: Path
) -> None:
    value: list[Any] = []
    value.append(value)
    storage.add_node("1")
    storage.set_node_property("1", "k", value)

    with pytest.raises(TypeError):
        save_json(storage, tmp_path / "graph.json")
