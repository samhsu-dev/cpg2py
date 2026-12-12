"""Tests of the edge key check (cpg2py._abc._edge_key) and of the
methods that apply it.

test_edge_key_accepted_value_gives_its_integer:
    An int, ASCII decimal digits and an object with __index__ give
    their integer.
test_edge_key_long_decimal_text_gives_its_integer:
    A text of more digits than the digit limit of Python is read.
test_edge_key_str_subclass_of_decimal_digits_gives_its_integer:
    An instance of a subclass of str that holds decimal digits, few
    or more than the digit limit, gives its integer as an int.
test_edge_key_refused_value_raises_value_error:
    A bool, a negative number, any float and other invalid keys
    raise ValueError.
test_storage_add_edge_refused_key_raises_before_node_check:
    add_edge raises ValueError for a refused edge key, also when its
    nodes are absent, and adds nothing.
test_storage_add_edge_accepted_key_forms_name_one_edge:
    The accepted forms of one edge key name one edge.
test_storage_add_edge_key_above_array_range_is_kept:
    An edge key of 2**32 and one of many digits are stored as given.
test_edge_querier_refused_key_raises_value_error:
    The EdgeQuerier constructor raises ValueError for a refused key.
test_edge_querier_accepted_key_forms_name_the_edge:
    The EdgeQuerier constructor takes each accepted form of a key.
test_absent_edge_of_key_above_digit_limit_raises_edge_not_found:
    edge_properties, edge_property, set_edge_property,
    set_edge_properties, the EdgeQuerier constructor and the edge
    method of a graph querier raise EdgeNotFoundError holding the key
    for an absent edge whose key Python refuses to write as text.
test_storage_remove_edge_of_key_above_digit_limit_returns_false:
    remove_edge returns False for such an absent edge.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from cpg2py import EdgeNotFoundError
from cpg2py._abc import EdgeQuerier, GraphQuerier, Storage
from cpg2py._abc._edge_key import edge_key

_MANY_DIGITS = "7" * 4301
_LONG_KEY = 10**4300
_ABSENT = ("1", "2", "T", _LONG_KEY)


class _Indexed:
    """An object that states an integer through __index__."""

    def __init__(self, value: int) -> None:
        self._value = value

    def __index__(self) -> int:
        return self._value


_REFUSED = [
    pytest.param(True, "a boolean", id="true"),
    pytest.param(False, "a boolean", id="false"),
    pytest.param(-1, "a negative number", id="negative-int"),
    pytest.param(2.0, "2.0", id="float-of-integer-value"),
    pytest.param(-1.0, "-1.0", id="negative-float"),
    pytest.param(1.7, "1.7", id="float-with-fraction"),
    pytest.param(float("inf"), "inf", id="infinity"),
    pytest.param(float("nan"), "nan", id="nan"),
    pytest.param("٣", "the text '٣'", id="arabic-indic"),
    pytest.param("", "the text ''", id="empty-text"),
    pytest.param("-1", "the text '-1'", id="text-with-minus"),
    pytest.param("+1", "the text '+1'", id="text-with-plus"),
    pytest.param(" 1", "the text ' 1'", id="text-with-space"),
    pytest.param("1.0", "the text '1.0'", id="text-with-point"),
    pytest.param("bad", "the text 'bad'", id="letters"),
    pytest.param(None, "a value of type NoneType", id="none"),
    pytest.param((1,), "a value of type tuple", id="tuple"),
    pytest.param(_Indexed(-2), "a negative number", id="negative-index"),
]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(0, 0, id="zero"),
        pytest.param(7, 7, id="int"),
        pytest.param("0", 0, id="text-zero"),
        pytest.param("007", 7, id="text-with-leading-zeros"),
        pytest.param(_Indexed(5), 5, id="index"),
        pytest.param(2**64, 2**64, id="int-above-64-bits"),
    ],
)
def test_edge_key_accepted_value_gives_its_integer(value: Any, expected: int) -> None:
    key = edge_key(value)

    assert (type(key), key) == (int, expected)


def test_edge_key_long_decimal_text_gives_its_integer() -> None:
    key = edge_key(_MANY_DIGITS)

    assert key % 10**6 == 777777
    assert key // 10**4300 == 7


class _Text(str):
    """A subclass of str."""


@pytest.mark.parametrize(
    "digits",
    [
        pytest.param("042", id="short"),
        pytest.param(_MANY_DIGITS, id="above-the-digit-limit"),
    ],
)
def test_edge_key_str_subclass_of_decimal_digits_gives_its_integer(
    digits: str,
) -> None:
    key = edge_key(_Text(digits))

    assert type(key) is int
    assert key == edge_key(digits)


@pytest.mark.parametrize(("value", "reason"), _REFUSED)
def test_edge_key_refused_value_raises_value_error(value: Any, reason: str) -> None:
    with pytest.raises(ValueError) as excinfo:
        edge_key(value)

    assert excinfo.value.args == (
        f"an edge key is a non-negative integer, not {reason}",
    )


_REFUSED_NUMBERS = [pytest.param(row.values[0], id=row.id) for row in _REFUSED[:8]]


@pytest.mark.parametrize("value", _REFUSED_NUMBERS)
@pytest.mark.parametrize(
    "nodes",
    [
        pytest.param(("1", "2"), id="nodes-present"),
        pytest.param((), id="nodes-absent"),
    ],
)
def test_storage_add_edge_refused_key_raises_before_node_check(
    storage: Storage, nodes: tuple[str, ...], value: Any
) -> None:
    for nid in nodes:
        storage.add_node(nid)

    with pytest.raises(ValueError) as excinfo:
        storage.add_edge("1", "2", "T", value)

    assert "non-negative integer" in excinfo.value.args[0]
    assert storage.edge_count() == 0


def test_storage_add_edge_accepted_key_forms_name_one_edge(
    storage_with_single_edge: Storage,
) -> None:
    storage = storage_with_single_edge
    forms: list[Any] = [3, "3", "03", _Indexed(3)]

    added = [storage.add_edge("1", "2", "T", form) for form in forms]

    assert added == [("1", "2", "T", 3)] * len(forms)
    assert [type(edge[3]) for edge in added] == [int] * len(forms)
    assert storage.edge_count() == 2


@pytest.mark.parametrize(
    "key",
    [
        pytest.param(2**32, id="first-above-32-bits"),
        pytest.param(int("9" * 600) ** 8, id="many-digits"),
    ],
)
def test_storage_add_edge_key_above_array_range_is_kept(
    storage_with_single_edge: Storage, key: int
) -> None:
    storage = storage_with_single_edge

    added = storage.add_edge("1", "2", "T", key)
    storage.set_edge_property(added, "w", 1)

    assert added[3] == key
    assert storage.contains_edge(("1", "2", "T", key))
    assert storage.edge_property(("1", "2", "T", key), "w") == 1
    assert not storage.contains_edge(("1", "2", "T", key + 1))


@pytest.mark.parametrize("value", _REFUSED_NUMBERS)
def test_edge_querier_refused_key_raises_value_error(
    storage_with_single_edge: Storage, value: Any
) -> None:
    with pytest.raises(ValueError) as excinfo:
        EdgeQuerier(storage_with_single_edge, "1", "2", "T", value)

    assert "non-negative integer" in excinfo.value.args[0]


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(1, id="int"),
        pytest.param("1", id="text"),
    ],
)
def test_edge_querier_accepted_key_forms_name_the_edge(
    storage_with_single_edge: Storage, value: Any
) -> None:
    storage_with_single_edge.add_edge("1", "2", "T")

    querier = EdgeQuerier(storage_with_single_edge, "1", "2", "T", value)

    assert querier.edge_id == ("1", "2", "T", 1)
    assert type(querier.edge_key) is int


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda s, g: s.edge_properties(_ABSENT), id="edge_properties"),
        pytest.param(lambda s, g: s.edge_property(_ABSENT, "w"), id="edge_property"),
        pytest.param(
            lambda s, g: s.set_edge_property(_ABSENT, "w", 1), id="set_edge_property"
        ),
        pytest.param(
            lambda s, g: s.set_edge_properties(_ABSENT, {"w": 1}),
            id="set_edge_properties",
        ),
        pytest.param(lambda s, g: EdgeQuerier(s, *_ABSENT), id="edge-querier"),
        pytest.param(lambda s, g: g(s).edge(*_ABSENT), id="graph-querier-edge"),
    ],
)
def test_absent_edge_of_key_above_digit_limit_raises_edge_not_found(
    storage_with_single_edge: Storage,
    graph_type: type[GraphQuerier[Any, Any]],
    call: Callable[..., Any],
) -> None:
    with pytest.raises(EdgeNotFoundError) as excinfo:
        call(storage_with_single_edge, graph_type)

    assert excinfo.value.key == _LONG_KEY
    assert "too long to write" in str(excinfo.value)


def test_storage_remove_edge_of_key_above_digit_limit_returns_false(
    storage_with_single_edge: Storage,
) -> None:
    assert storage_with_single_edge.remove_edge(_ABSENT) is False
    assert storage_with_single_edge.edge_count() == 1
