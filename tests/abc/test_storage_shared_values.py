"""Tests of which property objects a Storage shares with its caller
(cpg2py._abc.storage).

test_storage_set_properties_keeps_given_value_object:
    A value given to a set method is held as that object, for a node
    and an edge, through the dictionary method and the single one.
test_storage_set_properties_does_not_keep_given_dictionary:
    A key added to the dictionary after set_node_properties or
    set_edge_properties is not a property.
test_storage_properties_dictionary_holds_stored_value_objects:
    The dictionary node_properties or edge_properties returns is new at
    each call, and its values are the stored objects.
test_storage_value_changed_in_place_is_read_back:
    An item appended to a list value read from the storage is read
    back by every property method, for a node and an edge.
test_storage_base_layer_value_changed_in_place_is_read_back:
    The same holds for a list value of a node read from a flatgraph
    file.
test_node_querier_properties_holds_stored_value_objects:
    NodeQuerier.properties and get_property give the stored object.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cpg2py import NodeQuerier, load_storage
from cpg2py._abc import Storage

_EDGE = ("1", "2", "T", 0)


def _set_many(storage: Storage, owner: str, props: dict[str, Any]) -> None:
    if owner == "node":
        storage.set_node_properties("1", props)
    else:
        storage.set_edge_properties(_EDGE, props)


def _set_one(storage: Storage, owner: str, props: dict[str, Any]) -> None:
    """Set each property of props with a call of its own."""
    for name, value in props.items():
        if owner == "node":
            storage.set_node_property("1", name, value)
        else:
            storage.set_edge_property(_EDGE, name, value)


def _all(storage: Storage, owner: str) -> dict[str, Any]:
    if owner == "node":
        return storage.node_properties("1")
    return storage.edge_properties(_EDGE)


def _one(storage: Storage, owner: str, name: str) -> Any:
    if owner == "node":
        return storage.node_property("1", name)
    return storage.edge_property(_EDGE, name)


@pytest.mark.parametrize("owner", ["node", "edge"])
@pytest.mark.parametrize("setter", [_set_many, _set_one], ids=["many", "one"])
def test_storage_set_properties_keeps_given_value_object(
    storage_with_single_edge: Storage, owner: str, setter: Any
) -> None:
    given = [1]

    setter(storage_with_single_edge, owner, {"a": given})
    given.append(2)

    assert _one(storage_with_single_edge, owner, "a") is given
    assert _all(storage_with_single_edge, owner) == {"a": [1, 2]}


def test_storage_set_properties_does_not_keep_given_dictionary(
    storage_with_single_edge: Storage,
) -> None:
    given: dict[str, Any] = {"a": 1}
    storage_with_single_edge.set_node_properties("1", given)
    storage_with_single_edge.set_edge_properties(_EDGE, given)

    given["b"] = 2

    assert storage_with_single_edge.node_properties("1") == {"a": 1}
    assert storage_with_single_edge.edge_properties(_EDGE) == {"a": 1}


@pytest.mark.parametrize("owner", ["node", "edge"])
def test_storage_properties_dictionary_holds_stored_value_objects(
    storage_with_single_edge: Storage, owner: str
) -> None:
    value = {"k": [1]}
    _set_one(storage_with_single_edge, owner, {"a": value})

    first = _all(storage_with_single_edge, owner)
    second = _all(storage_with_single_edge, owner)

    assert first is not second
    assert first["a"] is value
    assert second["a"] is value


@pytest.mark.parametrize("owner", ["node", "edge"])
@pytest.mark.parametrize("through", ["dictionary", "single"])
def test_storage_value_changed_in_place_is_read_back(
    storage_with_single_edge: Storage, owner: str, through: str
) -> None:
    _set_one(storage_with_single_edge, owner, {"a": [1]})
    if through == "dictionary":
        held = _all(storage_with_single_edge, owner)["a"]
    else:
        held = _one(storage_with_single_edge, owner, "a")

    held.append(2)

    assert _one(storage_with_single_edge, owner, "a") == [1, 2]
    assert _all(storage_with_single_edge, owner) == {"a": [1, 2]}


def test_storage_base_layer_value_changed_in_place_is_read_back(
    tiny_fg: Path,
) -> None:
    storage = load_storage(tiny_fg)
    nid, name = next(
        (nid, name)
        for nid in storage.nodes()
        for name, value in storage.node_properties(nid).items()
        if isinstance(value, list)
    )

    storage.node_properties(nid)[name].append("added")

    assert storage.node_property(nid, name)[-1] == "added"
    assert storage.node_properties(nid)[name][-1] == "added"


def test_node_querier_properties_holds_stored_value_objects(
    storage_with_single_edge: Storage,
) -> None:
    value = [1]
    storage_with_single_edge.set_node_property("1", "a", value)
    node = NodeQuerier(storage_with_single_edge, "1")

    assert node.properties["a"] is value
    assert node.get_property("a") is value
    assert node.properties is not node.properties
