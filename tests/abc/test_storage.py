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
test_storage_add_edge_without_key_returns_identifier_with_key_zero:
    The first edge of a triple gets edge key 0 and is found.
test_storage_add_edge_without_key_uses_smallest_free_key:
    Without an edge key, add_edge takes the smallest edge key no edge
    of the triple holds.
test_storage_add_edge_with_free_key_adds_under_that_key:
    An explicit edge key that no edge holds names the new edge.
test_storage_add_edge_with_held_key_keeps_storage_unchanged:
    An explicit edge key of a held edge adds nothing, keeps the
    properties of that edge and returns its identifier.
test_storage_add_edge_missing_endpoint_raises_node_not_found:
    A missing source or target raises NodeNotFoundError naming it,
    the source first, and adds nothing.
test_storage_add_edge_different_types_adds_parallel_edges:
    Two edge types between one node pair give two edges.
test_storage_add_edge_non_string_components_stores_strings:
    Each component of an edge identifier goes through str(), and the
    edge key through int().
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
test_storage_set_node_properties_merges_and_overwrites:
    set_node_properties merges and overwrites equal keys.
test_storage_set_node_properties_empty_dict_keeps_properties:
    An empty dictionary changes nothing.
test_storage_set_node_properties_non_string_key_stores_string:
    A property key goes through str().
test_storage_single_property_methods_non_string_key_use_string:
    set_node_property, node_property, set_edge_property and
    edge_property convert the property key with str().
test_storage_set_edge_properties_non_string_key_stores_string:
    A property key of an edge goes through str().
test_storage_set_properties_keys_equal_as_strings_keep_last_value:
    Two keys with one string form give one property with the value
    of the later key.
test_storage_node_properties_returns_copy:
    Changing the dictionary node_properties returns leaves the node.
test_storage_set_node_property_existing_node_sets_value:
    set_node_property sets one property and node_property reads it.
test_storage_node_property_absent_key_returns_none:
    A key the node lacks reads as None.
test_storage_node_property_methods_missing_node_raise_node_not_found:
    Each of the four node property methods raises NodeNotFoundError
    naming the missing node.
test_storage_set_edge_properties_merges_and_overwrites:
    set_edge_properties merges and overwrites equal keys.
test_storage_set_edge_properties_empty_dict_keeps_properties:
    An empty dictionary changes nothing.
test_storage_edge_properties_returns_copy:
    Changing the dictionary edge_properties returns leaves the edge.
test_storage_set_edge_property_existing_edge_sets_value:
    set_edge_property sets one property and edge_property reads it.
test_storage_edge_property_absent_key_returns_none:
    A key the edge lacks reads as None.
test_storage_edge_property_methods_missing_edge_raise_edge_not_found:
    Each of the four edge property methods raises EdgeNotFoundError
    for a missing edge, a missing edge key and a 3-tuple alike.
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
test_storage_nodes_returns_insertion_order:
    nodes lists the node identifiers in insertion order.
test_storage_edges_returns_insertion_order:
    edges lists the edge identifiers in insertion order.
test_storage_nodes_node_change_while_iterating_raises_on_next_item:
    Adding or removing a node of either layer while nodes is iterated
    raises RuntimeError on the next item, also when the node count
    stays the same.
test_storage_edges_edge_change_while_iterating_raises_on_next_item:
    Adding or removing an edge of either layer while edges is
    iterated raises RuntimeError on the next item, also when the edge
    count stays the same.
test_storage_nodes_edge_change_while_iterating_raises_on_next_item:
    Adding or removing an edge while nodes is iterated raises
    RuntimeError on the next item.
test_storage_edges_node_change_while_iterating_raises_on_next_item:
    Adding or removing a node while edges is iterated raises
    RuntimeError on the next item.
test_storage_iteration_continues_after_calls_that_change_no_structure:
    Property writes, additions of held elements and removals of
    absent ones leave a running iteration of nodes and edges valid.
test_storage_repr_reports_node_and_edge_counts:
    repr gives MultiDiGraph(nodes=<n>, edges=<m>).
test_storage_remove_edge_keeps_other_edge_keys:
    Removing one parallel edge leaves the key of the other.
test_storage_self_loop_listed_once_each_way:
    A self-loop appears once in out_edges and once in in_edges.
test_storage_counts_follow_changes:
    node_count and edge_count follow additions and removals.
test_storage_base_layer_reads_nodes_edges_and_props:
    A storage over a base layer reads its nodes, edges and properties.
