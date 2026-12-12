"""Tests of the CALL edge methods of the Joern graph querier on
parallel edges and on node queriers of another storage
(cpg2py._joern.graph).

test_joern_graph_foreign_node_raises_at_call:
    Each CALL traversal names the parameter of another storage.
test_joern_graph_call_traversal_ignores_neighbor_overrides:
    callees and callers of a subclass that overrides successors and
    predecessors give the results of JoernGraph.
test_callees_parallel_call_edges_give_the_method_once:
    Two CALL edges from one call site to one method give one callee.
test_callers_parallel_call_edges_give_the_call_site_once:
    Two CALL edges from one call site to one method give one caller.
test_callees_keep_the_order_of_the_first_edge_to_each:
    Callees come in the order of the first CALL edge to each.
test_callees_and_callers_leave_the_node_label_untested:
    A CALL edge between two CALL nodes gives its target as callee and
    its source as caller.
test_callees_is_lazy:
    callees reads the storage only while it is iterated.
test_add_call_edge_returns_smallest_existing_edge_key:
    With parallel CALL edges, whatever their order, add_call_edge
    returns the one with the smallest edge key and adds nothing.
test_add_call_edge_node_of_another_storage_raises_value_error:
    A call or method node querier of another storage raises ValueError
    and changes neither storage, also when both storages hold the node
    identifier.
test_add_call_edge_tests_the_storage_before_the_label:
    A node querier of another storage with a wrong label raises the
    ValueError of the storage test.
"""

from __future__ import annotations

import pytest

from cpg2py import JoernGraph, JoernNode, Storage

_NODES = {"c1": "CALL", "c2": "CALL", "m1": "METHOD", "m2": "METHOD"}


def _graph() -> JoernGraph:
    storage = Storage()
    for node_id, label in _NODES.items():
        storage.add_node(node_id)
        storage.set_node_property(node_id, "label", label)
    return JoernGraph(storage)


@pytest.fixture
def calls() -> JoernGraph:
    """JoernGraph over two CALL nodes and two METHOD nodes, no edge."""
    return _graph()


@pytest.mark.parametrize(
    ("method", "parameter", "nid"),
    [("callees", "call", "c1"), ("callers", "method", "m1")],
)
def test_joern_graph_foreign_node_raises_at_call(
    method: str, parameter: str, nid: str
) -> None:
    graph = _graph()
    other = _graph()

    with pytest.raises(ValueError) as excinfo:
        getattr(graph, method)(other.node(nid))

    assert excinfo.value.args == (
        f"{parameter} '{nid}' is a node querier of another storage",
    )


class _NoNeighbors(JoernGraph):
    """JoernGraph whose public neighbor methods give no node."""

    def successors(self, *_: object) -> list[JoernNode]:
        return []

    def predecessors(self, *_: object) -> list[JoernNode]:
        return []


@pytest.mark.parametrize(
    ("method", "nid", "expected"),
    [("callees", "c1", ["m1"]), ("callers", "m1", ["c1"])],
)
def test_joern_graph_call_traversal_ignores_neighbor_overrides(
    method: str, nid: str, expected: list[str]
) -> None:
    graph = _NoNeighbors(_graph().storage)
    graph.storage.add_edge("c1", "m1", "CALL")

    found = getattr(graph, method)(graph.node(nid))

    assert [node.node_id for node in found] == expected


def test_callees_parallel_call_edges_give_the_method_once(
    calls: JoernGraph,
) -> None:
    calls.storage.add_edge("c1", "m1", "CALL")
    calls.storage.add_edge("c1", "m1", "CALL")

    assert [m.node_id for m in calls.callees(calls.node("c1"))] == ["m1"]


def test_callers_parallel_call_edges_give_the_call_site_once(
    calls: JoernGraph,
) -> None:
    calls.storage.add_edge("c1", "m1", "CALL")
    calls.storage.add_edge("c2", "m1", "CALL")
    calls.storage.add_edge("c1", "m1", "CALL")

    assert [c.node_id for c in calls.callers(calls.node("m1"))] == ["c1", "c2"]


def test_callees_keep_the_order_of_the_first_edge_to_each(
    calls: JoernGraph,
) -> None:
    for target in ("m2", "m1", "m2"):
        calls.storage.add_edge("c1", target, "CALL")
    calls.storage.add_edge("c1", "c2", "AST")

    assert [m.node_id for m in calls.callees(calls.node("c1"))] == ["m2", "m1"]


def test_callees_and_callers_leave_the_node_label_untested(
    calls: JoernGraph,
) -> None:
    calls.storage.add_edge("c1", "c2", "CALL")

    assert [n.node_id for n in calls.callees(calls.node("c1"))] == ["c2"]
    assert [n.node_id for n in calls.callers(calls.node("c2"))] == ["c1"]


def test_callees_is_lazy(calls: JoernGraph) -> None:
    callees = calls.callees(calls.node("c1"))
    calls.storage.add_edge("c1", "m1", "CALL")

    assert [m.node_id for m in callees] == ["m1"]


@pytest.mark.parametrize(
    "keys",
    [
        (5, 0),  # the smallest edge key added last
        (0, 5),  # the smallest edge key added first
        (7, 3, 9),  # no edge key 0
    ],
)
def test_add_call_edge_returns_smallest_existing_edge_key(
    calls: JoernGraph, keys: tuple[int, ...]
) -> None:
    for key in keys:
        calls.storage.add_edge("c1", "m1", "CALL", key)
    calls.storage.add_edge("c1", "m2", "CALL", 0)

    edge = calls.add_call_edge(calls.node("c1"), calls.node("m1"))

    assert edge.edge_id == ("c1", "m1", "CALL", min(keys))
    assert calls.storage.edge_count() == len(keys) + 1


@pytest.mark.parametrize(
    ("foreign", "name"),
    [
        ("call", "c1"),  # the call site is of another storage
        ("method", "m1"),  # the method is of another storage
    ],
)
def test_add_call_edge_node_of_another_storage_raises_value_error(
    calls: JoernGraph, foreign: str, name: str
) -> None:
    other = _graph()
    call = (other if foreign == "call" else calls).node("c1")
    method = (other if foreign == "method" else calls).node("m1")

    with pytest.raises(ValueError) as excinfo:
        calls.add_call_edge(call, method)

    assert excinfo.value.args[0] == (
        f"{foreign} '{name}' is a node querier of another storage"
    )
    assert calls.storage.edge_count() == 0
    assert other.storage.edge_count() == 0


def test_add_call_edge_tests_the_storage_before_the_label(
    calls: JoernGraph,
) -> None:
    other = _graph()

    with pytest.raises(ValueError) as excinfo:
        calls.add_call_edge(other.node("m1"), calls.node("m1"))

    assert "another storage" in excinfo.value.args[0]
