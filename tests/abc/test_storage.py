"""Tests of the Storage directed multigraph (cpg2py._abc.storage).

test_storage_new_instance_has_no_nodes_and_no_edges:
    A new storage holds no node and no edge.
test_storage_add_node_new_id_returns_true:
    Adding an unknown node returns True and the node exists.
test_storage_add_node_existing_id_returns_false:
    Adding a known node returns False and keeps one node.
test_storage_add_node_non_string_id_stores_string:
    A node identifier is converted with str() before use.
test_storage_contains_node_returns_membership:
    contains_node tells a present node from a missing one.
test_storage_add_edge_both_nodes_present_returns_true:
    An edge between two nodes is added and found.
test_storage_add_edge_existing_edge_returns_false:
    Adding a known edge identifier returns False.
test_storage_add_edge_missing_endpoint_returns_false:
    An edge with a missing source or target is not added.
test_storage_add_edge_different_types_adds_parallel_edges:
    Two edge types between one node pair give two edges.
test_storage_add_edge_non_string_components_stores_strings:
    Each component of an edge identifier goes through str().
test_storage_contains_edge_returns_membership:
    contains_edge tells present edges from missing ones.
test_storage_out_edges_returns_edges_with_that_source:
    out_edges yields the incident edges whose source is the node.
test_storage_in_edges_returns_edges_with_that_target:
    in_edges yields the incident edges whose target is the node.
test_storage_successors_returns_targets_of_out_edges:
    successors yields the target of each outgoing edge.
test_storage_predecessors_returns_sources_of_in_edges:
    predecessors yields the source of each incoming edge.
test_storage_successors_parallel_edges_yields_target_per_edge:
    Two parallel edges give the target twice.
test_storage_set_node_props_merges_and_overwrites:
    set_node_props merges and overwrites equal keys.
test_storage_set_node_props_empty_dict_keeps_properties:
    An empty dictionary succeeds and changes nothing.
test_storage_set_node_props_non_string_key_stores_string:
    A property key goes through str().
test_storage_set_node_props_missing_node_returns_false:
    set_node_props on a missing node returns False.
test_storage_get_node_props_returns_copy:
    Changing the dictionary get_node_props returns leaves the node.
test_storage_get_node_props_missing_node_returns_none:
    get_node_props on a missing node returns None.
test_storage_set_node_prop_existing_node_sets_value:
    set_node_prop sets one property and get_node_prop reads it.
test_storage_set_node_prop_missing_node_returns_false:
    set_node_prop on a missing node returns False.
test_storage_get_node_prop_absent_returns_none:
    A missing node or key reads as None.
test_storage_set_edge_props_merges_and_overwrites:
    set_edge_props merges and overwrites equal keys.
test_storage_set_edge_props_empty_dict_keeps_properties:
    An empty dictionary succeeds and changes nothing.
test_storage_set_edge_props_missing_edge_returns_false:
    set_edge_props on a missing edge returns False.
test_storage_get_edge_props_returns_copy:
    Changing the dictionary get_edge_props returns leaves the edge.
test_storage_get_edge_props_missing_edge_returns_none:
    get_edge_props on a missing edge returns None.
test_storage_set_edge_prop_existing_edge_sets_value:
    set_edge_prop sets one property and get_edge_prop reads it.
test_storage_set_edge_prop_missing_edge_returns_false:
    set_edge_prop on a missing edge returns False.
test_storage_get_edge_prop_absent_returns_none:
    A missing edge or key reads as None.
test_storage_remove_node_existing_node_returns_true:
    remove_node removes the node and its properties.
test_storage_remove_node_missing_node_returns_false:
    remove_node on a missing node returns False.
test_storage_remove_node_removes_incident_edges:
    The edges of a removed node leave the storage.
test_storage_remove_node_leaves_no_dead_edge_in_other_endpoint:
    No remaining node lists an out-edge, in-edge or self-loop of the
    removed node.
test_storage_remove_node_keeps_unrelated_edge_of_other_endpoint:
    The other endpoint still lists its edge to a third node.
test_storage_remove_edge_existing_edge_updates_incidence:
    remove_edge removes the edge from both endpoints.
test_storage_remove_edge_missing_edge_returns_false:
    remove_edge on a missing edge returns False.
test_storage_remove_edge_keeps_parallel_edge:
    Removing one edge keeps a parallel edge of another type.
test_storage_get_nodes_returns_insertion_order:
    get_nodes lists the node identifiers in insertion order.
test_storage_get_edges_returns_insertion_order:
    get_edges lists the edge identifiers in insertion order.
test_storage_get_nodes_add_while_iterating_raises_runtime_error:
    The node view is live: a change while iterating raises.
test_storage_get_edges_add_while_iterating_raises_runtime_error:
    The edge view is live: a change while iterating raises.
test_storage_repr_reports_node_and_edge_counts:
    repr gives MultiDiGraph(nodes=<n>, edges=<m>).
test_storage_save_json_writes_documented_layout:
    The file holds "nodes" and "edges" with from, to, type, props.
test_storage_save_json_non_ascii_value_written_unescaped:
    Non-ASCII text is written as is with two-space indentation.
test_storage_save_json_unserializable_value_raises_type_error:
    A property value that JSON cannot encode raises TypeError.
test_storage_save_json_unwritable_path_raises_os_error:
    A path in a missing directory raises OSError.
test_storage_load_json_valid_file_replaces_graph:
    load_json yields the documented graph for each valid file.
test_storage_load_json_replaces_existing_graph:
    Loading drops the nodes and edges held before.
test_storage_load_json_endpoint_without_node_creates_node:
    An edge endpoint with no node entry becomes a node.
test_storage_load_json_invalid_file_raises:
    Each invalid file raises its documented exception.
test_storage_load_json_rejected_file_keeps_existing_graph:
    A rejected file leaves the storage unchanged.
test_storage_load_json_missing_file_raises_os_error:
    A path that does not exist raises OSError.
test_storage_save_json_then_load_json_restores_graph:
    A saved graph loads back equal.
test_storage_load_json_accepts_str_and_path:
    The path argument may be a str or a Path.
test_storage_load_json_edge_key_kept:
    An edge object with "key" keeps that edge key; without it, key 0.
test_storage_save_json_writes_incoming_only_where_order_differs:
    "incoming" lists the nodes whose incoming order the file would
    not give back without it, and is absent when no node needs it.
test_storage_load_json_incoming_orders_named_edges_first:
    The edges "incoming" names come first in pair order; the k-th
    pair of a source and type names the k-th such edge.
test_storage_load_json_incoming_bad_pair_raises:
    A pair naming an unknown node raises KeyError, and one naming more
    edges than the file holds raises ValueError; the storage stays.
test_storage_save_json_then_load_json_keeps_incoming_order:
    After changes in both layers, every node gets its incoming order
    and every edge its key and properties back.
test_storage_new_edge_uses_smallest_free_key:
    new_edge takes the smallest edge key no edge of the triple holds.
test_storage_new_edge_missing_endpoint_returns_none:
    new_edge with a missing endpoint adds nothing and returns None.
test_storage_remove_edge_keeps_other_edge_keys:
    Removing one parallel edge leaves the key of the other.
test_storage_self_loop_listed_once_each_way:
    A self-loop appears once in out_edges and once in in_edges.
test_storage_counts_follow_changes:
    node_count and edge_count follow additions and removals.
test_storage_base_layer_reads_nodes_edges_and_props:
    A storage over a base layer reads its nodes, edges and properties.
test_storage_base_layer_add_node_existing_returns_false:
    Base nodes and edges count as present for add and contains.
test_storage_base_layer_merges_added_elements_after_base:
    Added nodes and edges follow the base ones in every listing.
test_storage_base_layer_property_write_copies_on_write:
    A property write on a base element changes only that element.
test_storage_base_layer_remove_node_cascades_to_edges:
    Removing a base node removes its base edges from every listing.
test_storage_base_layer_remove_edge_keeps_parallel_edge:
    Removing a base edge keeps the parallel base edge and its key.
test_storage_base_layer_save_json_writes_merged_state:
    save_json writes the merged state of both layers with keys.
test_storage_load_json_replaces_base_and_delta:
    load_json drops the base layer and the delta layer held before.
"""