test_storage_base_layer_elements_count_as_held:
    Base nodes and edges count as held for add and contains.
test_storage_base_layer_merges_added_elements_after_base:
    Added nodes and edges follow the base ones in every listing.
test_storage_base_layer_property_write_copies_on_write:
    A property write on a base element changes only that element.
test_storage_base_layer_remove_node_cascades_to_edges:
    Removing a base node removes its base edges from every listing.
test_storage_base_layer_remove_edge_keeps_parallel_edge:
    Removing a base edge keeps the parallel base edge and its key.
test_storage_loaded_file_readded_node_holds_only_new_edge:
    A node of a loaded file that is removed and added again has none
    of its base or added edges; an edge added then has edge key 0 and
    no properties.
test_storage_change_after_last_item_raises_on_next_item:
    Disabled reproduction: an edge removed after nodes yielded its
    last item, or a node added after edges yielded its last item,
    raises RuntimeError on the next item.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import EdgeNotFoundError, NodeNotFoundError, load_storage
from cpg2py._abc import Storage
from cpg2py._abc.storage import EdgeId


@pytest.fixture
def three_edge_storage(storage: Storage) -> Storage:
    """Nodes 1, 2, 3 with edges (1,2,A), (1,3,B) and (3,2,A)."""
    for nid in ("1", "2", "3"):
        storage.add_node(nid)
    for source, target, edge_type in (
        ("1", "2", "A"),
        ("1", "3", "B"),
        ("3", "2", "A"),
    ):
        storage.add_edge(source, target, edge_type)
    return storage


def test_storage_new_instance_has_no_nodes_and_no_edges(
    storage: Storage,
) -> None:
    assert list(storage.nodes()) == []
    assert list(storage.edges()) == []


# Structure: nodes


def test_storage_add_node_new_id_returns_true(storage: Storage) -> None:
    assert storage.add_node("1") is True
    assert storage.contains_node("1") is True


def test_storage_add_node_existing_id_returns_false(
    storage: Storage,
) -> None:
    storage.add_node("1")

    assert storage.add_node("1") is False
    assert list(storage.nodes()) == ["1"]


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

    assert list(storage.nodes()) == [stored_id]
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


