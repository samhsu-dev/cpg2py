"""Fixtures of the tests of tests/abc."""

from __future__ import annotations

import pytest

from cpg2py._abc import EdgeQuerier, GraphQuerier, NodeQuerier, Storage


class _Graph(GraphQuerier[NodeQuerier, EdgeQuerier]):
    """Concrete querier over the node and edge base classes."""

    def node(self, node_id: str) -> NodeQuerier:
        return NodeQuerier(self.storage, node_id)

    def edge(
        self, source: str, target: str, edge_type: str, key: int = 0
    ) -> EdgeQuerier:
        return EdgeQuerier(self.storage, source, target, edge_type, key)


@pytest.fixture
def graph_type() -> type[GraphQuerier[NodeQuerier, EdgeQuerier]]:
    """The concrete querier over the node and edge base classes."""
    return _Graph


@pytest.fixture
def tree(tree_storage: Storage) -> GraphQuerier[NodeQuerier, EdgeQuerier]:
    """The concrete querier over tree_storage."""
    return _Graph(tree_storage)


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


@pytest.fixture
def tree_storage(storage: Storage) -> Storage:
    """Edges 1->2, 1->3, 2->4 and 3->4 of type T, 2->5 of type U."""
    for nid in ("1", "2", "3", "4", "5"):
        storage.add_node(nid)
    for eid in (
        ("1", "2", "T"),
        ("1", "3", "T"),
        ("2", "4", "T"),
        ("3", "4", "T"),
        ("2", "5", "U"),
    ):
        storage.add_edge(*eid)
    return storage
