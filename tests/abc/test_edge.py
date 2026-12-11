"""Tests of the AbcEdgeQuerier edge view (cpg2py._abc.edge).

test_abc_edge_querier_existing_edge_exposes_identifier_parts:
    edge_id, from_nid, to_nid, edge_type and edge_key name the edge.
test_abc_edge_querier_non_string_components_are_converted:
    The constructor converts each component with str() and the edge
    key with int().
test_abc_edge_querier_parallel_edge_reads_its_own_properties:
    The edge key selects one of two parallel edges.
test_abc_edge_querier_missing_edge_raises_edge_not_found:
    A missing edge raises EdgeNotFoundError with its components.
test_abc_edge_querier_properties_returns_stored_dict:
    properties is the dictionary the storage holds.
test_abc_edge_querier_properties_removed_edge_returns_none:
    properties is None once the edge is removed.
test_abc_edge_querier_get_property_returns_first_non_none:
    The first name with a non-None value wins; else None.
test_abc_edge_querier_get_property_falsy_value_is_returned:
    A falsy value that is not None counts as found.
test_abc_edge_querier_set_property_existing_edge_sets_value:
    set_property stores one value and returns True.
test_abc_edge_querier_set_property_removed_edge_returns_false:
    set_property on a removed edge returns False.
test_abc_edge_querier_set_properties_merges_values:
    set_properties merges the dictionary and returns True.
test_abc_edge_querier_set_properties_removed_edge_returns_false:
    set_properties on a removed edge returns False.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import EdgeNotFoundError
from cpg2py._abc import AbcEdgeQuerier, Storage


@pytest.fixture
def edge(storage_with_single_edge: Storage) -> AbcEdgeQuerier:
    """Querier of the edge (1, 2, T)."""
    return AbcEdgeQuerier(storage_with_single_edge, "1", "2", "T")


def test_abc_edge_querier_existing_edge_exposes_identifier_parts(
    edge: AbcEdgeQuerier,
) -> None:
    assert edge.edge_id == ("1", "2", "T", 0)
    assert edge.from_nid == "1"
    assert edge.to_nid == "2"
    assert edge.edge_type == "T"
    assert edge.edge_key == 0


def test_abc_edge_querier_non_string_components_are_converted(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge(("1", "2", "3", 1))

    querier = AbcEdgeQuerier(storage, 1, 2, 3, "1")

    assert querier.edge_id == ("1", "2", "3", 1)


def test_abc_edge_querier_parallel_edge_reads_its_own_properties(
    storage_with_single_edge: Storage,
) -> None:
    eid = storage_with_single_edge.new_edge("1", "2", "T")
    assert eid is not None
    storage_with_single_edge.set_edge_prop(eid, "w", 2)

    querier = AbcEdgeQuerier(storage_with_single_edge, "1", "2", "T", 1)

    assert querier.edge_key == 1
    assert querier.get_property("w") == 2


@pytest.mark.parametrize(
    "components",
    [
        ("1", "2", "U", 0),  # type differs
        ("2", "1", "T", 0),  # direction reversed
        ("1", "9", "T", 0),  # target missing
        ("1", "2", "T", 1),  # edge key differs
    ],
)
def test_abc_edge_querier_missing_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, components: tuple[str, str, str, int]
) -> None:
    with pytest.raises(EdgeNotFoundError) as excinfo:
        AbcEdgeQuerier(storage_with_single_edge, *components)

    error = excinfo.value
    assert (error.from_id, error.to_id, error.edge_type, error.key) == components


def test_abc_edge_querier_properties_returns_stored_dict(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier
) -> None:
    storage_with_single_edge.set_edge_props(("1", "2", "T"), {"a": 1})

    assert edge.properties == {"a": 1}


def test_abc_edge_querier_properties_removed_edge_returns_none(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert edge.properties is None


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
def test_abc_edge_querier_get_property_returns_first_non_none(
    storage_with_single_edge: Storage,
    edge: AbcEdgeQuerier,
    names: tuple[str, ...],
    expected: str | None,
) -> None:
    storage_with_single_edge.set_edge_props(
        ("1", "2", "T"), {"a": "first", "b": "second", "none": None}
    )

    assert edge.get_property(*names) == expected


@pytest.mark.parametrize(
    "value",
    [
        0,  # zero
        "",  # empty string
        False,  # boolean false
    ],
)
def test_abc_edge_querier_get_property_falsy_value_is_returned(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier, value: Any
) -> None:
    storage_with_single_edge.set_edge_props(("1", "2", "T"), {"a": value, "b": "later"})

    assert edge.get_property("a", "b") == value


def test_abc_edge_querier_set_property_existing_edge_sets_value(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier
) -> None:
    assert edge.set_property("w", 0.5) is True
    assert storage_with_single_edge.get_edge_prop(("1", "2", "T"), "w") == 0.5


def test_abc_edge_querier_set_property_removed_edge_returns_false(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert edge.set_property("w", 1) is False


@pytest.mark.parametrize(
    "props",
    [
        {"a": 1, "b": "two"},  # several keys
        {},  # empty dictionary
    ],
)
def test_abc_edge_querier_set_properties_merges_values(
    storage_with_single_edge: Storage,
    edge: AbcEdgeQuerier,
    props: dict[str, Any],
) -> None:
    storage_with_single_edge.set_edge_prop(("1", "2", "T"), "kept", True)

    assert edge.set_properties(props) is True
    assert storage_with_single_edge.get_edge_props(("1", "2", "T")) == {
        "kept": True,
        **props,
    }


def test_abc_edge_querier_set_properties_removed_edge_returns_false(
    storage_with_single_edge: Storage, edge: AbcEdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert edge.set_properties({"a": 1}) is False
