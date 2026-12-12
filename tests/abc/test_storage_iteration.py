"""Tests of iteration over a Storage graph (cpg2py._abc.storage).

test_storage_nodes_node_change_while_iterating_raises_on_next_item:
    Adding or removing a node of either layer while nodes is iterated
    raises RuntimeError on the next item, also when the node count
    stays the same.
test_storage_edges_edge_change_while_iterating_raises_on_next_item:
    Adding or removing an edge of either layer while edges is
    iterated raises RuntimeError on the next item, also when the edge
    count stays the same.
test_storage_nodes_edge_change_while_iterating_raises_on_next_item:
    Adding or removing an edge while nodes is iterated raises
    RuntimeError on the next item.
test_storage_edges_node_change_while_iterating_raises_on_next_item:
    Adding or removing a node while edges is iterated raises
    RuntimeError on the next item.
test_storage_iteration_continues_after_calls_that_change_no_structure:
    Property writes, additions of held elements and removals of
    absent ones leave a running iteration of nodes and edges valid.
test_storage_change_after_last_item_raises_on_next_item:
    Disabled reproduction: an edge removed after nodes yielded its
    last item, or a node added after edges yielded its last item,
    raises RuntimeError on the next item.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from cpg2py._abc import Storage

# Ends the message of the RuntimeError of Storage and of the one a
# dict raises when its size changed.
_CHANGED = "during iteration"


def _swap_node(storage: Storage) -> None:
    storage.remove_node("3")
    storage.add_node("9")


def _swap_edge(storage: Storage) -> None:
    storage.remove_edge(list(storage.edges())[-1])
    storage.add_edge("2", "1", "C")


@pytest.mark.parametrize("layer", ["three_edge_storage", "based_storage"])
@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_node("9"),  # a node is added
        lambda s: s.remove_node("3"),  # a node is removed
        _swap_node,  # one removed, one added: same node count
    ],
)
def test_storage_nodes_node_change_while_iterating_raises_on_next_item(
    request: pytest.FixtureRequest, layer: str, change: Callable[[Storage], Any]
) -> None:
    storage: Storage = request.getfixturevalue(layer)
    nodes = iter(storage.nodes())
    assert next(nodes) == "1"

    change(storage)

    with pytest.raises(RuntimeError) as excinfo:
        next(nodes)

    assert _CHANGED in str(excinfo.value)


@pytest.mark.parametrize("layer", ["three_edge_storage", "based_storage"])
@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_edge("2", "1", "C"),  # an edge is added
        lambda s: s.remove_edge(list(s.edges())[-1]),  # an edge is removed
        _swap_edge,  # one removed, one added: same edge count
    ],
)
def test_storage_edges_edge_change_while_iterating_raises_on_next_item(
    request: pytest.FixtureRequest, layer: str, change: Callable[[Storage], Any]
) -> None:
    storage: Storage = request.getfixturevalue(layer)
    edges = iter(storage.edges())
    assert next(edges) == ("1", "2", "A", 0)

    change(storage)

    with pytest.raises(RuntimeError) as excinfo:
        next(edges)

    assert _CHANGED in str(excinfo.value)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_edge("1", "3", "B"),  # an edge is added
        lambda s: s.remove_edge(("1", "2", "A")),  # an edge is removed
    ],
)
def test_storage_nodes_edge_change_while_iterating_raises_on_next_item(
    three_edge_storage: Storage, change: Callable[[Storage], Any]
) -> None:
    nodes = iter(three_edge_storage.nodes())
    assert next(nodes) == "1"

    change(three_edge_storage)

    with pytest.raises(RuntimeError) as excinfo:
        next(nodes)

    assert _CHANGED in str(excinfo.value)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.add_node("5"),  # a node is added
        lambda s: s.remove_node("4"),  # a node without edges is removed
    ],
)
def test_storage_edges_node_change_while_iterating_raises_on_next_item(
    three_edge_storage: Storage, change: Callable[[Storage], Any]
) -> None:
    three_edge_storage.add_node("4")
    edges = iter(three_edge_storage.edges())
    assert next(edges) == ("1", "2", "A", 0)

    change(three_edge_storage)

    with pytest.raises(RuntimeError) as excinfo:
        next(edges)

    assert _CHANGED in str(excinfo.value)


def test_storage_iteration_continues_after_calls_that_change_no_structure(
    three_edge_storage: Storage,
) -> None:
    storage = three_edge_storage
    nodes, edges = iter(storage.nodes()), iter(storage.edges())
    first_node, first_edge = next(nodes), next(edges)

    storage.set_node_property("1", "a", 1)
    storage.set_edge_properties(first_edge, {"a": 1})
    assert storage.add_node("1") is False
    assert storage.add_edge("1", "2", "A", 0) == first_edge
    assert storage.remove_node("9") is False
    assert storage.remove_edge(("9", "9", "A")) is False

    assert [first_node, *nodes] == ["1", "2", "3"]
    assert [first_edge, *edges] == [
        ("1", "2", "A", 0),
        ("1", "3", "B", 0),
        ("3", "2", "A", 0),
    ]


@pytest.mark.xfail(
    strict=True,
    reason="after its last item, nodes ends with StopIteration when an edge "
    "changed, and edges when a node changed",
)
@pytest.mark.parametrize(
    "listing,change",
    [
        ("nodes", lambda s: s.remove_edge(("3", "2", "A"))),  # an edge is removed
        ("edges", lambda s: s.add_node("9")),  # a node is added
    ],
)
def test_storage_change_after_last_item_raises_on_next_item(
    three_edge_storage: Storage, listing: str, change: Callable[[Storage], Any]
) -> None:
    items = iter(getattr(three_edge_storage, listing)())
    for _ in range(3):
        next(items)

    change(three_edge_storage)

    with pytest.raises(RuntimeError) as excinfo:
        next(items)

    assert _CHANGED in str(excinfo.value)
