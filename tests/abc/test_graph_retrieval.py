"""Tests of GraphQuerier node and edge retrieval (cpg2py._abc.graph).

test_graph_querier_instantiation_raises_type_error:
    The class is abstract: node and edge have no implementation.
test_graph_querier_storage_returns_constructor_storage:
    storage returns the storage given to the constructor.
test_graph_querier_nodes_default_yields_all_in_insertion_order:
    Without a condition nodes yields every node in order.
test_graph_querier_nodes_condition_yields_accepted_nodes:
    nodes yields only the nodes the condition accepts.
test_graph_querier_node_error_propagates_from_every_caller:
    An exception from node() leaves nodes, successors, predecessors,
    descendants and ancestors.
test_graph_querier_edge_error_propagates_from_every_caller:
    An exception from edge() leaves edges, successors and
    predecessors.
test_graph_querier_first_node_returns_first_accepted_node:
    first_node returns the first accepted node, or None.
test_graph_querier_edges_default_yields_all_in_insertion_order:
    Without a condition edges yields every edge in order.
test_graph_querier_parallel_edges_pass_their_edge_keys:
    edges, successors and predecessors pass the edge key of each
    parallel edge.
test_graph_querier_edges_condition_yields_accepted_edges:
    edges yields only the edges the condition accepts.
test_graph_querier_conditions_are_accepted_by_keyword_where:
    Every query takes its condition as the keyword where.
test_graph_querier_generators_read_storage_when_iterated:
    nodes, edges, successors and descendants created before a node
    and an edge are added yield them when iterated afterwards.
test_graph_querier_first_node_stops_at_first_accepted_node:
    first_node calls the condition on no node after the accepted one.
"""

from __future__ import annotations

from typing import Callable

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


class _NodeRaisingGraph(_Graph):
    """Querier whose node() raises for the node 3."""

    def node(self, node_id: str) -> NodeQuerier:
        if node_id == "3":
            raise RuntimeError(node_id)
        return super().node(node_id)


class _EdgeRaisingGraph(_Graph):
    """Querier whose edge() raises for every edge."""

    def edge(
        self, source: str, target: str, edge_type: str, key: int = 0
    ) -> EdgeQuerier:
        raise RuntimeError(edge_type)


def _ids(nodes: object) -> list[str]:
    return [n.node_id for n in nodes]


@pytest.fixture
def tree(tree_storage: Storage) -> _Graph:
    return _Graph(tree_storage)


def test_graph_querier_instantiation_raises_type_error(
    storage: Storage,
) -> None:
    with pytest.raises(TypeError):
        GraphQuerier(storage)


def test_graph_querier_storage_returns_constructor_storage(storage: Storage) -> None:
    assert _Graph(storage).storage is storage


def test_graph_querier_nodes_default_yields_all_in_insertion_order(
    tree: _Graph,
) -> None:
    assert _ids(tree.nodes()) == ["1", "2", "3", "4", "5"]


def test_graph_querier_nodes_condition_yields_accepted_nodes(
    tree: _Graph,
) -> None:
    assert _ids(tree.nodes(lambda n: int(n.node_id) % 2 == 0)) == ["2", "4"]
    assert _ids(tree.nodes(lambda n: False)) == []


@pytest.mark.parametrize(
    "query",
    [
        lambda g: g.nodes(),  # node 3 is in the storage
        lambda g: g.successors(g.node("1")),  # node 3 is a target
        lambda g: g.predecessors(g.node("4")),  # node 3 is a source
        lambda g: g.descendants(g.node("1")),  # node 3 is reachable
        lambda g: g.ancestors(g.node("4")),  # node 3 is reachable
    ],
)
def test_graph_querier_node_error_propagates_from_every_caller(
    tree_storage: Storage, query: Callable[[_Graph], object]
) -> None:
    graph = _NodeRaisingGraph(tree_storage)

    with pytest.raises(RuntimeError):
        list(query(graph))


@pytest.mark.parametrize(
    "query",
    [
        lambda g: g.edges(),
        lambda g: g.successors(g.node("1")),
        lambda g: g.predecessors(g.node("4")),
    ],
)
def test_graph_querier_edge_error_propagates_from_every_caller(
    tree_storage: Storage, query: Callable[[_Graph], object]
) -> None:
    graph = _EdgeRaisingGraph(tree_storage)

    with pytest.raises(RuntimeError):
        list(query(graph))


