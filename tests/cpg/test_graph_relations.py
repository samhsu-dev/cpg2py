"""Tests of the typed relations of CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_relation_follows_edges_of_its_type_and_direction:
    children and parents follow the PARENT_OF edges away from and
    toward the node; flows_to and flows_from do so for FLOWS_TO edges.
test_cpg_graph_relation_parallel_edges_yield_node_per_edge:
    Two edges of one source, target and type give the related node
    twice.
test_cpg_graph_relation_where_condition_filters_edges:
    The where condition narrows the edges a relation follows.
test_cpg_graph_relation_filters_on_type_property_not_edge_type:
    Relations read the "type" property, not the edge type.
test_cpg_graph_relation_follows_edge_with_type_type_column:
    A relation follows an edge whose type is in the "type:TYPE" column.
test_cpg_graph_relation_removed_node_has_no_related_node:
    Each relation of a removed node yields nothing.
test_cpg_graph_relation_edge_without_type_property_is_skipped:
    An edge with no type property is never followed.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgEdge, CpgGraph

AddEdge = Callable[[str, str, str], None]
NodeIds = Callable[[Any], "list[str]"]


# Typed relations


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


def test_cpg_graph_relation_filters_on_type_property_not_edge_type(
    graph: CpgGraph, node_ids: NodeIds, storage: Storage
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "A")
    storage.set_edge_properties(("1", "2", "A"), {"type": "PARENT_OF"})

    assert node_ids(graph.children(graph.node("1"))) == ["2"]


def test_cpg_graph_relation_follows_edge_with_type_type_column(
    graph: CpgGraph, node_ids: NodeIds, storage: Storage
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "A")
    storage.set_edge_properties(("1", "2", "A"), {"type:TYPE": "FLOWS_TO"})

    assert node_ids(graph.flows_to(graph.node("1"))) == ["2"]
    assert node_ids(graph.flows_from(graph.node("2"))) == ["1"]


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


@pytest.mark.parametrize(
    "props",
    [
        {},  # no property
        {"type": "FLOWS_TO"},  # another type
    ],
)
def test_cpg_graph_relation_edge_without_type_property_is_skipped(
    graph: CpgGraph, node_ids: NodeIds, storage: Storage, props: dict[str, Any]
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "PARENT_OF")
    storage.set_edge_properties(("1", "2", "PARENT_OF"), props)

    assert node_ids(graph.children(graph.node("1"))) == []
