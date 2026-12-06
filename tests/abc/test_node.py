"""Tests of the AbcNodeQuerier node view (cpg2py._abc.node).

test_abc_node_querier_existing_node_exposes_node_id:
    The querier stores the identifier as a string.
test_abc_node_querier_missing_node_raises_node_not_found:
    A missing node raises NodeNotFoundError carrying its identifier.
test_abc_node_querier_properties_returns_stored_dict:
    properties is the dictionary the storage holds.
test_abc_node_querier_properties_removed_node_returns_none:
    properties is None once the node is removed.
test_abc_node_querier_get_property_returns_first_non_none:
    The first name with a non-None value wins; else None.
test_abc_node_querier_get_property_falsy_value_is_returned:
    A falsy value that is not None counts as found.
test_abc_node_querier_set_property_existing_node_sets_value:
    set_property stores one value and returns True.
test_abc_node_querier_set_property_removed_node_returns_false:
    set_property on a removed node returns False.
test_abc_node_querier_set_properties_merges_values:
    set_properties merges the dictionary and returns True.
test_abc_node_querier_set_properties_removed_node_returns_false:
    set_properties on a removed node returns False.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import NodeNotFoundError
from cpg2py._abc import AbcNodeQuerier, Storage


@pytest.fixture
def node(storage: Storage) -> AbcNodeQuerier:
    """Querier of the node 1 of an otherwise empty storage."""
    storage.add_node("1")
    return AbcNodeQuerier(storage, "1")


@pytest.mark.parametrize(
    "raw_id",
    [
        "1",  # string identifier
        1,  # integer identifier, converted with str()
    ],
)
def test_abc_node_querier_existing_node_exposes_node_id(
    storage: Storage, raw_id: Any
) -> None:
    storage.add_node("1")

    assert AbcNodeQuerier(storage, raw_id).node_id == "1"


def test_abc_node_querier_missing_node_raises_node_not_found(
    storage: Storage,
) -> None:
    with pytest.raises(NodeNotFoundError) as excinfo:
        AbcNodeQuerier(storage, "9")

    assert excinfo.value.node_id == "9"


def test_abc_node_querier_properties_returns_stored_dict(
    storage: Storage, node: AbcNodeQuerier
) -> None:
    storage.set_node_props("1", {"a": 1})

    assert node.properties == {"a": 1}


def test_abc_node_querier_properties_removed_node_returns_none(
    storage: Storage, node: AbcNodeQuerier
) -> None:
    storage.remove_node("1")

    assert node.properties is None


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
def test_abc_node_querier_get_property_returns_first_non_none(
    storage: Storage,
    node: AbcNodeQuerier,
    names: tuple[str, ...],
    expected: str | None,
) -> None:
    storage.set_node_props("1", {"a": "first", "b": "second", "none": None})

    assert node.get_property(*names) == expected


@pytest.mark.parametrize(
    "value",
    [
        0,  # zero
        "",  # empty string
        False,  # boolean false
    ],
)
def test_abc_node_querier_get_property_falsy_value_is_returned(
    storage: Storage, node: AbcNodeQuerier, value: Any
) -> None:
    storage.set_node_props("1", {"a": value, "b": "later"})

    assert node.get_property("a", "b") == value


def test_abc_node_querier_set_property_existing_node_sets_value(
    storage: Storage, node: AbcNodeQuerier
) -> None:
    assert node.set_property("name", "main") is True
    assert storage.get_node_prop("1", "name") == "main"


def test_abc_node_querier_set_property_removed_node_returns_false(
    storage: Storage, node: AbcNodeQuerier
) -> None:
    storage.remove_node("1")

    assert node.set_property("name", "main") is False


@pytest.mark.parametrize(
    "props",
    [
        {"a": 1, "b": "two"},  # several keys
        {},  # empty dictionary
    ],
)
def test_abc_node_querier_set_properties_merges_values(
    storage: Storage, node: AbcNodeQuerier, props: dict[str, Any]
) -> None:
    storage.set_node_prop("1", "kept", True)

    assert node.set_properties(props) is True
    assert storage.get_node_props("1") == {"kept": True, **props}


def test_abc_node_querier_set_properties_removed_node_returns_false(
    storage: Storage, node: AbcNodeQuerier
) -> None:
    storage.remove_node("1")

    assert node.set_properties({"a": 1}) is False
