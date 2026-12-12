"""Tests of the check of a property value against its type and
quantity (cpg2py._formats._schema_property).

test_value_problem_value_of_the_type_and_quantity_gives_none:
    A value of each property type, alone or in a list as the property
    quantity states, breaks nothing.
test_value_problem_names_what_the_value_must_be:
    A value of another type, an int outside 32 bits, a bool as an int,
    a reference to no node, a value that is no list and a list holding
    a wrong item each give a text naming what the value must be.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats._schema_property import (
    PropertyQuantity,
    PropertySpec,
    PropertyType,
    value_problem,
)

_ONE, _OPTION, _MULTI = (
    PropertyQuantity.ONE,
    PropertyQuantity.OPTION,
    PropertyQuantity.MULTI,
)


@pytest.mark.parametrize(
    ("ptype", "quantity", "value"),
    [
        pytest.param(PropertyType.INT, _ONE, 2**31 - 1, id="largest-int"),
        pytest.param(PropertyType.INT, _OPTION, -(2**31), id="smallest-int"),
        pytest.param(PropertyType.STRING, _ONE, "", id="text"),
        pytest.param(PropertyType.BOOL, _ONE, False, id="bool"),
        pytest.param(PropertyType.REF, _ONE, "1", id="reference-to-a-node"),
        pytest.param(PropertyType.STRING, _MULTI, [], id="empty-list"),
        pytest.param(PropertyType.INT, _MULTI, [1, 2], id="list-of-int"),
    ],
)
def test_value_problem_value_of_the_type_and_quantity_gives_none(
    storage_with_single_edge: Storage,
    ptype: PropertyType,
    quantity: PropertyQuantity,
    value: Any,
) -> None:
    spec = PropertySpec(ptype, quantity)

    assert value_problem(storage_with_single_edge, spec, value) is None


@pytest.mark.parametrize(
    ("ptype", "quantity", "value", "problem"),
    [
        pytest.param(
            PropertyType.INT, _ONE, "1", "must be int of 32 bits, got '1'", id="text"
        ),
        pytest.param(
            PropertyType.INT, _ONE, True, "must be int of 32 bits, got True", id="bool"
        ),
        pytest.param(
            PropertyType.INT,
            _ONE,
            2**31,
            "must be int of 32 bits, got 2147483648",
            id="int-above-32-bits",
        ),
        pytest.param(
            PropertyType.INT,
            _ONE,
            10**4300,
            "must be int of 32 bits, got <int too long to write>",
            id="int-above-the-digit-limit",
        ),
        pytest.param(
            PropertyType.STRING, _OPTION, 3, "must be string, got 3", id="int-as-text"
        ),
        pytest.param(
            PropertyType.BOOL, _ONE, 1, "must be bool, got 1", id="int-as-bool"
        ),
        pytest.param(
            PropertyType.REF,
            _ONE,
            "9",
            "must be node identifier of the storage, got '9'",
            id="reference-to-no-node",
        ),
        pytest.param(
            PropertyType.STRING,
            _MULTI,
            "a",
            "must be a list of string, got 'a'",
            id="no-list",
        ),
        pytest.param(
            PropertyType.STRING,
            _MULTI,
            ["a", 2],
            "must hold string values, got 2",
            id="list-with-wrong-item",
        ),
    ],
)
def test_value_problem_names_what_the_value_must_be(
    storage_with_single_edge: Storage,
    ptype: PropertyType,
    quantity: PropertyQuantity,
    value: Any,
    problem: str,
) -> None:
    spec = PropertySpec(ptype, quantity)

    assert value_problem(storage_with_single_edge, spec, value) == problem
