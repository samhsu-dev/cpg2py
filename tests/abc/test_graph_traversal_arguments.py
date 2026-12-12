"""Tests of the traversal arguments of GraphQuerier
(cpg2py._abc.graph).

test_graph_querier_foreign_node_raises_at_call:
    Each traversal refuses another storage even with equal contents.
test_graph_querier_shared_storage_accepts_node:
    Another graph querier on the same storage can supply the node.
test_graph_querier_max_depth_not_an_int_raises_value_error_at_call:
    A boolean, a float, a text and a negative int as max_depth raise
    ValueError at the call of descendants and ancestors.
test_graph_querier_max_depth_zero_yields_nothing:
    The smallest max_depth yields no node.
test_graph_querier_condition_exception_propagates_unchanged:
    The exception an edge condition raises leaves successors,
    predecessors, descendants and ancestors as the same object, and
    the generator is finished after it.
test_graph_querier_node_and_edge_condition_exception_propagates:
    The exception a condition raises leaves nodes, edges and
    first_node as the same object.
test_graph_querier_condition_stop_iteration_becomes_runtime_error:
    A StopIteration a condition raises leaves as RuntimeError.
test_graph_querier_condition_runs_once_per_edge_in_order:
    successors calls its condition once per outgoing edge, in storage
    order, and only while the caller iterates.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from cpg2py._abc import EdgeQuerier, GraphQuerier, NodeQuerier

_Graph = GraphQuerier[NodeQuerier, EdgeQuerier]

_TRAVERSALS = ["successors", "predecessors", "descendants", "ancestors"]


@pytest.mark.parametrize(
    ("method", "options"),
    [
        *((method, {}) for method in _TRAVERSALS),
        ("descendants", {"max_depth": 0}),  # no traversal step
        pytest.param("descendants", {"max_depth": -1}, id="descendants-before-depth"),
        pytest.param("ancestors", {"max_depth": -1}, id="ancestors-before-depth"),
    ],
)
def test_graph_querier_foreign_node_raises_at_call(
    tree: _Graph, method: str, options: dict[str, int]
) -> None:
    other = deepcopy(tree)

    with pytest.raises(ValueError) as excinfo:
        getattr(tree, method)(other.node("1"), **options)

    assert excinfo.value.args == ("node '1' is a node querier of another storage",)


def test_graph_querier_shared_storage_accepts_node(
    tree: _Graph, graph_type: type[_Graph]
) -> None:
    node = graph_type(tree.storage).node("1")

    assert [n.node_id for n in tree.successors(node)] == ["2", "3"]


@pytest.mark.parametrize("method", ["descendants", "ancestors"])
@pytest.mark.parametrize(
    "max_depth",
    [
        True,  # a boolean, an int subclass
        False,  # the boolean equal to 0
        1.0,  # a float with an integer value
        1.5,  # a float with a fraction
        float("inf"),  # an infinity
        "1",  # a text
        -1,  # the boundary below 0
    ],
)
def test_graph_querier_max_depth_not_an_int_raises_value_error_at_call(
    tree: _Graph, method: str, max_depth: Any
) -> None:
    with pytest.raises(ValueError) as excinfo:
        getattr(tree, method)(tree.node("1"), max_depth=max_depth)

    assert excinfo.value.args[0] == (
        f"max_depth must be None or an int of at least 0, not {max_depth!r}"
    )


@pytest.mark.parametrize(
    ("method", "start"), [("descendants", "1"), ("ancestors", "5")]
)
def test_graph_querier_max_depth_zero_yields_nothing(
    tree: _Graph, method: str, start: str
) -> None:
    found = getattr(tree, method)(tree.node(start), max_depth=0)

    assert list(found) == []


@pytest.mark.parametrize("method", _TRAVERSALS)
@pytest.mark.parametrize("error", [KeyError("k"), LookupError("l"), ValueError("v")])
def test_graph_querier_condition_exception_propagates_unchanged(
    tree: _Graph, method: str, error: Exception
) -> None:
    def where(edge: EdgeQuerier) -> bool:
        raise error

    start = "1" if method in ("successors", "descendants") else "2"
    found = iter(getattr(tree, method)(tree.node(start), where))

    with pytest.raises(type(error)) as excinfo:
        next(found)

    assert excinfo.value is error
    assert list(found) == []


@pytest.mark.parametrize("method", ["nodes", "edges", "first_node"])
def test_graph_querier_node_and_edge_condition_exception_propagates(
    tree: _Graph, method: str
) -> None:
    error = KeyError("k")

    def where(element: object) -> bool:
        raise error

    with pytest.raises(KeyError) as excinfo:
        list(getattr(tree, method)(where) or ())

    assert excinfo.value is error


@pytest.mark.parametrize("method", _TRAVERSALS)
def test_graph_querier_condition_stop_iteration_becomes_runtime_error(
    tree: _Graph, method: str
) -> None:
    error = StopIteration("s")

    def where(edge: EdgeQuerier) -> bool:
        raise error

    start = "1" if method in ("successors", "descendants") else "2"

    with pytest.raises(RuntimeError) as excinfo:
        list(getattr(tree, method)(tree.node(start), where))

    assert excinfo.value.__cause__ is error


def test_graph_querier_condition_runs_once_per_edge_in_order(tree: _Graph) -> None:
    seen: list[tuple[str, str]] = []

    def where(edge: EdgeQuerier) -> bool:
        seen.append((edge.source_id, edge.target_id))
        return True

    found = iter(tree.successors(tree.node("1"), where))
    before = list(seen)
    next(found)
    after_one = list(seen)
    list(found)

    assert before == []
    assert after_one == [("1", "2")]
    assert seen == [("1", "2"), ("1", "3")]
