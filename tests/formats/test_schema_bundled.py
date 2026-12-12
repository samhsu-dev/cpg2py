"""Tests of the bundled Joern schema lookups (cpg2py._formats.schema).

test_schema_bundled_is_joern_4_0_655:
    The bundled schema has the labels, edge types and defaults of
    Joern 4.0.655, and is loaded once.
test_schema_property_returns_spec_or_none:
    property gives the type and quantity of a property of a label.
test_schema_property_spec_field_assignment_raises_frozen_error:
    Assigning a field of a PropertySpec raises FrozenInstanceError.
test_schema_kind_unknown_label_raises_schema_error:
    kind of a label that the schema lacks raises SchemaError.
test_schema_bundled_attribute_assignment_leaves_bundled_schema_unchanged:
    An assignment to version, node_labels or edge_types, refused or
    not, leaves the bundled schema as it was.
test_schema_bundled_properties_write_leaves_bundled_schema_unchanged:
    A write to the mapping that properties returns, refused or not,
    leaves the bundled schema as it was.
"""

from __future__ import annotations

import contextlib
import dataclasses
from typing import Any

import pytest

from cpg2py._exceptions import SchemaError
from cpg2py._formats.schema import (
    JoernSchema,
    PropertyQuantity,
    PropertySpec,
    PropertyType,
)


def test_schema_bundled_is_joern_4_0_655(schema: JoernSchema) -> None:
    assert JoernSchema.bundled() is schema
    assert schema.version == "4.0.655"
    assert len(schema.node_labels) == 43
    assert len(schema.edge_types) == 34
    assert schema.kind("ANNOTATION") == 0
    assert schema.kind("CALL") == 7
    assert schema.edge_property("REACHING_DEF") == "VARIABLE"
    assert schema.edge_property("AST") is None
    assert schema.default("ORDER") == -1
    assert schema.default("IS_EXTERNAL") is False
    assert schema.default("LINE_NUMBER") is None


@pytest.mark.parametrize(
    ("label", "name", "expected"),
    [
        ("CALL", "NAME", PropertySpec(PropertyType.STRING, PropertyQuantity.ONE)),
        (
            "CALL",
            "LINE_NUMBER",
            PropertySpec(PropertyType.INT, PropertyQuantity.OPTION),
        ),
        (
            "METHOD",
            "IS_EXTERNAL",
            PropertySpec(PropertyType.BOOL, PropertyQuantity.ONE),
        ),
        (
            "META_DATA",
            "OVERLAYS",
            PropertySpec(PropertyType.STRING, PropertyQuantity.MULTI),
        ),
        ("TAG_NODE_PAIR", "node", PropertySpec(PropertyType.REF, PropertyQuantity.ONE)),
        ("FINDING", "evidence", PropertySpec(PropertyType.REF, PropertyQuantity.MULTI)),
        ("CALL", "IS_EXTERNAL", None),  # property of another label
        ("NO_LABEL", "NAME", None),  # unknown label
    ],
)
def test_schema_property_returns_spec_or_none(
    schema: JoernSchema, label: str, name: str, expected: PropertySpec | None
) -> None:
    assert schema.property(label, name) == expected


def test_schema_property_spec_field_assignment_raises_frozen_error() -> None:
    spec = PropertySpec(PropertyType.INT, PropertyQuantity.ONE)

    with pytest.raises(dataclasses.FrozenInstanceError) as of_type:
        spec.type = PropertyType.STRING  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError) as of_quantity:
        spec.quantity = PropertyQuantity.MULTI  # type: ignore[misc]

    assert "'type'" in str(of_type.value)
    assert "'quantity'" in str(of_quantity.value)
    assert spec == PropertySpec(PropertyType.INT, PropertyQuantity.ONE)


def test_schema_kind_unknown_label_raises_schema_error(schema: JoernSchema) -> None:
    with pytest.raises(SchemaError) as excinfo:
        schema.kind("NO_LABEL")

    assert excinfo.value.problems == ["unknown node label 'NO_LABEL'"]


@pytest.mark.parametrize(
    "name",
    [
        "version",  # the Joern version
        "node_labels",  # the node labels
        "edge_types",  # the edge types
    ],
)
def test_schema_bundled_attribute_assignment_leaves_bundled_schema_unchanged(
    name: str,
) -> None:
    schema: Any = JoernSchema.bundled()
    before = getattr(schema, name)

    try:
        with contextlib.suppress(AttributeError):
            setattr(schema, name, ())

        assert getattr(JoernSchema.bundled(), name) == before
    finally:
        # The other tests read the bundled schema of this process.
        with contextlib.suppress(AttributeError):
            setattr(schema, name, before)


def test_schema_bundled_properties_write_leaves_bundled_schema_unchanged() -> None:
    properties: Any = JoernSchema.bundled().properties("CALL")
    name, order = properties["NAME"], properties["ORDER"]

    try:
        with contextlib.suppress(TypeError):
            properties["NAME"] = order

        assert JoernSchema.bundled().property("CALL", "NAME") == name
    finally:
        # The other tests read the bundled schema of this process.
        with contextlib.suppress(TypeError):
            properties["NAME"] = name
