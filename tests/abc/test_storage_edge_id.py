"""Tests of the edge identifier check of Storage
(cpg2py._abc._edge_id).

test_storage_edge_id_malformed_value_raises_value_error:
    Each method with a parameter edge_id raises ValueError for a tuple
    of another length than three or four and for a list or a string.
test_storage_edge_id_refused_key_raises_value_error:
    Each method with a parameter edge_id raises ValueError for an
    edge key the edge key check refuses.
test_storage_remove_edge_five_items_keeps_the_edge:
    A tuple of five items removes no edge.
test_storage_edge_id_three_items_names_key_zero:
    A tuple of three items names the edge with edge key 0.
test_storage_edge_id_accepted_key_forms_name_the_edge:
    An int and ASCII decimal text name the edge key.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from cpg2py._abc import Storage

_CALLS: dict[str, Callable[[Storage, Any], Any]] = {
    "contains_edge": lambda s, e: s.contains_edge(e),
    "remove_edge": lambda s, e: s.remove_edge(e),
    "edge_properties": lambda s, e: s.edge_properties(e),
    "edge_property": lambda s, e: s.edge_property(e, "w"),
    "set_edge_property": lambda s, e: s.set_edge_property(e, "w", 1),
    "set_edge_properties": lambda s, e: s.set_edge_properties(e, {"w": 1}),
}


@pytest.mark.parametrize("method", list(_CALLS))
@pytest.mark.parametrize(
    "edge_id",
    [
        pytest.param((), id="no-item"),
        pytest.param(("1",), id="one-item"),
        pytest.param(("1", "2"), id="two-items"),
        pytest.param(("1", "2", "T", 0, "extra"), id="five-items"),
        pytest.param(["1", "2", "T"], id="list-of-three"),
        pytest.param(["1", "2", "T", 0], id="list-of-four"),
        pytest.param("12T", id="string-of-three"),
        pytest.param(None, id="none"),
    ],
)
def test_storage_edge_id_malformed_value_raises_value_error(
    storage_with_single_edge: Storage, method: str, edge_id: Any
) -> None:
    storage = storage_with_single_edge

    with pytest.raises(ValueError) as excinfo:
        _CALLS[method](storage, edge_id)

    assert "three or four items" in excinfo.value.args[0]
    assert list(storage.edges()) == [("1", "2", "T", 0)]
    assert storage.edge_properties(("1", "2", "T", 0)) == {}


@pytest.mark.parametrize("method", list(_CALLS))
@pytest.mark.parametrize(
    "key",
    [
        pytest.param(False, id="boolean"),
        pytest.param(-1, id="negative"),
        pytest.param(1.0, id="float-of-integer-value"),
        pytest.param(0.5, id="float-with-fraction"),
        pytest.param("x", id="letters"),
    ],
)
def test_storage_edge_id_refused_key_raises_value_error(
    storage_with_single_edge: Storage, method: str, key: Any
) -> None:
    storage = storage_with_single_edge

    with pytest.raises(ValueError) as excinfo:
        _CALLS[method](storage, ("1", "2", "T", key))

    assert "non-negative integer" in excinfo.value.args[0]
    assert list(storage.edges()) == [("1", "2", "T", 0)]


def test_storage_remove_edge_five_items_keeps_the_edge(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    storage.add_edge("1", "2", "T")
    five: Any = (1, 2, "T", 1, "extra")

    with pytest.raises(ValueError) as excinfo:
        storage.remove_edge(five)

    assert "three or four items" in excinfo.value.args[0]
    assert storage.contains_edge(("1", "2", "T", 1))


def test_storage_edge_id_three_items_names_key_zero(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    storage.set_edge_property(("1", "2", "T"), "w", 4)

    assert storage.contains_edge(("1", "2", "T"))
    assert storage.edge_properties(("1", "2", "T", 0)) == {"w": 4}


@pytest.mark.parametrize(
    "key",
    [
        pytest.param(1, id="integer"),
        pytest.param("1", id="decimal-text"),
    ],
)
def test_storage_edge_id_accepted_key_forms_name_the_edge(
    based_storage: Storage, key: Any
) -> None:
    edge_id: Any = (1, 2, "A", key)

    assert based_storage.contains_edge(edge_id)
    assert based_storage.edge_property(edge_id, "w") == 2
    assert based_storage.remove_edge(edge_id)
    assert list(based_storage.out_edges("1")) == [("1", "2", "A", 0)]
