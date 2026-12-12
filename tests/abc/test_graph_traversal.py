"""Tests of GraphQuerier breadth-first traversal (cpg2py._abc.graph).

test_graph_querier_descendants_returns_breadth_first_order:
    Descendants come level by level, a node reachable by two paths
    once, and never include the source.
test_graph_querier_descendants_cycle_terminates_without_source:
    A cycle through the source ends and omits the source.
test_graph_querier_descendants_leaf_returns_empty:
    A node with no outgoing edge has no descendants.
test_graph_querier_descendants_condition_limits_traversal:
    Only edges accepted by the condition are followed.
test_graph_querier_ancestors_returns_breadth_first_order:
    Ancestors follow incoming edges level by level.
test_graph_querier_ancestors_root_returns_empty:
    A node with no incoming edge has no ancestors.
test_graph_querier_ancestors_condition_limits_traversal:
    Only edges accepted by the condition are followed.
test_graph_querier_descendants_max_depth_limits_distance:
    max_depth k yields the nodes at distance 1 to k; None is no limit.
test_graph_querier_ancestors_max_depth_limits_distance:
    The depth limit applies to the reverse search as well.
test_graph_querier_max_depth_counts_the_shortest_path:
    A node two edges away by one path and one by another is at
    distance 1.
test_graph_querier_negative_max_depth_raises_value_error_at_call:
    A negative max_depth raises ValueError before any iteration.
"""

from __future__ import annotations

import pytest

from cpg2py._abc import (
    EdgeQuerier,
    GraphQuerier,
    NodeQuerier,
    Storage,
)


class _Graph(GraphQuerier[NodeQuerier, EdgeQuerier]):
    """Concrete querier over the node and edge base classes."""

    def node(self, node_id: str) -> NodeQuerier:
        return NodeQuerier(self.storage, node_id)

    def edge(
        self, source: str, target: str, edge_type: str, key: int = 0
    ) -> EdgeQuerier:
        return EdgeQuerier(self.storage, source, target, edge_type, key)


def _ids(nodes: object) -> list[str]:
    return [n.node_id for n in nodes]


@pytest.fixture
def tree(tree_storage: Storage) -> _Graph:
    return _Graph(tree_storage)


@pytest.fixture
def chain_storage(storage: Storage) -> Storage:
    """Chain 1->2->3->4->5 of edges of type T."""
    for nid in ("1", "2", "3", "4", "5"):
        storage.add_node(nid)
    for src, dst in (("1", "2"), ("2", "3"), ("3", "4"), ("4", "5")):
        storage.add_edge(src, dst, "T")
    return storage


def test_graph_querier_descendants_returns_breadth_first_order(
    tree: _Graph,
) -> None:
    found = tree.descendants(tree.node("1"))

    assert _ids(found) == ["2", "3", "4", "5"]


def test_graph_querier_descendants_cycle_terminates_without_source(
    tree_storage: Storage,
) -> None:
    tree_storage.add_edge("4", "1", "T")
    graph = _Graph(tree_storage)

    found = graph.descendants(graph.node("1"))

    assert _ids(found) == ["2", "3", "4", "5"]


def test_graph_querier_descendants_leaf_returns_empty(
    tree: _Graph,
) -> None:
    assert _ids(tree.descendants(tree.node("5"))) == []


def test_graph_querier_descendants_condition_limits_traversal(
    tree: _Graph,
) -> None:
    only_t = tree.descendants(
        tree.node("1"),
        lambda e: e.edge_type == "T",
    )

    assert _ids(only_t) == ["2", "3", "4"]


def test_graph_querier_ancestors_returns_breadth_first_order(
    tree: _Graph,
) -> None:
    found = tree.ancestors(tree.node("4"))

    assert _ids(found) == ["2", "3", "1"]


def test_graph_querier_ancestors_root_returns_empty(tree: _Graph) -> None:
    assert _ids(tree.ancestors(tree.node("1"))) == []


def test_graph_querier_ancestors_condition_limits_traversal(
    tree: _Graph,
) -> None:
    only_u = tree.ancestors(
        tree.node("5"),
        lambda e: e.edge_type == "U",
    )

    assert _ids(only_u) == ["2"]


@pytest.mark.parametrize(
    "max_depth,expected",
    [
        (None, ["2", "3", "4", "5"]),  # no limit
        (0, []),  # zero: nothing
        (1, ["2"]),  # distance 1
        (2, ["2", "3"]),  # distance 1 and 2
        (4, ["2", "3", "4", "5"]),  # the chain length
        (9, ["2", "3", "4", "5"]),  # limit beyond the chain length
    ],
)
def test_graph_querier_descendants_max_depth_limits_distance(
    chain_storage: Storage, max_depth: int | None, expected: list[str]
) -> None:
    graph = _Graph(chain_storage)

    found = graph.descendants(graph.node("1"), max_depth=max_depth)

    assert _ids(found) == expected


@pytest.mark.parametrize(
    "max_depth,expected",
    [
        (None, ["4", "3", "2", "1"]),  # no limit
        (0, []),  # zero: nothing
        (1, ["4"]),  # distance 1
        (2, ["4", "3"]),  # distance 1 and 2
    ],
)
def test_graph_querier_ancestors_max_depth_limits_distance(
    chain_storage: Storage, max_depth: int | None, expected: list[str]
) -> None:
    graph = _Graph(chain_storage)

    found = graph.ancestors(graph.node("5"), max_depth=max_depth)

    assert _ids(found) == expected


def test_graph_querier_max_depth_counts_the_shortest_path(
    chain_storage: Storage,
) -> None:
    chain_storage.add_edge("1", "3", "T")
    graph = _Graph(chain_storage)

    found = graph.descendants(graph.node("1"), max_depth=1)

    assert _ids(found) == ["2", "3"]


@pytest.mark.parametrize("method", ["descendants", "ancestors"])
def test_graph_querier_negative_max_depth_raises_value_error_at_call(
    tree: _Graph, method: str
) -> None:
    with pytest.raises(ValueError, match="max_depth"):
        getattr(tree, method)(tree.node("1"), max_depth=-1)
