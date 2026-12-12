"""Tests of the properties of a Storage graph (cpg2py._abc.storage).

test_storage_set_node_properties_merges_and_overwrites:
    set_node_properties merges and overwrites equal keys.
test_storage_set_node_properties_empty_dict_keeps_properties:
    An empty dictionary changes nothing.
test_storage_set_node_properties_non_string_key_stores_string:
    A property key goes through str().
test_storage_single_property_methods_non_string_key_use_string:
    set_node_property, node_property, set_edge_property and
    edge_property convert the property key with str().
test_storage_set_edge_properties_non_string_key_stores_string:
    A property key of an edge goes through str().
test_storage_set_properties_keys_equal_as_strings_keep_last_value:
    Two keys with one string form give one property with the value
    of the later key.
test_storage_node_properties_returns_copy:
    Changing the dictionary node_properties returns leaves the node.
test_storage_set_node_property_existing_node_sets_value:
    set_node_property sets one property and node_property reads it.
test_storage_node_property_absent_key_returns_none:
    A key the node lacks reads as None.
test_storage_node_property_methods_missing_node_raise_node_not_found:
    Each of the four node property methods raises NodeNotFoundError
    naming the missing node.
test_storage_set_edge_properties_merges_and_overwrites:
    set_edge_properties merges and overwrites equal keys.
test_storage_set_edge_properties_empty_dict_keeps_properties:
    An empty dictionary changes nothing.
test_storage_edge_properties_returns_copy:
    Changing the dictionary edge_properties returns leaves the edge.
test_storage_set_edge_property_existing_edge_sets_value:
    set_edge_property sets one property and edge_property reads it.
test_storage_edge_property_absent_key_returns_none:
    A key the edge lacks reads as None.
test_storage_edge_property_methods_missing_edge_raise_edge_not_found:
    Each of the four edge property methods raises EdgeNotFoundError
    for a missing edge, a missing edge key and a 3-tuple alike.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from cpg2py import EdgeNotFoundError, NodeNotFoundError
from cpg2py._abc import Storage

# Properties of nodes


def test_storage_set_node_properties_merges_and_overwrites(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_properties("1", {"a": 1, "b": 2})

    storage.set_node_properties("1", {"b": 3, "c": 4})

    assert storage.node_properties("1") == {"a": 1, "b": 3, "c": 4}


def test_storage_set_node_properties_empty_dict_keeps_properties(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.set_node_properties("1", {"a": 1})

    storage.set_node_properties("1", {})

    assert storage.node_properties("1") == {"a": 1}


def test_storage_set_node_properties_non_string_key_stores_string(
    storage: Storage,
) -> None:
    storage.add_node("1")
    raw: Any = {7: "x"}

    storage.set_node_properties("1", raw)

    assert storage.node_properties("1") == {"7": "x"}


def test_storage_single_property_methods_non_string_key_use_string(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    eid = ("1", "2", "T", 0)
    name: Any = 7

    storage.set_node_property("1", name, "x")
    storage.set_edge_property(eid, name, "y")

    assert storage.node_properties("1") == {"7": "x"}
    assert storage.node_property("1", name) == "x"
    assert storage.node_property("1", "7") == "x"
    assert storage.edge_properties(eid) == {"7": "y"}
    assert storage.edge_property(eid, name) == "y"
    assert storage.edge_property(eid, "7") == "y"


def test_storage_set_edge_properties_non_string_key_stores_string(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T", 0)
    raw: Any = {7: "x"}

    storage_with_single_edge.set_edge_properties(eid, raw)

    assert storage_with_single_edge.edge_properties(eid) == {"7": "x"}


def test_storage_set_properties_keys_equal_as_strings_keep_last_value(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    eid = ("1", "2", "T", 0)
    raw: Any = {7: 1, "7": "2"}

    storage.set_node_properties("1", raw)
    storage.set_edge_properties(eid, raw)

    assert storage.node_properties("1") == {"7": "2"}
    assert storage.edge_properties(eid) == {"7": "2"}


def test_storage_node_properties_returns_copy(
    storage: Storage,
) -> None:
    storage.add_node("1")

    storage.node_properties("1")["a"] = 1

    assert storage.node_properties("1") == {}


def test_storage_set_node_property_existing_node_sets_value(
    storage: Storage,
) -> None:
    storage.add_node("1")

    storage.set_node_property("1", "name", "main")

    assert storage.node_property("1", "name") == "main"


def test_storage_node_property_absent_key_returns_none(storage: Storage) -> None:
    storage.add_node("1")
    storage.set_node_property("1", "name", "main")

    assert storage.node_property("1", "absent") is None


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.node_properties("9"),  # read every property
        lambda s: s.node_property("9", "name"),  # read one property
        lambda s: s.set_node_properties("9", {"a": 1}),  # merge properties
        lambda s: s.set_node_property("9", "a", 1),  # set one property
    ],
)
def test_storage_node_property_methods_missing_node_raise_node_not_found(
    storage: Storage, call: Callable[[Storage], Any]
) -> None:
    storage.add_node("1")

    with pytest.raises(NodeNotFoundError) as raised:
        call(storage)

    assert raised.value.node_id == "9"
    assert list(storage.nodes()) == ["1"]


# Properties of edges


def test_storage_set_edge_properties_merges_and_overwrites(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_properties(eid, {"a": 1, "b": 2})

    storage_with_single_edge.set_edge_properties(eid, {"b": 3})

    assert storage_with_single_edge.edge_properties(eid) == {"a": 1, "b": 3}


def test_storage_set_edge_properties_empty_dict_keeps_properties(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")
    storage_with_single_edge.set_edge_properties(eid, {"a": 1})

    storage_with_single_edge.set_edge_properties(eid, {})

    assert storage_with_single_edge.edge_properties(eid) == {"a": 1}


def test_storage_edge_properties_returns_copy(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    storage_with_single_edge.edge_properties(eid)["a"] = 1

    assert storage_with_single_edge.edge_properties(eid) == {}


def test_storage_set_edge_property_existing_edge_sets_value(
    storage_with_single_edge: Storage,
) -> None:
    eid = ("1", "2", "T")

    storage_with_single_edge.set_edge_property(eid, "w", 0.5)

    assert storage_with_single_edge.edge_property(eid, "w") == 0.5


def test_storage_edge_property_absent_key_returns_none(
    storage_with_single_edge: Storage,
) -> None:
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "w", 1)

    assert storage_with_single_edge.edge_property(("1", "2", "T"), "absent") is None


@pytest.mark.parametrize(
    "call",
    [
        lambda s, e: s.edge_properties(e),  # read every property
        lambda s, e: s.edge_property(e, "w"),  # read one property
        lambda s, e: s.set_edge_properties(e, {"a": 1}),  # merge properties
        lambda s, e: s.set_edge_property(e, "a", 1),  # set one property
    ],
)
@pytest.mark.parametrize(
    "eid,key",
    [
        (("1", "2", "U"), 0),  # other edge type, 3-tuple
        (("1", "2", "T", 1), 1),  # held triple, other edge key
        (("8", "9", "T", 0), 0),  # endpoints that are not nodes
    ],
)
def test_storage_edge_property_methods_missing_edge_raise_edge_not_found(
    storage_with_single_edge: Storage,
    call: Callable[[Storage, tuple[Any, ...]], Any],
    eid: tuple[Any, ...],
    key: int,
) -> None:
    with pytest.raises(EdgeNotFoundError) as raised:
        call(storage_with_single_edge, eid)

    assert raised.value.edge_type == eid[2]
    assert raised.value.key == key
    assert list(storage_with_single_edge.edges()) == [("1", "2", "T", 0)]