@pytest.mark.parametrize(
    "condition,expected",
    [
        (None, "1"),  # no condition: the first node
        (lambda n: n.node_id in ("4", "5"), "4"),  # first of several
        (lambda n: n.node_id == "5", "5"),  # only the last matches
        (lambda n: False, None),  # no match
    ],
)
def test_graph_querier_first_node_returns_first_accepted_node(
    tree: _Graph,
    condition: Callable[[NodeQuerier], bool] | None,
    expected: str | None,
) -> None:
    found = tree.first_node() if condition is None else tree.first_node(condition)

    assert (found.node_id if found else None) == expected


def test_graph_querier_edges_default_yields_all_in_insertion_order(
    tree: _Graph,
) -> None:
    assert [e.edge_id for e in tree.edges()] == [
        ("1", "2", "T", 0),
        ("1", "3", "T", 0),
        ("2", "4", "T", 0),
        ("3", "4", "T", 0),
        ("2", "5", "U", 0),
    ]


def test_graph_querier_parallel_edges_pass_their_edge_keys(
    tree_storage: Storage, tree: _Graph
) -> None:
    eid = tree_storage.add_edge("1", "2", "T")
    tree_storage.set_edge_property(eid, "w", 1)

    assert [e.edge_key for e in tree.edges(lambda e: e.source_id == "1")] == [
        0,
        0,
        1,
    ]
    assert _ids(
        tree.successors(tree.node("1"), lambda e: e.get_property("w") == 1)
    ) == ["2"]
    assert _ids(tree.predecessors(tree.node("2"), lambda e: e.edge_key == 1)) == ["1"]


@pytest.mark.parametrize(
    "edge_type,expected",
    [
        ("U", [("2", "5", "U", 0)]),  # one edge type
        ("none", []),  # no edge accepted
    ],
)
def test_graph_querier_edges_condition_yields_accepted_edges(
    tree: _Graph, edge_type: str, expected: list[tuple[str, str, str, int]]
) -> None:
    accepted = tree.edges(lambda e: e.edge_type == edge_type)

    assert [e.edge_id for e in accepted] == expected


def test_graph_querier_conditions_are_accepted_by_keyword_where(
    tree: _Graph,
) -> None:
    def is_u(edge: EdgeQuerier) -> bool:
        return edge.edge_type == "U"

    def is_five(node: NodeQuerier) -> bool:
        return node.node_id == "5"

    two, five = tree.node("2"), tree.node("5")

    assert _ids(tree.nodes(where=is_five)) == ["5"]
    assert _ids([tree.first_node(where=is_five)]) == ["5"]
    assert [e.edge_id for e in tree.edges(where=is_u)] == [("2", "5", "U", 0)]
    assert _ids(tree.successors(two, where=is_u)) == ["5"]
    assert _ids(tree.predecessors(five, where=is_u)) == ["2"]
    assert _ids(tree.descendants(two, where=is_u)) == ["5"]
    assert _ids(tree.ancestors(five, where=is_u)) == ["2"]


def test_graph_querier_generators_read_storage_when_iterated(
    tree_storage: Storage, tree: _Graph
) -> None:
    five = tree.node("5")
    nodes, edges = tree.nodes(), tree.edges()
    successors, descendants = tree.successors(five), tree.descendants(five)

    tree_storage.add_node("6")
    tree_storage.add_edge("5", "6", "T")

    assert _ids(nodes) == ["1", "2", "3", "4", "5", "6"]
    assert [e.edge_id for e in edges][-1] == ("5", "6", "T", 0)
    assert _ids(successors) == ["6"]
    assert _ids(descendants) == ["6"]


def test_graph_querier_first_node_stops_at_first_accepted_node(
    tree: _Graph,
) -> None:
    seen: list[str] = []

    def is_two(node: NodeQuerier) -> bool:
        seen.append(node.node_id)
        return node.node_id == "2"

    found = tree.first_node(is_two)

    assert found is not None and found.node_id == "2"
    assert seen == ["1", "2"]
