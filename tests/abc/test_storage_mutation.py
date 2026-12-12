"""Tests of removal from a Storage graph (cpg2py._abc.storage).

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
test_storage_remove_edge_keeps_other_edge_keys:
    Removing one parallel edge leaves the key of the other.
"""

from __future__ import annotations

import pytest

from cpg2py._abc import Storage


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


# Edge keys


def test_storage_remove_edge_keeps_other_edge_keys(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.add_edge("1", "2", "T")

    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert list(storage_with_single_edge.edges()) == [("1", "2", "T", 1)]
