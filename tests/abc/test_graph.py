"""Tests of the GraphQuerier base class (cpg2py._abc.graph).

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
test_graph_querier_successors_yields_targets_of_accepted_out_edges:
    successors yields the target of each accepted outgoing edge.
test_graph_querier_predecessors_yields_sources_of_accepted_in_edges:
    predecessors yields the source of each accepted incoming edge.
test_graph_querier_conditions_are_accepted_by_keyword_where:
    Every query takes its condition as the keyword where.
test_graph_querier_descendants_returns_breadth_first_order:
    Descendants come level by level and never include the source.
test_graph_querier_descendants_shared_node_yielded_once:
    A node reachable by two paths is yielded once.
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
test_graph_querier_generators_read_storage_when_iterated:
    nodes, edges, successors and descendants created before a node
    and an edge are added yield them when iterated afterwards.
test_graph_querier_first_node_stops_at_first_accepted_node:
    first_node calls the condition on no node after the accepted one.
test_graph_querier_self_loop_parallel_edges_and_cycle_traversal:
    With a self-loop, two parallel edges and a cycle, successors and
    predecessors yield one node per edge, and descendants and
    ancestors yield each other node once within the depth limit.
test_graph_querier_removed_start_node_has_no_neighbours:
    successors, predecessors, descendants and ancestors of a removed
    node yield nothing.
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


def test_graph_querier_instantiation_raises_type_error(
    storage: Storage,
) -> None:
    with pytest.raises(TypeError):
        GraphQuerier(storage)


def test_graph_querier_storage_returns_constructor_storage(storage: Storage) -> None:
    assert _Graph(storage).storage is storage


# Nodes and edges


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


# Neighbours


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


# Traversal


def test_graph_querier_descendants_returns_breadth_first_order(
    tree: _Graph,
) -> None:
    found = tree.descendants(tree.node("1"))

    assert _ids(found) == ["2", "3", "4", "5"]


def test_graph_querier_descendants_shared_node_yielded_once(
    tree: _Graph,
) -> None:
    found = _ids(tree.descendants(tree.node("1")))

    assert found.count("4") == 1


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
