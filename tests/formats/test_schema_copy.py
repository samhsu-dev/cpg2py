"""Tests of pickling and deep copy of a schema (cpg2py._formats.schema).

test_schema_copy_holds_the_same_entries:
    A pickle round trip and copy.deepcopy of the bundled schema and of
    a caller-built schema give another schema with the same version,
    node labels, properties, edge types, edge property keys and
    defaults.
test_schema_copy_is_read_only:
    The copy refuses an assignment to version and a write to the
    mapping that properties returns, and keeps its entries.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable
from typing import Any

import pytest

from cpg2py._formats.schema import (
    JoernSchema,
    PropertyQuantity,
    PropertySpec,
    PropertyType,
)

_NAME = PropertySpec(PropertyType.STRING, PropertyQuantity.ONE)
_ORDER = PropertySpec(PropertyType.INT, PropertyQuantity.ONE)


def _built() -> JoernSchema:
    nodes = {"METHOD": {"NAME": _NAME, "ORDER": _ORDER}, "FILE": {"NAME": _NAME}}
    edges = {"AST": None, "REACHING_DEF": "VARIABLE"}
    return JoernSchema("built", nodes, edges, {"NAME": "<empty>", "ORDER": -1})


def _pickled(schema: JoernSchema) -> JoernSchema:
    copied: JoernSchema = pickle.loads(pickle.dumps(schema))
    return copied


def _entries(schema: JoernSchema) -> tuple[Any, ...]:
    """Every entry the accessors of schema give."""
    properties = {label: dict(schema.properties(label)) for label in schema.node_labels}
    names = {name for specs in properties.values() for name in specs}
    return (
        schema.version,
        schema.node_labels,
        schema.edge_types,
        list(properties.items()),
        {etype: schema.edge_property(etype) for etype in schema.edge_types},
        {name: schema.default(name) for name in names},
    )


_SCHEMAS = [
    # The bundled schema, read from the package file.
    pytest.param(JoernSchema.bundled, id="bundled"),
    # A schema built from the caller's mappings.
    pytest.param(_built, id="caller-built"),
]
_COPIES = [
    pytest.param(_pickled, id="pickle"),
    pytest.param(copy.deepcopy, id="deepcopy"),
]


@pytest.mark.parametrize("make", _SCHEMAS)
@pytest.mark.parametrize("copied", _COPIES)
def test_schema_copy_holds_the_same_entries(
    make: Callable[[], JoernSchema], copied: Callable[[JoernSchema], JoernSchema]
) -> None:
    schema = make()

    result = copied(schema)

    assert result is not schema
    assert _entries(result) == _entries(schema)
    assert result.kind("METHOD") == schema.kind("METHOD")


@pytest.mark.parametrize("make", _SCHEMAS)
@pytest.mark.parametrize("copied", _COPIES)
def test_schema_copy_is_read_only(
    make: Callable[[], JoernSchema], copied: Callable[[JoernSchema], JoernSchema]
) -> None:
    result: Any = copied(make())
    before = _entries(result)

    with pytest.raises(AttributeError) as attribute:
        result.version = "other"
    with pytest.raises(TypeError) as item:
        result.properties("METHOD")["NAME"] = _ORDER

    assert "version" in str(attribute.value)
    assert "mappingproxy" in str(item.value)
    assert _entries(result) == before
