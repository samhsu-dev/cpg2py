"""Tests of the node property rule the readers of the export formats
share (NodeTable of cpg2py._formats._export).

test_node_table_builds_properties_by_property_quantity:
    A MULTI property becomes a list, also without a value; a
    single-valued property becomes its one value and is absent without
    a value.
test_node_table_ref_values_become_text:
    The values of a REF property become node identifier text.
test_node_table_property_the_schema_lacks_is_list_when_any_node_holds_two:
    A property the schema lacks is a list in every node once one node
    holds two values, else the one value.
test_node_table_second_value_of_single_valued_property_raises_format_error:
    Two values of a ONE or OPTION property raise FormatError naming
    the node and the property.
test_node_table_default_is_schema_default_of_a_one_property:
    default gives the schema default of a ONE property and None for
    another property quantity or a property the schema lacks.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import FormatError
from cpg2py._abc import Storage
from cpg2py._formats._export import NodeTable
from cpg2py._formats.schema import JoernSchema

# A MULTI property of the node label BLOCK in the bundled schema.
_MULTI = "DYNAMIC_TYPE_HINT_FULL_NAME"


def test_node_table_builds_properties_by_property_quantity(
    schema: JoernSchema,
) -> None:
    table = NodeTable("g.xml", schema)
    # CODE is ONE; COLUMN_NUMBER is OPTION and holds no value.
    table.add("7", "BLOCK", {_MULTI: ["a", "b"], "CODE": ["x"], "COLUMN_NUMBER": []})
    table.add("8", "BLOCK", {_MULTI: []})

    storage = Storage(table.builder().freeze())

    assert storage.node_properties("7") == {
        "label": "BLOCK",
        _MULTI: ["a", "b"],
        "CODE": "x",
    }
    assert storage.node_properties("8") == {"label": "BLOCK", _MULTI: []}


def test_node_table_ref_values_become_text(schema: JoernSchema) -> None:
    table = NodeTable("g.xml", schema)
    table.add("9", "FINDING", {"evidence": [7, 8]})

    storage = Storage(table.builder().freeze())

    assert storage.node_properties("9") == {"label": "FINDING", "evidence": ["7", "8"]}


@pytest.mark.parametrize(
    ("second", "expected"),
    [
        (["b", "c"], (["a"], ["b", "c"])),  # another node holds two values
        (["b"], ("a", "b")),  # every node holds one value
    ],
    ids=["two-values", "one-value"],
)
def test_node_table_property_the_schema_lacks_is_list_when_any_node_holds_two(
    schema: JoernSchema, second: list[str], expected: tuple[Any, Any]
) -> None:
    table = NodeTable("g.xml", schema)
    table.add("1", "BLOCK", {"X_OWN": ["a"]})
    table.add("2", "BLOCK", {"X_OWN": second})

    storage = Storage(table.builder().freeze())

    found = storage.node_property("1", "X_OWN"), storage.node_property("2", "X_OWN")
    assert found == expected


@pytest.mark.parametrize(
    "name",
    [
        "CODE",  # property quantity ONE
        "COLUMN_NUMBER",  # property quantity OPTION
    ],
)
def test_node_table_second_value_of_single_valued_property_raises_format_error(
    schema: JoernSchema, name: str
) -> None:
    table = NodeTable("g.xml", schema)

    with pytest.raises(FormatError) as excinfo:
        table.add("7", "BLOCK", {name: [1, 2]})

    assert excinfo.value.path == "g.xml"
    assert excinfo.value.message == f"node 7: BLOCK.{name} holds 2 values"


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        (("BLOCK", "CODE"), "<empty>"),  # ONE: the schema default
        (("METHOD", "IS_EXTERNAL"), False),  # ONE with a false default
        (("BLOCK", "COLUMN_NUMBER"), None),  # OPTION
        (("BLOCK", _MULTI), None),  # MULTI
        (("BLOCK", "X_OWN"), None),  # the schema lacks the property
    ],
)
def test_node_table_default_is_schema_default_of_a_one_property(
    schema: JoernSchema, case: tuple[str, str], expected: Any
) -> None:
    table = NodeTable("g.xml", schema)

    found = table.default(*case)

    assert found == expected
    assert type(found) is type(expected)
