"""Tests of the limit of the schema check and of the properties a
node must hold (cpg2py._formats.schema).

test_schema_check_limit_not_positive_int_raises_value_error:
    A limit of 0, a negative limit, a boolean, a float, a text and
    None raise ValueError, for an empty storage, a storage that passes
    and a storage with a problem.
test_schema_check_limit_of_one_collects_one_problem:
    The smallest limit collects one problem.
test_schema_check_absent_property_without_default_is_problem:
    A node lacking one or both properties of property quantity ONE
    that the schema gives no default is reported per property.
test_schema_check_absent_property_with_default_passes:
    A node lacking every property of property quantity ONE that has a
    schema default, and every OPTION and MULTI property, passes.
test_schema_check_held_property_problems_come_before_absent_ones:
    The problems of the properties a node holds come before those of
    the properties it lacks.
test_schema_check_schema_default_null_counts_as_no_default:
    A schema whose defaults give null for a ONE property requires it.
test_save_flatgraph_absent_property_without_default_writes_nothing:
    save_flatgraph raises SchemaError and leaves the path absent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cpg2py import SchemaError, save_flatgraph
from cpg2py._abc import Storage
from cpg2py._formats.schema import (
    JoernSchema,
    PropertyQuantity,
    PropertySpec,
    PropertyType,
)


def _labelled(label: str, **properties: Any) -> Storage:
    """A storage of the node 'n' of a node label and a METHOD 'm'."""
    storage = Storage()
    storage.add_node("m")
    storage.set_node_property("m", "label", "METHOD")
    storage.add_node("n")
    storage.set_node_properties("n", {"label": label, **properties})
    return storage


def _broken() -> Storage:
    storage = Storage()
    storage.add_node("bare")
    return storage


@pytest.mark.parametrize(
    "make", [Storage, lambda: _labelled("CALL"), _broken], ids=["empty", "ok", "bad"]
)
@pytest.mark.parametrize(
    "limit",
    [
        0,  # the boundary below the smallest limit
        -1,  # a negative limit
        True,  # a boolean
        2.0,  # a float with an integer value
        "3",  # a text
        None,  # no value
    ],
)
def test_schema_check_limit_not_positive_int_raises_value_error(
    schema: JoernSchema, make: Any, limit: Any
) -> None:
    with pytest.raises(ValueError) as excinfo:
        schema.check(make(), limit=limit)

    assert not isinstance(excinfo.value, SchemaError)
    assert excinfo.value.args[0] == f"limit must be a positive int, not {limit!r}"


def test_schema_check_limit_of_one_collects_one_problem(schema: JoernSchema) -> None:
    storage = _broken()
    storage.add_node("bare2")

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage, limit=1)

    assert excinfo.value.problems == ["node 'bare': no label property"]


@pytest.mark.parametrize(
    ("held", "absent"),
    [
        ({"node": "m"}, ["tag"]),  # one of the two absent
        ({"tag": "m"}, ["node"]),  # the other one absent
        ({}, ["node", "tag"]),  # both absent, in schema order
    ],
)
def test_schema_check_absent_property_without_default_is_problem(
    schema: JoernSchema, held: dict[str, str], absent: list[str]
) -> None:
    storage = _labelled("TAG_NODE_PAIR", **held)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert excinfo.value.problems == [
        f"node 'n': property '{name}' of TAG_NODE_PAIR is absent"
        " and has no schema default"
        for name in absent
    ]


@pytest.mark.parametrize("label", ["CALL", "METHOD", "FILE", "UNKNOWN"])
def test_schema_check_absent_property_with_default_passes(
    schema: JoernSchema, label: str
) -> None:
    schema.check(_labelled(label))


def test_schema_check_held_property_problems_come_before_absent_ones(
    schema: JoernSchema,
) -> None:
    storage = _labelled("TAG_NODE_PAIR", node="nowhere")

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    first, second = excinfo.value.problems
    assert "'node' must be node identifier" in first
    assert "'tag' of TAG_NODE_PAIR is absent" in second


def test_schema_check_schema_default_null_counts_as_no_default() -> None:
    one = PropertySpec(PropertyType.STRING, PropertyQuantity.ONE)
    schema = JoernSchema("x", {"A": {"P": one, "Q": one}}, {}, {"P": None, "Q": "q"})
    storage = Storage()
    storage.add_node("a")
    storage.set_node_property("a", "label", "A")

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert excinfo.value.problems == [
        "node 'a': property 'P' of A is absent and has no schema default"
    ]


def test_save_flatgraph_absent_property_without_default_writes_nothing(
    tmp_path: Path,
) -> None:
    target = tmp_path / "cpg.bin"

    with pytest.raises(SchemaError) as excinfo:
        save_flatgraph(_labelled("TAG_NODE_PAIR", node="m"), target)

    assert len(excinfo.value.problems) == 1
    assert not target.exists()
