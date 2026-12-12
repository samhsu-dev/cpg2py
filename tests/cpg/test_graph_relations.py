"""Tests of the typed relations of CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_traversal_ignores_neighbor_overrides:
    Overriding successors and predecessors leaves other traversals
    unchanged.
test_cpg_graph_relation_foreign_node_raises_at_call:
    Each relation refuses a node querier of another storage.
test_cpg_graph_relation_follows_edges_of_its_type_and_direction:
    children and parents follow the PARENT_OF edges away from and
    toward the node; flows_to and flows_from do so for FLOWS_TO edges.
test_cpg_graph_relation_parallel_edges_yield_node_per_edge:
    Two edges of one source, target and type give the related node
    twice.
test_cpg_graph_relation_where_condition_filters_edges:
    The where condition narrows the edges a relation follows.
test_cpg_graph_relation_where_sees_only_edges_of_its_type:
    A relation asks the where condition about edges of its edge type
    only.
test_cpg_graph_relation_follows_edge_type_whatever_the_properties:
    A relation follows an edge of its edge type that has no property,
    or a "type" or "type:TYPE" property naming another type.
test_cpg_graph_relation_skips_other_edge_type_with_type_property:
    An edge of another edge type is not followed, although its "type"
    or "type:TYPE" property names the type of the relation.
test_cpg_graph_top_file_node_follows_edge_type_not_property:
    top_file_node follows a PARENT_OF edge without property and skips
    an edge of another edge type whose "type" property is PARENT_OF.
test_cpg_graph_relation_removed_node_has_no_related_node:
    Each relation of a removed node yields nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgEdge, CpgGraph, CpgNode

AddEdge = Callable[[str, str, str], None]
NodeIds = Callable[[Any], list[str]]


class _NoNeighbors(CpgGraph):
    """Hide all neighbors in the two public one-step traversals."""

    def successors(self, node: CpgNode, where: Any = None) -> list[CpgNode]:
        return []

    def predecessors(self, node: CpgNode, where: Any = None) -> list[CpgNode]:
        return []


@pytest.mark.parametrize(
    "visit",
    [
        pytest.param(lambda g: g.descendants(g.node("1")), id="descendants"),
        pytest.param(lambda g: g.ancestors(g.node("2")), id="ancestors"),
        pytest.param(lambda g: g.children(g.node("1")), id="children"),
        pytest.param(lambda g: g.parents(g.node("2")), id="parents"),
        pytest.param(lambda g: g.flows_to(g.node("2")), id="flows-to"),
        pytest.param(lambda g: g.flows_from(g.node("3")), id="flows-from"),
        pytest.param(lambda g: [g.top_file_node(g.node("2"))], id="top-file"),
    ],
)
def test_cpg_graph_traversal_ignores_neighbor_overrides(
    storage: Storage, add_edge: AddEdge, visit: Callable[[CpgGraph], Any]
) -> None:
    add_edge("1", "2", "PARENT_OF")
    add_edge("2", "3", "FLOWS_TO")
    storage.set_node_property("1", "type", "File")

    expected = [node.node_id for node in visit(CpgGraph(storage))]

    assert [node.node_id for node in visit(_NoNeighbors(storage))] == expected


# Typed relations


@pytest.mark.parametrize("method", ["children", "parents", "flows_to", "flows_from"])
def test_cpg_graph_relation_foreign_node_raises_at_call(
    graph: CpgGraph, method: str
) -> None:
    other = CpgGraph(Storage())
    other.storage.add_node("1")

    with pytest.raises(ValueError) as excinfo:
        getattr(graph, method)(other.node("1"))

    assert excinfo.value.args == ("node '1' is a node querier of another storage",)


@pytest.fixture
def relations(add_edge: AddEdge) -> None:
    """PARENT_OF: 1->2, 1->3. FLOWS_TO: 4->2, 2->5."""
    add_edge("1", "2", "PARENT_OF")
    add_edge("1", "3", "PARENT_OF")
    add_edge("4", "2", "FLOWS_TO")
    add_edge("2", "5", "FLOWS_TO")


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["2", "3"]),  # two children
        ("children", "2", []),  # no PARENT_OF edge out of the node
        ("parents", "2", ["1"]),  # one parent
        ("parents", "3", ["1"]),  # the same parent from its other child
        ("parents", "1", []),  # no PARENT_OF edge into the node
        ("flows_to", "2", ["5"]),  # one flow successor
        ("flows_to", "4", ["2"]),  # the first node of the flow path
        ("flows_to", "1", []),  # no FLOWS_TO edge out of the node
        ("flows_from", "2", ["4"]),  # one flow predecessor
        ("flows_from", "5", ["2"]),  # the last node of the flow path
        ("flows_from", "1", []),  # no FLOWS_TO edge into the node
    ],
)
def test_cpg_graph_relation_follows_edges_of_its_type_and_direction(
    graph: CpgGraph,
    node_ids: NodeIds,
    relations: None,
    method: str,
    nid: str,
    expected: list[str],
) -> None:
    found = getattr(graph, method)(graph.node(nid))

    assert node_ids(found) == expected


def test_cpg_graph_relation_parallel_edges_yield_node_per_edge(
    graph: CpgGraph, node_ids: NodeIds, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")
    add_edge("1", "2", "PARENT_OF")

    assert node_ids(graph.children(graph.node("1"))) == ["2", "2"]
    assert node_ids(graph.parents(graph.node("2"))) == ["1", "1"]


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["3"]),  # where keeps one of two children
        ("parents", "2", []),  # where rejects the only parent edge
        ("flows_to", "2", ["5"]),  # where accepts the only flow edge
        ("flows_from", "2", []),  # where rejects the only flow edge
    ],
)
def test_cpg_graph_relation_where_condition_filters_edges(
    graph: CpgGraph,
    node_ids: NodeIds,
    relations: None,
    method: str,
    nid: str,
    expected: list[str],
) -> None:
    def to_three_or_five(edge: CpgEdge) -> bool:
        return edge.target_id in ("3", "5")

    found = getattr(graph, method)(graph.node(nid), where=to_three_or_five)

    assert node_ids(found) == expected


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["PARENT_OF", "PARENT_OF"]),  # two outgoing
        ("parents", "2", ["PARENT_OF"]),  # FLOWS_TO into 2 not asked
        ("flows_to", "2", ["FLOWS_TO"]),  # one outgoing
        ("flows_from", "2", ["FLOWS_TO"]),  # PARENT_OF into 2 not asked
        ("children", "4", []),  # only a FLOWS_TO edge: never asked
    ],
)
def test_cpg_graph_relation_where_sees_only_edges_of_its_type(
    graph: CpgGraph, relations: None, method: str, nid: str, expected: list[str]
) -> None:
    asked: list[str] = []

    def record(edge: CpgEdge) -> bool:
        asked.append(edge.edge_type)
        return True

    list(getattr(graph, method)(graph.node(nid), where=record))

    assert asked == expected


@pytest.mark.parametrize(
    "props",
    [
        {},  # no property
        {"type": "FLOWS_TO"},  # property names another type
        {"type:TYPE": "FLOWS_TO"},  # the same in the typed column
    ],
)
def test_cpg_graph_relation_follows_edge_type_whatever_the_properties(
    graph: CpgGraph, node_ids: NodeIds, storage: Storage, props: dict[str, Any]
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "PARENT_OF")
    storage.set_edge_properties(("1", "2", "PARENT_OF"), props)

    assert node_ids(graph.children(graph.node("1"))) == ["2"]
    assert node_ids(graph.parents(graph.node("2"))) == ["1"]
    assert node_ids(graph.flows_to(graph.node("1"))) == []


@pytest.mark.parametrize(
    "props",
    [
        {"type": "FLOWS_TO"},  # plain column
        {"type:TYPE": "FLOWS_TO"},  # typed column
    ],
)
def test_cpg_graph_relation_skips_other_edge_type_with_type_property(
    graph: CpgGraph, node_ids: NodeIds, storage: Storage, props: dict[str, Any]
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "A")
    storage.set_edge_properties(("1", "2", "A"), props)

    assert node_ids(graph.flows_to(graph.node("1"))) == []
    assert node_ids(graph.flows_from(graph.node("2"))) == []


def test_cpg_graph_top_file_node_follows_edge_type_not_property(
    graph: CpgGraph, storage: Storage
) -> None:
    for nid in ("file", "other", "leaf"):
        storage.add_node(nid)
    storage.set_node_properties("file", {"type": "File"})
    storage.set_node_properties("other", {"type": "File"})
    storage.add_edge("other", "leaf", "A")
    storage.set_edge_properties(("other", "leaf", "A"), {"type": "PARENT_OF"})
    storage.add_edge("file", "leaf", "PARENT_OF")

    assert graph.top_file_node(graph.node("leaf")).node_id == "file"


@pytest.mark.parametrize(
    "method,nid",
    [
        ("children", "1"),
        ("parents", "2"),
        ("flows_to", "2"),
        ("flows_from", "2"),
    ],
)
def test_cpg_graph_relation_removed_node_has_no_related_node(
    graph: CpgGraph,
    node_ids: NodeIds,
    storage: Storage,
    relations: None,
    method: str,
    nid: str,
) -> None:
    node = graph.node(nid)
    storage.remove_node(nid)

    assert node_ids(getattr(graph, method)(node)) == []