from __future__ import annotations

import builtins
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py._abc import Storage
from cpg2py._abc.base import GraphBuilder
from cpg2py._abc.storage import EdgeId

Snapshot = Callable[[Storage], "dict[str, Any]"]


@pytest.fixture
def three_edge_storage(storage: Storage) -> Storage:
    """Nodes 1, 2, 3 with edges (1,2,A), (1,3,B) and (3,2,A)."""
    for nid in ("1", "2", "3"):
        storage.add_node(nid)
    for eid in (("1", "2", "A"), ("1", "3", "B"), ("3", "2", "A")):
        storage.add_edge(eid)
    return storage


def test_storage_new_instance_has_no_nodes_and_no_edges(
    storage: Storage,
) -> None:
    assert list(storage.get_nodes()) == []
    assert list(storage.get_edges()) == []


# Structure: nodes


def test_storage_add_node_new_id_returns_true(storage: Storage) -> None:
    assert storage.add_node("1") is True
    assert storage.contains_node("1") is True


def test_storage_add_node_existing_id_returns_false(
    storage: Storage,
) -> None:
    storage.add_node("1")

    assert storage.add_node("1") is False
    assert list(storage.get_nodes()) == ["1"]


@pytest.mark.parametrize(
    "raw_id,stored_id",
    [
        (42, "42"),  # int identifier
        (1.5, "1.5"),  # float identifier
    ],
)
def test_storage_add_node_non_string_id_stores_string(
    storage: Storage, raw_id: Any, stored_id: str
) -> None:
    storage.add_node(raw_id)

    assert list(storage.get_nodes()) == [stored_id]
    assert storage.contains_node(raw_id) is True


