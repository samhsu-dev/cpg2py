"""Tests of the elements CpgGraph creates (cpg2py._cpg.graph).

test_cpg_graph_instance_is_graph_querier:
    A CpgGraph is a GraphQuerier.
test_cpg_graph_query_methods_return_concrete_types:
    Query methods return CpgNode and CpgEdge instances.
test_cpg_graph_node_existing_id_returns_cpg_node:
    node returns a CpgNode of the stored identifier.
test_cpg_graph_node_missing_id_raises_node_not_found:
    node raises NodeNotFoundError for an absent identifier.
test_cpg_graph_edge_existing_id_returns_cpg_edge:
    edge returns a CpgEdge with the given identifier.
test_cpg_graph_edge_missing_id_raises_edge_not_found:
    edge raises EdgeNotFoundError for an absent edge.
test_cpg_graph_nodes_empty_storage_returns_nothing:
    An empty graph has no node and no edge.
test_cpg_graph_first_node_empty_storage_returns_none:
    first_node of an empty graph is None.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from cpg2py import EdgeNotFoundError, GraphQuerier, NodeNotFoundError
from cpg2py._abc import Storage
from cpg2py._cpg import CpgEdge, CpgGraph, CpgNode

AddEdge = Callable[[str, str, str], None]


# Construction


def test_cpg_graph_instance_is_graph_querier(storage: Storage) -> None:
    assert isinstance(CpgGraph(storage), GraphQuerier)


def test_cpg_graph_query_methods_return_concrete_types(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")
    node = graph.node("1")

    assert isinstance(node, CpgNode)
    assert isinstance(graph.edge("1", "2", "PARENT_OF"), CpgEdge)
    assert [type(n) for n in graph.nodes()] == [CpgNode, CpgNode]
    assert [type(e) for e in graph.edges()] == [CpgEdge]
    assert [type(n) for n in graph.successors(node)] == [CpgNode]
    assert [type(n) for n in graph.predecessors(graph.node("2"))] == [CpgNode]
    assert [type(n) for n in graph.descendants(node)] == [CpgNode]
    assert [type(n) for n in graph.ancestors(graph.node("2"))] == [CpgNode]
    assert type(graph.first_node()) is CpgNode


def test_cpg_graph_node_existing_id_returns_cpg_node(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("n1")

    node = graph.node("n1")

    assert isinstance(node, CpgNode)
    assert node.node_id == "n1"


@pytest.mark.parametrize(
    "node_id",
    [
        "missing",  # absent identifier
        "",  # empty identifier
    ],
)
def test_cpg_graph_node_missing_id_raises_node_not_found(
    graph: CpgGraph, node_id: str
) -> None:
    with pytest.raises(NodeNotFoundError) as excinfo:
        graph.node(node_id)

    assert excinfo.value.node_id == node_id


def test_cpg_graph_edge_existing_id_returns_cpg_edge(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")

    edge = graph.edge("1", "2", "PARENT_OF")

    assert isinstance(edge, CpgEdge)
    assert edge.edge_id == ("1", "2", "PARENT_OF", 0)


@pytest.mark.parametrize(
    "components",
    [
        ("1", "2", "OTHER"),  # type differs
        ("2", "1", "T"),  # direction reversed
        ("9", "9", "T"),  # nodes absent
    ],
)
def test_cpg_graph_edge_missing_id_raises_edge_not_found(
    graph: CpgGraph, add_edge: AddEdge, components: tuple[str, str, str]
) -> None:
    add_edge("1", "2", "T")

    with pytest.raises(EdgeNotFoundError) as excinfo:
        graph.edge(*components)

    error = excinfo.value
    assert (error.source, error.target, error.edge_type) == components


def test_cpg_graph_nodes_empty_storage_returns_nothing(graph: CpgGraph) -> None:
    assert list(graph.nodes()) == []
    assert list(graph.edges()) == []


def test_cpg_graph_first_node_empty_storage_returns_none(
    graph: CpgGraph,
) -> None:
    assert graph.first_node() is None