def test_storage_add_edge_without_key_returns_identifier_with_key_zero(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")

    assert storage.add_edge("1", "2", "T") == ("1", "2", "T", 0)
    assert storage.contains_edge(("1", "2", "T")) is True


def test_storage_add_edge_without_key_uses_smallest_free_key(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.add_edge("1", "2", "T") == ("1", "2", "T", 1)
    assert storage_with_single_edge.add_edge("1", "2", "T") == ("1", "2", "T", 2)
    storage_with_single_edge.remove_edge(("1", "2", "T", 0))

    assert storage_with_single_edge.add_edge("1", "2", "T") == ("1", "2", "T", 0)
    assert storage_with_single_edge.edge_count() == 3


def test_storage_add_edge_with_free_key_adds_under_that_key(
    storage_with_single_edge: Storage,
) -> None:
    added = storage_with_single_edge.add_edge("1", "2", "T", key=5)

    assert added == ("1", "2", "T", 5)
    assert list(storage_with_single_edge.edges()) == [
        ("1", "2", "T", 0),
        ("1", "2", "T", 5),
    ]
    # The smallest free edge key is still 1.
    assert storage_with_single_edge.add_edge("1", "2", "T") == ("1", "2", "T", 1)


def test_storage_add_edge_with_held_key_keeps_storage_unchanged(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "w", 1)

    held = storage_with_single_edge.add_edge("1", "2", "T", 0)

    assert held == ("1", "2", "T", 0)
    assert list(storage_with_single_edge.edges()) == [("1", "2", "T", 0)]
    assert storage_with_single_edge.edge_properties(held) == {"w": 1}


@pytest.mark.parametrize(
    "nodes,key,missing",
    [
        (["2"], None, "1"),  # source missing, no edge key
        (["1"], None, "2"),  # target missing, no edge key
        ([], None, "1"),  # both missing: the source is named
        (["1"], 0, "2"),  # target missing, explicit edge key
    ],
)
def test_storage_add_edge_missing_endpoint_raises_node_not_found(
    storage: Storage, nodes: list[str], key: int | None, missing: str
) -> None:
    for nid in nodes:
        storage.add_node(nid)

    with pytest.raises(NodeNotFoundError) as raised:
        storage.add_edge("1", "2", "T", key)

    assert raised.value.node_id == missing
    assert list(storage.edges()) == []
    assert list(storage.nodes()) == nodes


def test_storage_add_edge_different_types_adds_parallel_edges(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.add_edge("1", "2", "U") == ("1", "2", "U", 0)
    assert list(storage_with_single_edge.edges()) == [
        ("1", "2", "T", 0),
        ("1", "2", "U", 0),
    ]


def test_storage_add_edge_non_string_components_stores_strings(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    raw: Any = (1, 2, 3, "4")

    assert storage.add_edge(*raw) == ("1", "2", "3", 4)
    assert storage.add_edge(1, 2, 3) == ("1", "2", "3", 0)  # type: ignore[arg-type]
    assert list(storage.edges()) == [("1", "2", "3", 4), ("1", "2", "3", 0)]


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
    storage_with_single_edge.add_edge("1", "2", "U")

    assert list(storage_with_single_edge.successors("1")) == ["2", "2"]


# Properties of nodes


def test_storage_set_node_properties_merges_and_overwrites(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_properties("1", {"a": 1, "b": 2})

    storage.set_node_properties("1", {"b": 3, "c": 4})

    assert storage.node_properties("1") == {"a": 1, "b": 3, "c": 4}


def test_storage_set_node_properties_empty_dict_keeps_properties(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_properties("1", {"a": 1})

    storage.set_node_properties("1", {})

    assert storage.node_properties("1") == {"a": 1}


def test_storage_set_node_properties_non_string_key_stores_string(
    storage: Storage,
) -> None:
    storage.add_node("1")
    raw: Any = {7: "x"}

    storage.set_node_properties("1", raw)

    assert storage.node_properties("1") == {"7": "x"}


def test_storage_single_property_methods_non_string_key_use_string(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    eid = ("1", "2", "T", 0)
    name: Any = 7

    storage.set_node_property("1", name, "x")
    storage.set_edge_property(eid, name, "y")

    assert storage.node_properties("1") == {"7": "x"}
    assert storage.node_property("1", name) == "x"
    assert storage.node_property("1", "7") == "x"
    assert storage.edge_properties(eid) == {"7": "y"}
    assert storage.edge_property(eid, name) == "y"
    assert storage.edge_property(eid, "7") == "y"


def test_storage_set_edge_properties_non_string_key_stores_string(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T", 0)
    raw: Any = {7: "x"}

    storage_with_single_edge.set_edge_properties(eid, raw)

    assert storage_with_single_edge.edge_properties(eid) == {"7": "x"}


def test_storage_set_properties_keys_equal_as_strings_keep_last_value(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    eid = ("1", "2", "T", 0)
    raw: Any = {7: 1, "7": "2"}

    storage.set_node_properties("1", raw)
    storage.set_edge_properties(eid, raw)

    assert storage.node_properties("1") == {"7": "2"}
    assert storage.edge_properties(eid) == {"7": "2"}


def test_storage_node_properties_returns_copy(
    storage: Storage,
) -> None:
    storage.add_node("1")

    storage.node_properties("1")["a"] = 1

    assert storage.node_properties("1") == {}


def test_storage_set_node_property_existing_node_sets_value(
    storage: Storage,
) -> None:
    storage.add_node("1")

    storage.set_node_property("1", "name", "main")

    assert storage.node_property("1", "name") == "main"


def test_storage_node_property_absent_key_returns_none(storage: Storage) -> None:
    storage.add_node("1")
    storage.set_node_property("1", "name", "main")

    assert storage.node_property("1", "absent") is None


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.node_properties("9"),  # read every property
        lambda s: s.node_property("9", "name"),  # read one property
        lambda s: s.set_node_properties("9", {"a": 1}),  # merge properties
        lambda s: s.set_node_property("9", "a", 1),  # set one property
    ],
)
def test_storage_node_property_methods_missing_node_raise_node_not_found(
    storage: Storage, call: Callable[[Storage], Any]
) -> None:
    storage.add_node("1")

    with pytest.raises(NodeNotFoundError) as raised:
        call(storage)

    assert raised.value.node_id == "9"
    assert list(storage.nodes()) == ["1"]


# Properties of edges


def test_storage_set_edge_properties_merges_and_overwrites(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_properties(eid, {"a": 1, "b": 2})

    storage_with_single_edge.set_edge_properties(eid, {"b": 3})

    assert storage_with_single_edge.edge_properties(eid) == {"a": 1, "b": 3}


def test_storage_set_edge_properties_empty_dict_keeps_properties(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_properties(eid, {"a": 1})

    storage_with_single_edge.set_edge_properties(eid, {})

    assert storage_with_single_edge.edge_properties(eid) == {"a": 1}


def test_storage_edge_properties_returns_copy(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    storage_with_single_edge.edge_properties(eid)["a"] = 1

    assert storage_with_single_edge.edge_properties(eid) == {}


def test_storage_set_edge_property_existing_edge_sets_value(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    storage_with_single_edge.set_edge_property(eid, "w", 0.5)

    assert storage_with_single_edge.edge_property(eid, "w") == 0.5


def test_storage_edge_property_absent_key_returns_none(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "w", 1)

    assert storage_with_single_edge.edge_property(("1", "2", "T"), "absent") is None


@pytest.mark.parametrize(
    "call",
    [
        lambda s, e: s.edge_properties(e),  # read every property
        lambda s, e: s.edge_property(e, "w"),  # read one property
        lambda s, e: s.set_edge_properties(e, {"a": 1}),  # merge properties
        lambda s, e: s.set_edge_property(e, "a", 1),  # set one property
    ],
)
@pytest.mark.parametrize(
    "eid,key",
    [
        (("1", "2", "U"), 0),  # other edge type, 3-tuple
        (("1", "2", "T", 1), 1),  # held triple, other edge key
        (("8", "9", "T", 0), 0),  # endpoints that are not nodes
    ],
)
def test_storage_edge_property_methods_missing_edge_raise_edge_not_found(
    storage_with_single_edge: Storage,
    call: Callable[[Storage, tuple[Any, ...]], Any],
    eid: tuple[Any, ...],
    key: int,
) -> None:
    with pytest.raises(EdgeNotFoundError) as raised:
        call(storage_with_single_edge, eid)

    assert raised.value.edge_type == eid[2]
    assert raised.value.key == key
    assert list(storage_with_single_edge.edges()) == [("1", "2", "T", 0)]


# Removal


def test_storage_remove_node_existing_node_returns_true(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_property("1", "a", 1)

    assert storage.remove_node("1") is True
    assert storage.contains_node("1") is False
    storage.add_node("1")
    assert storage.node_properties("1") == {}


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

    assert list(storage_with_single_edge.edges()) == []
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
    storage: Storage, edges: list[tuple[str, str, str]], removed: str
) -> None:
    for node in ("1", "2"):
        storage.add_node(node)
    for eid in edges:
        storage.add_edge(*eid)

    storage.remove_node(removed)

    for node in storage.nodes():
        assert list(storage.out_edges(node)) == []
        assert list(storage.in_edges(node)) == []
        assert list(storage.successors(node)) == []
        assert list(storage.predecessors(node)) == []


def test_storage_remove_node_keeps_unrelated_edge_of_other_endpoint(
    storage: Storage,
) -> None:
    for node in ("1", "2", "3"):
        storage.add_node(node)
    storage.add_edge("1", "2", "T")
    storage.add_edge("3", "2", "U")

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
    storage_with_single_edge.add_edge("1", "2", "U")

    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert list(storage_with_single_edge.edges()) == [("1", "2", "U", 0)]
    assert list(storage_with_single_edge.out_edges("1")) == [("1", "2", "U", 0)]


# Contents


def test_storage_nodes_returns_insertion_order(storage: Storage) -> None:
    for nid in ("b", "a", "c"):
        storage.add_node(nid)

    assert list(storage.nodes()) == ["b", "a", "c"]


def test_storage_edges_returns_insertion_order(
    three_edge_storage: Storage,
) -> None:
    assert list(three_edge_storage.edges()) == [
        ("1", "2", "A", 0),
        ("1", "3", "B", 0),
        ("3", "2", "A", 0),
    ]


def _swap_node(storage: Storage) -> None:
    storage.remove_node("3")
    storage.add_node("9")


def _swap_edge(storage: Storage) -> None:
    storage.remove_edge(list(storage.edges())[-1])
    storage.add_edge("2", "1", "C")


@pytest.mark.parametrize("layer", ["three_edge_storage", "based_storage"])
@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_node("9"),  # a node is added
        lambda s: s.remove_node("3"),  # a node is removed
        _swap_node,  # one removed, one added: same node count
    ],
)
def test_storage_nodes_node_change_while_iterating_raises_on_next_item(
    request: pytest.FixtureRequest, layer: str, change: Callable[[Storage], Any]
) -> None:
    storage: Storage = request.getfixturevalue(layer)
    nodes = iter(storage.nodes())
    assert next(nodes) == "1"

    change(storage)

    with pytest.raises(RuntimeError):
        next(nodes)


@pytest.mark.parametrize("layer", ["three_edge_storage", "based_storage"])
@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_edge("2", "1", "C"),  # an edge is added
        lambda s: s.remove_edge(list(s.edges())[-1]),  # an edge is removed
        _swap_edge,  # one removed, one added: same edge count
    ],
)
def test_storage_edges_edge_change_while_iterating_raises_on_next_item(
    request: pytest.FixtureRequest, layer: str, change: Callable[[Storage], Any]
) -> None:
    storage: Storage = request.getfixturevalue(layer)
    edges = iter(storage.edges())
    assert next(edges) == ("1", "2", "A", 0)

    change(storage)

    with pytest.raises(RuntimeError):
        next(edges)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_edge("1", "3", "B"),  # an edge is added
        lambda s: s.remove_edge(("1", "2", "A")),  # an edge is removed
    ],
)
def test_storage_nodes_edge_change_while_iterating_raises_on_next_item(
    three_edge_storage: Storage, change: Callable[[Storage], Any]
) -> None:
    nodes = iter(three_edge_storage.nodes())
    assert next(nodes) == "1"

    change(three_edge_storage)

    with pytest.raises(RuntimeError):
        next(nodes)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_node("5"),  # a node is added
        lambda s: s.remove_node("4"),  # a node without edges is removed
    ],
)
def test_storage_edges_node_change_while_iterating_raises_on_next_item(
    three_edge_storage: Storage, change: Callable[[Storage], Any]
) -> None:
    three_edge_storage.add_node("4")
    edges = iter(three_edge_storage.edges())
    assert next(edges) == ("1", "2", "A", 0)

    change(three_edge_storage)

    with pytest.raises(RuntimeError):
        next(edges)


def test_storage_iteration_continues_after_calls_that_change_no_structure(
    three_edge_storage: Storage,
) -> None:
    storage = three_edge_storage
    nodes, edges = iter(storage.nodes()), iter(storage.edges())
    first_node, first_edge = next(nodes), next(edges)

    storage.set_node_property("1", "a", 1)
    storage.set_edge_properties(first_edge, {"a": 1})
    assert storage.add_node("1") is False
    assert storage.add_edge("1", "2", "A", 0) == first_edge
    assert storage.remove_node("9") is False
    assert storage.remove_edge(("9", "9", "A")) is False

    assert [first_node, *nodes] == ["1", "2", "3"]
    assert [first_edge, *edges] == [
        ("1", "2", "A", 0),
        ("1", "3", "B", 0),
        ("3", "2", "A", 0),
    ]


def test_storage_repr_reports_node_and_edge_counts(
    storage_with_single_edge: Storage,
) -> None:
    assert repr(storage_with_single_edge) == "MultiDiGraph(nodes=2, edges=1)"


# Edge keys


def test_storage_remove_edge_keeps_other_edge_keys(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.add_edge("1", "2", "T")

    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert list(storage_with_single_edge.edges()) == [("1", "2", "T", 1)]


def test_storage_self_loop_listed_once_each_way(storage: Storage) -> None:
    storage.add_node("1")
    storage.add_edge("1", "1", "L")

    assert list(storage.out_edges("1")) == [("1", "1", "L", 0)]
    assert list(storage.in_edges("1")) == [("1", "1", "L", 0)]


def test_storage_counts_follow_changes(storage_with_single_edge: Storage) -> None:
    storage_with_single_edge.add_node("3")
    storage_with_single_edge.add_edge("2", "3", "T")
    storage_with_single_edge.remove_node("1")

    assert storage_with_single_edge.node_count() == 2
    assert storage_with_single_edge.edge_count() == 1


# Base layer


def test_storage_base_layer_reads_nodes_edges_and_props(
    based_storage: Storage,
) -> None:
    assert list(based_storage.nodes()) == ["1", "2", "3"]
    assert list(based_storage.edges()) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
        ("2", "3", "B", 0),
    ]
    assert based_storage.node_properties("1") == {"name": "a"}
    assert based_storage.node_properties("3") == {}
    assert based_storage.node_property("1", "name") == "a"
    assert based_storage.node_property("3", "name") is None
    assert based_storage.edge_property(("1", "2", "A", 1), "w") == 2
    assert based_storage.edge_property(("2", "3", "B"), "w") is None
    assert based_storage.edge_properties(("1", "2", "A")) == {"w": 1}
    assert list(based_storage.in_edges("2")) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
    ]
    assert list(based_storage.predecessors("3")) == ["2"]
    assert repr(based_storage) == "MultiDiGraph(nodes=3, edges=3)"


def test_storage_base_layer_elements_count_as_held(
    based_storage: Storage,
) -> None:
    assert based_storage.add_node("1") is False
    assert based_storage.add_edge("1", "2", "A", 1) == ("1", "2", "A", 1)
    assert based_storage.edge_count() == 3
    assert based_storage.edge_properties(("1", "2", "A", 1)) == {"w": 2}
    assert based_storage.contains_edge(("1", "2", "A", 2)) is False
    assert based_storage.contains_edge(("9", "2", "A")) is False


def test_storage_base_layer_merges_added_elements_after_base(
    based_storage: Storage,
) -> None:
    based_storage.add_node("4")
    based_storage.add_edge("1", "4", "C")
    based_storage.add_edge("4", "2", "C")

    assert list(based_storage.nodes()) == ["1", "2", "3", "4"]
    assert list(based_storage.out_edges("1"))[-1] == ("1", "4", "C", 0)
    assert list(based_storage.in_edges("2"))[-1] == ("4", "2", "C", 0)
    assert list(based_storage.edges())[-2:] == [
        ("1", "4", "C", 0),
        ("4", "2", "C", 0),
    ]
    assert based_storage.add_edge("1", "2", "A") == ("1", "2", "A", 2)


def test_storage_base_layer_property_write_copies_on_write(
    based_storage: Storage,
) -> None:
    based_storage.set_node_property("1", "line", 7)
    based_storage.set_edge_properties(("1", "2", "A", 1), {"w": 5})

    assert based_storage.node_properties("1") == {"name": "a", "line": 7}
    assert based_storage.node_property("1", "line") == 7
    assert based_storage.node_property("2", "line") is None
    assert based_storage.edge_properties(("1", "2", "A", 1)) == {"w": 5}
    assert based_storage.edge_property(("1", "2", "A", 1), "w") == 5
    assert based_storage.edge_property(("1", "2", "A", 0), "w") == 1


def test_storage_base_layer_remove_node_cascades_to_edges(
    based_storage: Storage,
) -> None:
    assert based_storage.remove_node("2") is True

    assert based_storage.contains_node("2") is False
    with pytest.raises(NodeNotFoundError):
        based_storage.node_properties("2")
    assert list(based_storage.edges()) == []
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
    with pytest.raises(EdgeNotFoundError):
        based_storage.set_edge_property(("1", "2", "A", 0), "w", 9)


def test_storage_loaded_file_readded_node_holds_only_new_edge(
    data_dir: Path,
) -> None:
    # The file holds the nodes 1 and 2 and the edge (1, 2, T, 0) with
    # the property k.
    storage = load_storage(data_dir / "load_storage_json_populates" / "graph.json")
    storage.set_edge_property(("1", "2", "T"), "k", "w")
    storage.add_edge("1", "2", "T")
    storage.add_edge("2", "1", "T")
    storage.add_edge("2", "2", "L")

    storage.remove_node("2")
    storage.add_node("2")
    added = storage.add_edge("1", "2", "T")

    assert added == ("1", "2", "T", 0)
    assert storage.edge_properties(added) == {}
    assert list(storage.edges()) == [added]
    assert list(storage.out_edges("1")) == [added]
    assert list(storage.in_edges("2")) == [added]
    assert list(storage.out_edges("2")) == []
    assert list(storage.in_edges("1")) == []
    assert storage.node_properties("2") == {}


@pytest.mark.xfail(
    strict=True,
    reason="after its last item, nodes ends with StopIteration when an edge "
    "changed, and edges when a node changed",
)
@pytest.mark.parametrize(
    "listing,change",
    [
        ("nodes", lambda s: s.remove_edge(("3", "2", "A"))),  # an edge is removed
        ("edges", lambda s: s.add_node("9")),  # a node is added
    ],
)
def test_storage_change_after_last_item_raises_on_next_item(
    three_edge_storage: Storage, listing: str, change: Callable[[Storage], Any]
) -> None:
    items = iter(getattr(three_edge_storage, listing)())
    for _ in range(3):
        next(items)

    change(three_edge_storage)

    with pytest.raises(RuntimeError):
        next(items)
