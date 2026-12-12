"""Tests of the NodeQuerier node view (cpg2py._abc.node).

test_node_querier_existing_node_exposes_node_id:
    The querier stores the identifier as a string.
test_node_querier_missing_node_raises_node_not_found:
    A missing node raises NodeNotFoundError carrying its identifier.
test_node_querier_properties_returns_stored_dict:
    properties is the dictionary the storage holds.
test_node_querier_properties_removed_node_raises_node_not_found:
    properties raises NodeNotFoundError once the node is removed.
test_node_querier_first_property_returns_first_non_none:
    The first name with a non-None value wins; else None.
test_node_querier_first_property_falsy_value_is_returned:
    A falsy value that is not None counts as found.
test_node_querier_first_property_removed_node_raises_node_not_found:
    first_property raises NodeNotFoundError once the node is removed.
test_node_querier_first_property_no_name_removed_node_returns_none:
    first_property without a name returns None for a removed node.
test_node_querier_get_property_reads_one_key:
    get_property gives the value of one key, None when it is absent.
test_node_querier_get_property_second_name_raises_type_error:
    get_property takes one name; a second name is a TypeError.
test_node_querier_get_property_removed_node_raises_node_not_found:
    get_property raises NodeNotFoundError once the node is removed.
test_node_querier_set_property_existing_node_sets_value:
    set_property stores one value.
test_node_querier_set_property_removed_node_raises_node_not_found:
    set_property on a removed node raises NodeNotFoundError.
test_node_querier_set_properties_merges_values:
    set_properties merges the dictionary into the stored one.
test_node_querier_set_properties_removed_node_raises_node_not_found:
    set_properties on a removed node raises NodeNotFoundError.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import NodeNotFoundError
from cpg2py._abc import NodeQuerier, Storage


@pytest.fixture
def node(storage: Storage) -> NodeQuerier:
    """Querier of the node 1 of an otherwise empty storage."""
    storage.add_node("1")
    return NodeQuerier(storage, "1")


@pytest.mark.parametrize(
    "raw_id",
    [
        "1",  # string identifier
        1,  # integer identifier, converted with str()
    ],
)
def test_node_querier_existing_node_exposes_node_id(
    storage: Storage, raw_id: Any
) -> None:
    storage.add_node("1")

    assert NodeQuerier(storage, raw_id).node_id == "1"


def test_node_querier_missing_node_raises_node_not_found(
    storage: Storage,
) -> None:
    with pytest.raises(NodeNotFoundError) as excinfo:
        NodeQuerier(storage, "9")

    assert excinfo.value.node_id == "9"


def test_node_querier_properties_returns_stored_dict(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.set_node_properties("1", {"a": 1})

    assert node.properties == {"a": 1}


def test_node_querier_properties_removed_node_raises_node_not_found(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    with pytest.raises(NodeNotFoundError) as excinfo:
        _ = node.properties

    assert excinfo.value.node_id == "1"


@pytest.mark.parametrize(
    "names,expected",
    [
        (("a", "b"), "first"),  # first name present
        (("x", "b"), "second"),  # first name missing
        (("none", "b"), "second"),  # first value is None
        (("x", "y"), None),  # no name present
        ((), None),  # no name given
    ],
)
def test_node_querier_first_property_returns_first_non_none(
    storage: Storage,
    node: NodeQuerier,
    names: tuple[str, ...],
    expected: str | None,
) -> None:
    storage.set_node_properties("1", {"a": "first", "b": "second", "none": None})

    assert node.first_property(*names) == expected


@pytest.mark.parametrize(
    "value",
    [
        0,  # zero
        "",  # empty string
        False,  # boolean false
        [],  # empty list
    ],
)
def test_node_querier_first_property_falsy_value_is_returned(
    storage: Storage, node: NodeQuerier, value: Any
) -> None:
    storage.set_node_properties("1", {"a": value, "b": "later"})

    found = node.first_property("a", "b")

    assert found == value
    assert type(found) is type(value)


def test_node_querier_first_property_removed_node_raises_node_not_found(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    with pytest.raises(NodeNotFoundError) as excinfo:
        node.first_property("name")

    assert excinfo.value.node_id == "1"


def test_node_querier_first_property_no_name_removed_node_returns_none(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    assert node.first_property() is None


@pytest.mark.parametrize(
    "name,expected",
    [
        ("a", "first"),  # key present
        ("none", None),  # value is None
        ("x", None),  # key absent
    ],
)
def test_node_querier_get_property_reads_one_key(
    storage: Storage, node: NodeQuerier, name: str, expected: str | None
) -> None:
    storage.set_node_properties("1", {"a": "first", "none": None})

    assert node.get_property(name) == expected


def test_node_querier_get_property_second_name_raises_type_error(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.set_node_properties("1", {"b": "second"})

    with pytest.raises(TypeError) as excinfo:
        node.get_property("x", "b")  # type: ignore[call-arg]

    assert "positional" in excinfo.value.args[0]


def test_node_querier_get_property_removed_node_raises_node_not_found(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    with pytest.raises(NodeNotFoundError) as excinfo:
        node.get_property("name")

    assert excinfo.value.node_id == "1"


def test_node_querier_set_property_existing_node_sets_value(
    storage: Storage, node: NodeQuerier
) -> None:
    node.set_property("name", "main")

    assert storage.node_property("1", "name") == "main"


def test_node_querier_set_property_removed_node_raises_node_not_found(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    with pytest.raises(NodeNotFoundError) as excinfo:
        node.set_property("name", "main")

    assert excinfo.value.node_id == "1"


@pytest.mark.parametrize(
    "props",
    [
        {"a": 1, "b": "two"},  # several keys
        {},  # empty dictionary
    ],
)
def test_node_querier_set_properties_merges_values(
    storage: Storage, node: NodeQuerier, props: dict[str, Any]
) -> None:
    storage.set_node_property("1", "kept", True)

    node.set_properties(props)

    assert storage.node_properties("1") == {"kept": True, **props}


def test_node_querier_set_properties_removed_node_raises_node_not_found(
    storage: Storage, node: NodeQuerier
) -> None:
    storage.remove_node("1")

    with pytest.raises(NodeNotFoundError) as excinfo:
        node.set_properties({"a": 1})

    assert excinfo.value.node_id == "1"
