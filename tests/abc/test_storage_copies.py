"""Tests of the copies of a Storage (cpg2py._abc.storage).

test_storage_copy_holds_equal_content_in_the_same_order:
    A deep copy and a pickle round trip of an empty storage, of a
    storage with a base layer and of one with added, changed and
    removed elements hold the same nodes and edges with equal
    properties, in the same orders.
test_storage_copy_shares_no_state_with_the_original:
    A change of the copy leaves the original as it is, and a change of
    the original leaves the copy as it is, a change inside a mutable
    property value included.
test_storage_copy_takes_further_changes:
    A copy adds an edge under the smallest free edge key and raises
    NodeNotFoundError for an absent node as the original does.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable
from typing import Any

import pytest

from cpg2py import NodeNotFoundError
from cpg2py._abc import Storage

_Copy = Callable[[Storage], Storage]


def _pickled(storage: Storage) -> Storage:
    copied: Storage = pickle.loads(pickle.dumps(storage))
    return copied


_COPIES = [
    pytest.param(copy.deepcopy, id="deepcopy"),
    pytest.param(_pickled, id="pickle"),
]


def _content(storage: Storage) -> Any:
    """Nodes and edges with their properties, and the incident edges
    of each node, each in the order the storage gives."""
    nodes = list(storage.nodes())
    return (
        [(n, storage.node_properties(n)) for n in nodes],
        [(e, storage.edge_properties(e)) for e in storage.edges()],
        [(list(storage.out_edges(n)), list(storage.in_edges(n))) for n in nodes],
    )


def _changed(storage: Storage) -> Storage:
    """Remove a base edge, write a base node and add a node with a
    list property and two edges, one of them parallel to a base
    edge."""
    storage.remove_edge(("1", "2", "A", 0))
    storage.set_node_property("2", "name", "changed")
    storage.add_node("4")
    storage.set_node_property("4", "items", [1, 2])
    storage.add_edge("4", "2", "B")
    storage.add_edge("1", "2", "A")
    return storage


@pytest.mark.parametrize("copied", _COPIES)
@pytest.mark.parametrize("state", ["empty", "base", "changed"])
def test_storage_copy_holds_equal_content_in_the_same_order(
    based_storage: Storage, state: str, copied: _Copy
) -> None:
    states = {"empty": Storage, "base": lambda: based_storage}
    storage = states.get(state, lambda: _changed(based_storage))()

    back = copied(storage)

    assert type(back) is Storage
    assert _content(back) == _content(storage)
    assert (back.node_count(), back.edge_count()) == (
        storage.node_count(),
        storage.edge_count(),
    )


@pytest.mark.parametrize("copied", _COPIES)
def test_storage_copy_shares_no_state_with_the_original(
    based_storage: Storage, copied: _Copy
) -> None:
    storage = _changed(based_storage)
    before = copy.deepcopy(_content(storage))
    back = copied(storage)

    back.remove_node("1")
    back.node_property("4", "items").append(3)
    back.set_edge_property(("2", "3", "B", 0), "w", 9)
    assert _content(storage) == before

    after = copy.deepcopy(_content(back))
    storage.add_node("5")
    storage.node_property("4", "items").clear()
    storage.remove_edge(("2", "3", "B", 0))
    assert _content(back) == after


@pytest.mark.parametrize("copied", _COPIES)
def test_storage_copy_takes_further_changes(
    based_storage: Storage, copied: _Copy
) -> None:
    back = copied(_changed(based_storage))

    assert back.add_edge("1", "2", "A") == ("1", "2", "A", 2)
    with pytest.raises(NodeNotFoundError) as excinfo:
        back.node_properties("absent")
    assert excinfo.value.node_id == "absent"
