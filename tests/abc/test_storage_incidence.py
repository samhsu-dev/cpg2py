"""Tests of the incidence of a Storage graph
(cpg2py._abc._storage_reads).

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
test_storage_self_loop_listed_once_each_way:
    A self-loop appears once in out_edges and once in in_edges.
"""

from __future__ import annotations

import pytest

from cpg2py._abc import Storage
from cpg2py._abc.storage import EdgeId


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


def test_storage_self_loop_listed_once_each_way(storage: Storage) -> None:
    storage.add_node("1")
    storage.add_edge("1", "1", "L")

    assert list(storage.out_edges("1")) == [("1", "1", "L", 0)]
    assert list(storage.in_edges("1")) == [("1", "1", "L", 0)]
