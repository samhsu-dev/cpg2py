"""Tests of GraphQuerier adjacency queries (cpg2py._abc.graph).

test_graph_querier_successors_yields_targets_of_accepted_out_edges:
    successors yields the target of each accepted outgoing edge.
test_graph_querier_predecessors_yields_sources_of_accepted_in_edges:
    predecessors yields the source of each accepted incoming edge.
test_graph_querier_self_loop_parallel_edges_and_cycle_traversal:
    With a self-loop, two parallel edges and a cycle, successors and
    predecessors yield one node per edge, and descendants and
    ancestors yield each other node once within the depth limit.
test_graph_querier_removed_start_node_has_no_neighbours:
    successors, predecessors, descendants and ancestors of a removed
    node yield nothing.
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


@pytest.mark.parametrize(
    "nid,edge_type,expected",
    [
        ("1", None, ["2", "3"]),  # all outgoing edges
        ("2", "U", ["5"]),  # condition selects one edge
        ("2", "none", []),  # condition accepts no edge
        ("4", None, []),  # no outgoing edge
    ],
)
def test_graph_querier_successors_yields_targets_of_accepted_out_edges(
    tree: _Graph, nid: str, edge_type: str | None, expected: list[str]
) -> None:
    if edge_type is None:
        found = tree.successors(tree.node(nid))
    else:
        found = tree.successors(
            tree.node(nid),
            lambda e: e.edge_type == edge_type,
        )

    assert _ids(found) == expected


@pytest.mark.parametrize(
    "nid,edge_type,expected",
    [
        ("4", None, ["2", "3"]),  # all incoming edges
        ("5", "U", ["2"]),  # condition selects one edge
        ("5", "T", []),  # condition accepts no edge
        ("1", None, []),  # no incoming edge
    ],
)
def test_graph_querier_predecessors_yields_sources_of_accepted_in_edges(
    tree: _Graph, nid: str, edge_type: str | None, expected: list[str]
) -> None:
    if edge_type is None:
        found = tree.predecessors(tree.node(nid))
    else:
        found = tree.predecessors(
            tree.node(nid),
            lambda e: e.edge_type == edge_type,
        )

    assert _ids(found) == expected


def test_graph_querier_self_loop_parallel_edges_and_cycle_traversal(
    storage: Storage,
) -> None:
    for nid in ("1", "2", "3"):
        storage.add_node(nid)
    for src, dst in (("1", "1"), ("1", "2"), ("1", "2"), ("2", "3"), ("3", "1")):
        storage.add_edge(src, dst, "T")
    graph = _Graph(storage)
    one = graph.node("1")

    assert _ids(graph.successors(one)) == ["1", "2", "2"]
    assert _ids(graph.predecessors(one)) == ["1", "3"]
    assert _ids(graph.descendants(one)) == ["2", "3"]
    assert _ids(graph.ancestors(one)) == ["3", "2"]
    assert _ids(graph.descendants(one, max_depth=0)) == []
    assert _ids(graph.descendants(one, max_depth=1)) == ["2"]
    assert _ids(graph.ancestors(one, max_depth=1)) == ["3"]


@pytest.mark.parametrize(
    "method", ["successors", "predecessors", "descendants", "ancestors"]
)
def test_graph_querier_removed_start_node_has_no_neighbours(
    tree_storage: Storage, tree: _Graph, method: str
) -> None:
    two = tree.node("2")

    tree_storage.remove_node("2")

    assert _ids(getattr(tree, method)(two)) == []