@pytest.mark.parametrize(
    "nid,present",
    [
        ("1", True),  # present node
        ("9", False),  # missing node
    ],
)
def test_storage_contains_node_returns_membership(
    storage: Storage, nid: str, present: bool
) -> None:
    storage.add_node("1")

    assert storage.contains_node(nid) is present


# Structure: edges


def test_storage_add_edge_both_nodes_present_returns_true(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")

    assert storage.add_edge(("1", "2", "T")) is True
    assert storage.contains_edge(("1", "2", "T")) is True


def test_storage_add_edge_existing_edge_returns_false(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.add_edge(("1", "2", "T")) is False
    assert storage_with_single_edge.add_edge(("1", "2", "T", 0)) is False
    assert list(storage_with_single_edge.get_edges()) == [("1", "2", "T", 0)]


@pytest.mark.parametrize(
    "nodes",
    [
        ["2"],  # source missing
        ["1"],  # target missing
        [],  # both missing
    ],
)
def test_storage_add_edge_missing_endpoint_returns_false(
    storage: Storage, nodes: list[str]
) -> None:
    for nid in nodes:
        storage.add_node(nid)

    assert storage.add_edge(("1", "2", "T")) is False
    assert list(storage.get_edges()) == []


def test_storage_add_edge_different_types_adds_parallel_edges(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.add_edge(("1", "2", "U")) is True
    assert list(storage_with_single_edge.get_edges()) == [
        ("1", "2", "T", 0),
        ("1", "2", "U", 0),
    ]


def test_storage_add_edge_non_string_components_stores_strings(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")

    storage.add_edge((1, 2, 3, "4"))

    assert list(storage.get_edges()) == [("1", "2", "3", 4)]


@pytest.mark.parametrize(
    "eid,present",
    [
        (("1", "2", "T"), True),  # present edge, 3-tuple
        (("1", "2", "T", 0), True),  # present edge, 4-tuple
        (("1", "2", "T", 1), False),  # same triple, other edge key
        (("1", "2", "U"), False),  # same nodes, other type
        (("2", "1", "T"), False),  # reversed direction
    ],
)
def test_storage_contains_edge_returns_membership(
    storage_with_single_edge: Storage,
    eid: tuple[Any, ...],
    present: bool,
) -> None:
    assert storage_with_single_edge.contains_edge(eid) is present


# Structure: neighbours


@pytest.mark.parametrize(
    "nid,expected",
    [
        ("1", [("1", "2", "A", 0), ("1", "3", "B", 0)]),  # two outgoing
        ("3", [("3", "2", "A", 0)]),  # one outgoing, one incoming
        ("2", []),  # only incoming edges
        ("9", []),  # unknown node
    ],
)
def test_storage_out_edges_returns_edges_with_that_source(
    three_edge_storage: Storage,
    nid: str,
    expected: list[EdgeId],
) -> None:
    assert list(three_edge_storage.out_edges(nid)) == expected


@pytest.mark.parametrize(
    "nid,expected",
    [
        ("2", [("1", "2", "A", 0), ("3", "2", "A", 0)]),  # two incoming
        ("3", [("1", "3", "B", 0)]),  # one incoming, one outgoing
        ("1", []),  # only outgoing edges
        ("9", []),  # unknown node
    ],
)
def test_storage_in_edges_returns_edges_with_that_target(
    three_edge_storage: Storage,
    nid: str,
    expected: list[EdgeId],
) -> None:
    assert list(three_edge_storage.in_edges(nid)) == expected


@pytest.mark.parametrize(
    "nid,expected",
    [
        ("1", ["2", "3"]),  # two outgoing
        ("2", []),  # only incoming edges
        ("9", []),  # unknown node
    ],
)
def test_storage_successors_returns_targets_of_out_edges(
    three_edge_storage: Storage, nid: str, expected: list[str]
) -> None:
    assert list(three_edge_storage.successors(nid)) == expected


@pytest.mark.parametrize(
    "nid,expected",
    [
        ("2", ["1", "3"]),  # two incoming
        ("1", []),  # only outgoing edges
        ("9", []),  # unknown node
    ],
)
def test_storage_predecessors_returns_sources_of_in_edges(
    three_edge_storage: Storage, nid: str, expected: list[str]
) -> None:
    assert list(three_edge_storage.predecessors(nid)) == expected


def test_storage_successors_parallel_edges_yields_target_per_edge(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.add_edge(("1", "2", "U"))

    assert list(storage_with_single_edge.successors("1")) == ["2", "2"]


# Properties of nodes


def test_storage_set_node_props_merges_and_overwrites(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_props("1", {"a": 1, "b": 2})

    assert storage.set_node_props("1", {"b": 3, "c": 4}) is True
    assert storage.get_node_props("1") == {"a": 1, "b": 3, "c": 4}


def test_storage_set_node_props_empty_dict_keeps_properties(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_props("1", {"a": 1})

    assert storage.set_node_props("1", {}) is True
    assert storage.get_node_props("1") == {"a": 1}


def test_storage_set_node_props_non_string_key_stores_string(
    storage: Storage,
) -> None:
    storage.add_node("1")

    storage.set_node_props("1", {7: "x"})

    assert storage.get_node_props("1") == {"7": "x"}


def test_storage_set_node_props_missing_node_returns_false(
    storage: Storage,
) -> None:
    assert storage.set_node_props("1", {"a": 1}) is False


def test_storage_get_node_props_returns_copy(
    storage: Storage,
) -> None:
    storage.add_node("1")

    props = storage.get_node_props("1")
    assert props is not None
    props["a"] = 1

    assert storage.get_node_prop("1", "a") is None


def test_storage_get_node_props_missing_node_returns_none(
    storage: Storage,
) -> None:
    assert storage.get_node_props("1") is None


def test_storage_set_node_prop_existing_node_sets_value(
    storage: Storage,
) -> None:
    storage.add_node("1")

    assert storage.set_node_prop("1", "name", "main") is True
    assert storage.get_node_prop("1", "name") == "main"


def test_storage_set_node_prop_missing_node_returns_false(
    storage: Storage,
) -> None:
    assert storage.set_node_prop("1", "name", "main") is False


@pytest.mark.parametrize(
    "nid,key",
    [
        ("1", "absent"),  # node present, key missing
        ("9", "name"),  # node missing
    ],
)
def test_storage_get_node_prop_absent_returns_none(
    storage: Storage, nid: str, key: str
) -> None:
    storage.add_node("1")
    storage.set_node_prop("1", "name", "main")

    assert storage.get_node_prop(nid, key) is None


# Properties of edges


def test_storage_set_edge_props_merges_and_overwrites(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_props(eid, {"a": 1, "b": 2})

    assert storage_with_single_edge.set_edge_props(eid, {"b": 3}) is True
    assert storage_with_single_edge.get_edge_props(eid) == {"a": 1, "b": 3}


def test_storage_set_edge_props_empty_dict_keeps_properties(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_props(eid, {"a": 1})

    assert storage_with_single_edge.set_edge_props(eid, {}) is True
    assert storage_with_single_edge.get_edge_props(eid) == {"a": 1}


def test_storage_set_edge_props_missing_edge_returns_false(
    storage: Storage,
) -> None:
    assert storage.set_edge_props(("1", "2", "T"), {"a": 1}) is False


def test_storage_get_edge_props_returns_copy(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    props = storage_with_single_edge.get_edge_props(eid)
    assert props is not None
    props["a"] = 1

    assert storage_with_single_edge.get_edge_prop(eid, "a") is None


def test_storage_get_edge_props_missing_edge_returns_none(
    storage: Storage,
) -> None:
    assert storage.get_edge_props(("1", "2", "T")) is None


def test_storage_set_edge_prop_existing_edge_sets_value(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    assert storage_with_single_edge.set_edge_prop(eid, "w", 0.5) is True
    assert storage_with_single_edge.get_edge_prop(eid, "w") == 0.5


def test_storage_set_edge_prop_missing_edge_returns_false(
    storage: Storage,
) -> None:
    assert storage.set_edge_prop(("1", "2", "T"), "w", 1) is False


@pytest.mark.parametrize(
    "eid,key",
    [
        (("1", "2", "T"), "absent"),  # edge present, key missing
        (("1", "2", "U"), "w"),  # edge missing
    ],
)
def test_storage_get_edge_prop_absent_returns_none(
    storage_with_single_edge: Storage,
    eid: tuple[Any, ...],
    key: str,
) -> None:
    storage_with_single_edge.set_edge_prop(("1", "2", "T"), "w", 1)

    assert storage_with_single_edge.get_edge_prop(eid, key) is None


# Removal


def test_storage_remove_node_existing_node_returns_true(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_prop("1", "a", 1)

    assert storage.remove_node("1") is True
    assert storage.contains_node("1") is False
    assert storage.get_node_props("1") is None


def test_storage_remove_node_missing_node_returns_false(
    storage: Storage,
) -> None:
    assert storage.remove_node("1") is False


@pytest.mark.parametrize(
    "removed",
    [
        "1",  # source of one edge, target of none
        "2",  # target of one edge
    ],
)
def test_storage_remove_node_removes_incident_edges(
    storage_with_single_edge: Storage, removed: str
) -> None:
    storage_with_single_edge.remove_node(removed)

    assert list(storage_with_single_edge.get_edges()) == []
    assert storage_with_single_edge.contains_edge(("1", "2", "T")) is False


@pytest.mark.parametrize(
    "edges,removed",
    [
        ([("1", "2", "T")], "1"),  # out-edge of the removed node
        ([("1", "2", "T")], "2"),  # in-edge of the removed node
        ([("1", "1", "L"), ("1", "2", "T")], "1"),  # self-loop and out-edge
    ],
)
def test_storage_remove_node_leaves_no_dead_edge_in_other_endpoint(
    storage: Storage, edges: list[tuple[Any, ...]], removed: str
) -> None:
    for node in ("1", "2"):
        storage.add_node(node)
    for eid in edges:
        storage.add_edge(eid)

    storage.remove_node(removed)

    for node in storage.get_nodes():
        assert list(storage.out_edges(node)) == []
        assert list(storage.in_edges(node)) == []
        assert list(storage.successors(node)) == []
        assert list(storage.predecessors(node)) == []


def test_storage_remove_node_keeps_unrelated_edge_of_other_endpoint(
    storage: Storage,
) -> None:
    for node in ("1", "2", "3"):
        storage.add_node(node)
    storage.add_edge(("1", "2", "T"))
    storage.add_edge(("3", "2", "U"))

    storage.remove_node("1")

    assert list(storage.in_edges("2")) == [("3", "2", "U", 0)]
    assert list(storage.out_edges("3")) == [("3", "2", "U", 0)]


def test_storage_remove_edge_existing_edge_updates_incidence(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.remove_edge(("1", "2", "T")) is True

    assert storage_with_single_edge.contains_edge(("1", "2", "T")) is False
    assert list(storage_with_single_edge.out_edges("1")) == []
    assert list(storage_with_single_edge.in_edges("2")) == []


def test_storage_remove_edge_missing_edge_returns_false(
    storage: Storage,
) -> None:
    assert storage.remove_edge(("1", "2", "T")) is False


def test_storage_remove_edge_keeps_parallel_edge(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.add_edge(("1", "2", "U"))

    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert list(storage_with_single_edge.get_edges()) == [("1", "2", "U", 0)]
    assert list(storage_with_single_edge.out_edges("1")) == [("1", "2", "U", 0)]


# Contents


def test_storage_get_nodes_returns_insertion_order(storage: Storage) -> None:
    for nid in ("b", "a", "c"):
        storage.add_node(nid)

    assert list(storage.get_nodes()) == ["b", "a", "c"]


def test_storage_get_edges_returns_insertion_order(
    three_edge_storage: Storage,
) -> None:
    assert list(three_edge_storage.get_edges()) == [
        ("1", "2", "A", 0),
        ("1", "3", "B", 0),
        ("3", "2", "A", 0),
    ]


def test_storage_get_nodes_add_while_iterating_raises_runtime_error(
    storage: Storage,
) -> None:
    storage.add_node("1")

    with pytest.raises(RuntimeError):
        for _ in storage.get_nodes():
            storage.add_node("2")


def test_storage_get_edges_add_while_iterating_raises_runtime_error(
    storage_with_single_edge: Storage,
) -> None:
    with pytest.raises(RuntimeError):
        for _ in storage_with_single_edge.get_edges():
            storage_with_single_edge.add_edge(("1", "2", "U"))


def test_storage_repr_reports_node_and_edge_counts(
    storage_with_single_edge: Storage,
) -> None:
    assert repr(storage_with_single_edge) == "MultiDiGraph(nodes=2, edges=1)"


# JSON persistence


def test_storage_save_json_writes_documented_layout(
    storage: Storage, tmp_path: Path
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.set_node_prop("1", "name", "a")
    storage.add_edge(("1", "2", "CONNECTS"))
    storage.set_edge_prop(("1", "2", "CONNECTS"), "w", 1)
    path = tmp_path / "graph.json"

    storage.save_json(path)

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


def test_storage_save_json_non_ascii_value_written_unescaped(
    storage: Storage, tmp_path: Path
) -> None:
    storage.add_node("1")
    storage.set_node_prop("1", "name", "café")
    path = tmp_path / "graph.json"

    storage.save_json(str(path))

    text = path.read_text(encoding="utf-8")
    assert "café" in text
    assert text.startswith('{\n  "nodes": {\n    "1": {\n      "name"')


def test_storage_save_json_unserializable_value_raises_type_error(
    storage: Storage, tmp_path: Path
) -> None:
    storage.add_node("1")
    storage.set_node_prop("1", "k", object())

    with pytest.raises(TypeError):
        storage.save_json(tmp_path / "graph.json")


def test_storage_save_json_unwritable_path_raises_os_error(
    storage: Storage, tmp_path: Path
) -> None:
    with pytest.raises(OSError):
        storage.save_json(tmp_path / "missing_dir" / "graph.json")


def _read_json_case(data_dir: Path, behaviour: str) -> Any:
    expected = data_dir / behaviour / "expected.json"
    return json.loads(expected.read_text(encoding="utf-8"))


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
def test_storage_load_json_valid_file_replaces_graph(
    storage: Storage,
    graph_snapshot: Snapshot,
    data_dir: Path,
    case: str,
) -> None:
    behaviour = "storage_load_json_accepts"
    expected = _read_json_case(data_dir, behaviour)[case]

    storage.load_json(data_dir / behaviour / f"{case}.json")

    assert graph_snapshot(storage) == expected


def test_storage_load_json_replaces_existing_graph(
    storage_with_single_edge: Storage, data_dir: Path
) -> None:
    storage_with_single_edge.load_json(
        data_dir / "storage_load_json_accepts" / "empty_graph.json"
    )

    assert list(storage_with_single_edge.get_nodes()) == []
    assert list(storage_with_single_edge.get_edges()) == []


def test_storage_load_json_endpoint_without_node_creates_node(
    storage: Storage, graph_snapshot: Snapshot, data_dir: Path
) -> None:
    behaviour = "storage_load_json_edge_endpoints"
    case = "endpoints_not_in_nodes"
    expected = _read_json_case(data_dir, behaviour)[case]

    storage.load_json(data_dir / behaviour / f"{case}.json")

    snapshot = graph_snapshot(storage)
    assert snapshot["nodes"] == expected["nodes"]
    assert [[e["from"], e["to"], e["type"]] for e in snapshot["edges"]] == expected[
        "edges"
    ]
    assert list(storage.out_edges("8")) == [("8", "9", "T", 0)]
    assert list(storage.in_edges("9")) == [("1", "9", "T", 0), ("8", "9", "T", 0)]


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
def test_storage_load_json_invalid_file_raises(
    storage: Storage, data_dir: Path, case: str
) -> None:
    behaviour = "storage_load_json_rejects"
    expected = _read_json_case(data_dir, behaviour)[case]
    error_type: type[Exception] = getattr(builtins, expected["error"])

    with pytest.raises(error_type, match=expected["match"]):
        storage.load_json(data_dir / behaviour / f"{case}.json")


@pytest.mark.parametrize(
    "case",
    [
        "only_edges",  # "nodes" key missing
        "only_nodes",  # "edges" key missing
        "empty_object",  # both keys missing
        "malformed_json",  # text is not JSON
        "edge_without_from",  # KeyError from an edge object
        "duplicate_edge",  # ValueError after one edge was read
    ],
)
def test_storage_load_json_rejected_file_keeps_existing_graph(
    storage_with_single_edge: Storage, data_dir: Path, case: str
) -> None:
    path = data_dir / "storage_load_json_rejects" / f"{case}.json"

    with pytest.raises((ValueError, KeyError)):
        storage_with_single_edge.load_json(path)

    assert list(storage_with_single_edge.get_nodes()) == ["1", "2"]
    assert list(storage_with_single_edge.get_edges()) == [("1", "2", "T", 0)]


def test_storage_load_json_missing_file_raises_os_error(
    storage: Storage, tmp_path: Path
) -> None:
    with pytest.raises(OSError):
        storage.load_json(tmp_path / "absent.json")


def test_storage_save_json_then_load_json_restores_graph(
    storage_with_single_edge: Storage,
    graph_snapshot: Snapshot,
    tmp_path: Path,
) -> None:
    storage_with_single_edge.set_node_prop("1", "name", "a")
    storage_with_single_edge.set_edge_prop(("1", "2", "T"), "w", 1)
    path = tmp_path / "graph.json"
    storage_with_single_edge.save_json(path)
    restored = Storage()

    restored.load_json(path)

    assert graph_snapshot(restored) == graph_snapshot(storage_with_single_edge)


@pytest.mark.parametrize(
    "as_type",
    [
        str,  # path given as text
        Path,  # path given as Path
    ],
)
def test_storage_load_json_accepts_str_and_path(
    storage: Storage, data_dir: Path, as_type: Callable[[Path], Any]
) -> None:
    path = data_dir / "storage_load_json_accepts" / "edge_without_props.json"

    storage.load_json(as_type(path))

    assert storage.contains_edge(("1", "2", "T")) is True


def test_storage_load_json_edge_key_kept(storage: Storage, tmp_path: Path) -> None:
    path = tmp_path / "graph.json"
    path.write_text(
        json.dumps(
            {
                "nodes": {"1": {}, "2": {}},
                "edges": [
                    {"from": "1", "to": "2", "type": "T", "key": 3},
                    {"from": "1", "to": "2", "type": "T"},
                ],
            }
        ),
        encoding="utf-8",
    )

    storage.load_json(path)

    assert list(storage.get_edges()) == [("1", "2", "T", 3), ("1", "2", "T", 0)]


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


def _in_order(storage: Storage) -> dict[str, list[Any]]:
    return {n: list(storage.in_edges(n)) for n in storage.get_nodes()}


def test_storage_save_json_writes_incoming_only_where_order_differs(
    based_storage: Storage, tmp_path: Path
) -> None:
    plain, reordered = tmp_path / "plain.json", tmp_path / "reordered.json"
    based_storage.save_json(plain)
    _reordered().save_json(reordered)

    assert "incoming" not in json.loads(plain.read_text(encoding="utf-8"))
    assert json.loads(reordered.read_text(encoding="utf-8"))["incoming"] == {
        "3": [["B", "2"], ["A", "1"], ["A", "1"]]
    }


def test_storage_load_json_incoming_orders_named_edges_first(
    storage: Storage, tmp_path: Path
) -> None:
    path = tmp_path / "graph.json"
    edges = [
        {"from": "1", "to": "4", "type": "T", "key": 0},
        {"from": "1", "to": "4", "type": "T", "key": 1},
        {"from": "2", "to": "4", "type": "T"},
        {"from": "3", "to": "4", "type": "U"},
    ]
    path.write_text(
        json.dumps(
            {
                "nodes": {"1": {}, "2": {}, "3": {}, "4": {}},
                "edges": edges,
                "incoming": {"4": [["U", "3"], ["T", "1"], ["T", "2"]]},
            }
        ),
        encoding="utf-8",
    )

    storage.load_json(path)

    assert list(storage.in_edges("4")) == [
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
def test_storage_load_json_incoming_bad_pair_raises(
    storage_with_single_edge: Storage,
    tmp_path: Path,
    pairs: dict[str, Any],
    error: type[Exception],
) -> None:
    path = tmp_path / "graph.json"
    path.write_text(
        json.dumps(
            {
                "nodes": {"1": {}, "2": {}},
                "edges": [{"from": "1", "to": "2", "type": "T"}],
                "incoming": pairs,
            }
        ),
        encoding="utf-8",
    )
    before = _in_order(storage_with_single_edge)

    with pytest.raises(error):
        storage_with_single_edge.load_json(path)

    assert _in_order(storage_with_single_edge) == before


def test_storage_save_json_then_load_json_keeps_incoming_order(
    tmp_path: Path,
) -> None:
    storage = _reordered()
    storage.add_node("0")
    storage.new_edge("0", "3", "A")
    storage.remove_edge(("1", "3", "A", 0))
    storage.new_edge("1", "3", "A")
    storage.new_edge("3", "1", "A")
    path = tmp_path / "graph.json"

    storage.save_json(path)
    restored = Storage()
    restored.load_json(path)

    def sources(s: Storage) -> dict[str, list[tuple[str, str]]]:
        return {n: [(e[2], e[0]) for e in s.in_edges(n)] for n in s.get_nodes()}

    assert sources(restored) == sources(storage)
    assert {e: restored.get_edge_props(e) for e in restored.get_edges()} == {
        e: storage.get_edge_props(e) for e in storage.get_edges()
    }


# Edge keys


def test_storage_new_edge_uses_smallest_free_key(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.new_edge("1", "2", "T") == ("1", "2", "T", 1)
    assert storage_with_single_edge.new_edge("1", "2", "T") == ("1", "2", "T", 2)
    storage_with_single_edge.remove_edge(("1", "2", "T", 0))

    assert storage_with_single_edge.new_edge("1", "2", "T") == ("1", "2", "T", 0)
    assert storage_with_single_edge.new_edge(1, 2, "U") == ("1", "2", "U", 0)


def test_storage_new_edge_missing_endpoint_returns_none(storage: Storage) -> None:
    storage.add_node("1")

    assert storage.new_edge("1", "9", "T") is None
    assert storage.edge_count() == 0


def test_storage_remove_edge_keeps_other_edge_keys(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.new_edge("1", "2", "T")

    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert list(storage_with_single_edge.get_edges()) == [("1", "2", "T", 1)]


def test_storage_self_loop_listed_once_each_way(storage: Storage) -> None:
    storage.add_node("1")
    storage.add_edge(("1", "1", "L"))

    assert list(storage.out_edges("1")) == [("1", "1", "L", 0)]
    assert list(storage.in_edges("1")) == [("1", "1", "L", 0)]


def test_storage_counts_follow_changes(storage_with_single_edge: Storage) -> None:
    storage_with_single_edge.add_node("3")
    storage_with_single_edge.add_edge(("2", "3", "T"))
    storage_with_single_edge.remove_node("1")

    assert storage_with_single_edge.node_count() == 2
    assert storage_with_single_edge.edge_count() == 1


# Base layer


@pytest.fixture
def based_storage() -> Storage:
    """Base nodes 1, 2, 3; edges (1,2,A,0), (1,2,A,1), (2,3,B,0)."""
    builder = GraphBuilder()
    builder.add_node("1", {"name": "a"})
    builder.add_node("2", {"name": "b"})
    builder.add_node("3", {})
    builder.add_edge("1", "2", "A", {"w": 1})
    builder.add_edge("1", "2", "A", {"w": 2})
    builder.add_edge("2", "3", "B", {})
    return Storage(builder.freeze())


def test_storage_base_layer_reads_nodes_edges_and_props(
    based_storage: Storage,
) -> None:
    assert list(based_storage.get_nodes()) == ["1", "2", "3"]
    assert list(based_storage.get_edges()) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
        ("2", "3", "B", 0),
    ]
    assert based_storage.get_node_props("1") == {"name": "a"}
    assert based_storage.get_node_props("3") == {}
    assert based_storage.get_edge_prop(("1", "2", "A", 1), "w") == 2
    assert based_storage.get_edge_props(("1", "2", "A")) == {"w": 1}
    assert list(based_storage.in_edges("2")) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
    ]
    assert list(based_storage.predecessors("3")) == ["2"]
    assert repr(based_storage) == "MultiDiGraph(nodes=3, edges=3)"


def test_storage_base_layer_add_node_existing_returns_false(
    based_storage: Storage,
) -> None:
    assert based_storage.add_node("1") is False
    assert based_storage.add_edge(("1", "2", "A", 1)) is False
    assert based_storage.contains_edge(("1", "2", "A", 2)) is False
    assert based_storage.contains_edge(("9", "2", "A")) is False


def test_storage_base_layer_merges_added_elements_after_base(
    based_storage: Storage,
) -> None:
    based_storage.add_node("4")
    based_storage.add_edge(("1", "4", "C"))
    based_storage.add_edge(("4", "2", "C"))

    assert list(based_storage.get_nodes()) == ["1", "2", "3", "4"]
    assert list(based_storage.out_edges("1"))[-1] == ("1", "4", "C", 0)
    assert list(based_storage.in_edges("2"))[-1] == ("4", "2", "C", 0)
    assert list(based_storage.get_edges())[-2:] == [
        ("1", "4", "C", 0),
        ("4", "2", "C", 0),
    ]
    assert based_storage.new_edge("1", "2", "A") == ("1", "2", "A", 2)


def test_storage_base_layer_property_write_copies_on_write(
    based_storage: Storage,
) -> None:
    assert based_storage.set_node_prop("1", "line", 7) is True
    assert based_storage.set_edge_props(("1", "2", "A", 1), {"w": 5}) is True

    assert based_storage.get_node_props("1") == {"name": "a", "line": 7}
    assert based_storage.get_node_prop("2", "line") is None
    assert based_storage.get_edge_props(("1", "2", "A", 1)) == {"w": 5}
    assert based_storage.get_edge_prop(("1", "2", "A", 0), "w") == 1


def test_storage_base_layer_remove_node_cascades_to_edges(
    based_storage: Storage,
) -> None:
    assert based_storage.remove_node("2") is True

    assert based_storage.contains_node("2") is False
    assert based_storage.get_node_props("2") is None
    assert list(based_storage.get_edges()) == []
    assert list(based_storage.out_edges("1")) == []
    assert based_storage.node_count() == 2
    assert based_storage.edge_count() == 0
    assert based_storage.remove_node("2") is False
    assert based_storage.add_node("2") is True
    assert list(based_storage.in_edges("2")) == []


def test_storage_base_layer_remove_edge_keeps_parallel_edge(
    based_storage: Storage,
) -> None:
    assert based_storage.remove_edge(("1", "2", "A", 0)) is True

    assert based_storage.remove_edge(("1", "2", "A", 0)) is False
    assert list(based_storage.out_edges("1")) == [("1", "2", "A", 1)]
    assert based_storage.edge_count() == 2
    assert based_storage.set_edge_prop(("1", "2", "A", 0), "w", 9) is False


def test_storage_base_layer_save_json_writes_merged_state(
    based_storage: Storage, tmp_path: Path
) -> None:
    based_storage.remove_node("3")
    based_storage.set_node_prop("2", "name", "c")
    path = tmp_path / "graph.json"

    based_storage.save_json(path)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "nodes": {"1": {"name": "a"}, "2": {"name": "c"}},
        "edges": [
            {"from": "1", "to": "2", "type": "A", "key": 0, "props": {"w": 1}},
            {"from": "1", "to": "2", "type": "A", "key": 1, "props": {"w": 2}},
        ],
    }


def test_storage_load_json_replaces_base_and_delta(
    based_storage: Storage, data_dir: Path
) -> None:
    based_storage.add_node("9")

    based_storage.load_json(
        data_dir / "storage_load_json_accepts" / "edge_without_props.json"
    )

    assert based_storage.contains_node("9") is False
    assert list(based_storage.get_edges()) == [("1", "2", "T", 0)]
