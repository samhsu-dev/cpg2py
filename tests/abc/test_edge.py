"""Tests of the EdgeQuerier edge view (cpg2py._abc.edge).

test_edge_querier_existing_edge_exposes_identifier_parts:
    edge_id, source_id, target_id, edge_type and edge_key name the edge.
test_edge_querier_non_string_components_are_converted:
    The constructor converts each component with str() and takes a
    decimal text as the edge key.
test_edge_querier_parallel_edge_reads_its_own_properties:
    The edge key selects one of two parallel edges.
test_edge_querier_missing_edge_raises_edge_not_found:
    A missing edge raises EdgeNotFoundError with its components.
test_edge_querier_properties_returns_stored_dict:
    properties is the dictionary the storage holds.
test_edge_querier_properties_removed_edge_raises_edge_not_found:
    properties raises EdgeNotFoundError once the edge is removed.
test_edge_querier_first_property_returns_first_non_none:
    The first name with a non-None value wins; else None.
test_edge_querier_first_property_falsy_value_is_returned:
    A falsy value that is not None counts as found.
test_edge_querier_first_property_removed_edge_raises_edge_not_found:
    first_property raises EdgeNotFoundError once the edge is removed.
test_edge_querier_first_property_no_name_removed_edge_returns_none:
    first_property without a name returns None for a removed edge.
test_edge_querier_get_property_reads_one_key:
    get_property gives the value of one key, None when it is absent.
test_edge_querier_get_property_second_name_raises_type_error:
    get_property takes one name; a second name is a TypeError.
test_edge_querier_get_property_removed_edge_raises_edge_not_found:
    get_property raises EdgeNotFoundError once the edge is removed.
test_edge_querier_set_property_existing_edge_sets_value:
    set_property stores one value.
test_edge_querier_set_property_removed_edge_raises_edge_not_found:
    set_property on a removed edge raises EdgeNotFoundError.
test_edge_querier_set_properties_merges_values:
    set_properties merges the dictionary into the stored one.
test_edge_querier_set_properties_removed_edge_raises_edge_not_found:
    set_properties on a removed edge raises EdgeNotFoundError.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import EdgeNotFoundError
from cpg2py._abc import EdgeQuerier, Storage


@pytest.fixture
def edge(storage_with_single_edge: Storage) -> EdgeQuerier:
    """Querier of the edge (1, 2, T)."""
    return EdgeQuerier(storage_with_single_edge, "1", "2", "T")


def test_edge_querier_existing_edge_exposes_identifier_parts(
    edge: EdgeQuerier,
) -> None:
    assert edge.edge_id == ("1", "2", "T", 0)
    assert edge.source_id == "1"
    assert edge.target_id == "2"
    assert edge.edge_type == "T"
    assert edge.edge_key == 0


def test_edge_querier_non_string_components_are_converted(
    storage: Storage,
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "3", 1)

    querier = EdgeQuerier(storage, 1, 2, 3, "1")

    assert querier.edge_id == ("1", "2", "3", 1)


def test_edge_querier_parallel_edge_reads_its_own_properties(
    storage_with_single_edge: Storage,
) -> None:
    eid = storage_with_single_edge.add_edge("1", "2", "T")
    storage_with_single_edge.set_edge_property(eid, "w", 2)

    querier = EdgeQuerier(storage_with_single_edge, "1", "2", "T", 1)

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
def test_edge_querier_missing_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, components: tuple[str, str, str, int]
) -> None:
    with pytest.raises(EdgeNotFoundError) as excinfo:
        EdgeQuerier(storage_with_single_edge, *components)

    error = excinfo.value
    assert (error.source, error.target, error.edge_type, error.key) == components


def test_edge_querier_properties_returns_stored_dict(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.set_edge_properties(("1", "2", "T"), {"a": 1})

    assert edge.properties == {"a": 1}


def test_edge_querier_properties_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        _ = edge.properties

    assert (excinfo.value.edge_type, excinfo.value.key) == ("T", 0)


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
def test_edge_querier_first_property_returns_first_non_none(
    storage_with_single_edge: Storage,
    edge: EdgeQuerier,
    names: tuple[str, ...],
    expected: str | None,
) -> None:
    storage_with_single_edge.set_edge_properties(
        ("1", "2", "T"), {"a": "first", "b": "second", "none": None}
    )

    assert edge.first_property(*names) == expected


@pytest.mark.parametrize(
    "value",
    [
        0,  # zero
        "",  # empty string
        False,  # boolean false
        [],  # empty list
    ],
)
def test_edge_querier_first_property_falsy_value_is_returned(
    storage_with_single_edge: Storage, edge: EdgeQuerier, value: Any
) -> None:
    storage_with_single_edge.set_edge_properties(
        ("1", "2", "T"), {"a": value, "b": "later"}
    )

    found = edge.first_property("a", "b")

    assert found == value
    assert type(found) is type(value)


def test_edge_querier_first_property_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        edge.first_property("w")

    assert excinfo.value.key == 0


def test_edge_querier_first_property_no_name_removed_edge_returns_none(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    assert edge.first_property() is None


@pytest.mark.parametrize(
    "name,expected",
    [
        ("a", "first"),  # key present
        ("none", None),  # value is None
        ("x", None),  # key absent
    ],
)
def test_edge_querier_get_property_reads_one_key(
    storage_with_single_edge: Storage,
    edge: EdgeQuerier,
    name: str,
    expected: str | None,
) -> None:
    storage_with_single_edge.set_edge_properties(
        ("1", "2", "T"), {"a": "first", "none": None}
    )

    assert edge.get_property(name) == expected


def test_edge_querier_get_property_second_name_raises_type_error(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "b", "second")

    with pytest.raises(TypeError) as excinfo:
        edge.get_property("x", "b")  # type: ignore[call-arg]

    assert "positional" in excinfo.value.args[0]


def test_edge_querier_get_property_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        edge.get_property("w")

    assert excinfo.value.key == 0


def test_edge_querier_set_property_existing_edge_sets_value(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    edge.set_property("w", 0.5)

    assert storage_with_single_edge.edge_property(("1", "2", "T"), "w") == 0.5


def test_edge_querier_set_property_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        edge.set_property("w", 1)

    assert excinfo.value.key == 0


@pytest.mark.parametrize(
    "props",
    [
        {"a": 1, "b": "two"},  # several keys
        {},  # empty dictionary
    ],
)
def test_edge_querier_set_properties_merges_values(
    storage_with_single_edge: Storage,
    edge: EdgeQuerier,
    props: dict[str, Any],
) -> None:
    storage_with_single_edge.set_edge_property(("1", "2", "T"), "kept", True)

    edge.set_properties(props)

    assert storage_with_single_edge.edge_properties(("1", "2", "T")) == {
        "kept": True,
        **props,
    }


def test_edge_querier_set_properties_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, edge: EdgeQuerier
) -> None:
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        edge.set_properties({"a": 1})

    assert excinfo.value.key == 0
