"""Tests of the structure of a Storage graph (cpg2py._abc.storage).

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
    Each component of an edge identifier goes through str(), and a
    decimal text gives the edge key.
test_storage_contains_edge_returns_membership:
    contains_edge tells present edges from missing ones.
test_storage_nodes_returns_insertion_order:
    nodes lists the node identifiers in insertion order.
test_storage_edges_returns_insertion_order:
    edges lists the edge identifiers in insertion order.
test_storage_repr_reports_node_and_edge_counts:
    repr gives MultiDiGraph(nodes=<n>, edges=<m>).
test_storage_counts_follow_changes:
    node_count and edge_count follow additions and removals.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import NodeNotFoundError
from cpg2py._abc import Storage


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


def test_storage_repr_reports_node_and_edge_counts(
    storage_with_single_edge: Storage,
) -> None:
    assert repr(storage_with_single_edge) == "MultiDiGraph(nodes=2, edges=1)"


def test_storage_counts_follow_changes(storage_with_single_edge: Storage) -> None:
    storage_with_single_edge.add_node("3")
    storage_with_single_edge.add_edge("2", "3", "T")
    storage_with_single_edge.remove_node("1")

    assert storage_with_single_edge.node_count() == 2
    assert storage_with_single_edge.edge_count() == 1
