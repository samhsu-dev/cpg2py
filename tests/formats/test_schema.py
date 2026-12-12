"""Tests of the Joern schema and its check (cpg2py._formats.schema).

test_schema_bundled_is_joern_4_0_655:
    The bundled schema has the labels, edge types and defaults of
    Joern 4.0.655, and is loaded once.
test_schema_property_returns_spec_or_none:
    property gives the type and quantity of a property of a label.
test_schema_property_spec_field_assignment_raises_frozen_error:
    Assigning a field of a PropertySpec raises FrozenInstanceError.
test_schema_kind_unknown_label_raises_schema_error:
    kind of a label that the schema lacks raises SchemaError.
test_schema_from_json_reads_layout:
    from_json reads a schema file of the dump script layout.
test_schema_from_json_malformed_raises_schema_error:
    A missing key, an unknown type or quantity or an entry that is no
    object raises SchemaError naming the broken element.
test_schema_from_json_invalid_json_raises_schema_error:
    A schema file that is not JSON raises SchemaError.
test_schema_check_joern_storage_passes:
    The storage read from the flatgraph sample passes the check.
test_schema_check_problem_names_element:
    Each rule of the schema check reports the node or edge breaking it,
    including an int outside 32 bits and an edge property value that
    is not a string.
test_schema_check_reference_naming_no_node_is_problem:
    A reference property value must name a node of the storage.
test_schema_check_valid_values_pass:
    Values of every schema type and quantity pass, ints at both ends of
    the 32-bit range included.
test_schema_check_stops_at_limit:
    At most limit problems are collected.
test_schema_check_default_limit_collects_at_most_20_problems:
    Without a limit, 19, 20 and 21 problems give 19, 20 and 20.
test_schema_check_limit_keeps_first_problems_nodes_before_edges:
    A limit keeps the first problems, those of the nodes in storage
    order before those of the edges.
test_schema_bundled_properties_write_leaves_bundled_schema_unchanged:
    Disabled reproduction: a write to the mapping that properties
    returns, refused or not, leaves the bundled schema as it was.
test_schema_check_unhashable_label_or_long_int_raises_schema_error:
    Disabled reproduction: a label that is a list or a dictionary, or
    an int value of 4301 digits, raises SchemaError naming the node.
test_schema_from_json_value_of_other_type_raises_schema_error:
    Disabled reproduction: a version that is no string, an edge
    property name that is neither a string nor null, or defaults that
    are no object raise SchemaError.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import SchemaError
from cpg2py._formats import flatgraph
from cpg2py._formats.schema import (
    JoernSchema,
    PropertyQuantity,
    PropertySpec,
    PropertyType,
)

_SMALL: dict[str, Any] = {
    "version": "test",
    "nodes": {
        "CALL": {
            "NAME": {"type": "string", "quantity": "one"},
            "LINE_NUMBER": {"type": "int", "quantity": "option"},
        },
        "METHOD": {"IS_EXTERNAL": {"type": "bool", "quantity": "one"}},
    },
    "edges": {"CALL": {"property": None}, "REACHING_DEF": {"property": "VARIABLE"}},
    "defaults": {"NAME": "<empty>", "IS_EXTERNAL": False},
}


def _write(path: Path, data: Any) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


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

    with pytest.raises(dataclasses.FrozenInstanceError):
        spec.type = PropertyType.STRING  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        spec.quantity = PropertyQuantity.MULTI  # type: ignore[misc]

    assert spec == PropertySpec(PropertyType.INT, PropertyQuantity.ONE)


def test_schema_kind_unknown_label_raises_schema_error(schema: JoernSchema) -> None:
    with pytest.raises(SchemaError, match="NO_LABEL"):
        schema.kind("NO_LABEL")


def test_schema_from_json_reads_layout(tmp_path: Path) -> None:
    schema = JoernSchema.from_json(_write(tmp_path / "s.json", _SMALL))

    assert schema.version == "test"
    assert schema.node_labels == ("CALL", "METHOD")
    assert schema.edge_types == ("CALL", "REACHING_DEF")
    assert schema.kind("METHOD") == 1
    assert schema.property("CALL", "LINE_NUMBER") == PropertySpec(
        PropertyType.INT, PropertyQuantity.OPTION
    )
    assert schema.default("NAME") == "<empty>"


@pytest.mark.parametrize(
    ("change", "element"),
    [
        (lambda d: d.pop("nodes"), "schema: missing key 'nodes'"),
        (lambda d: d.pop("version"), "schema: missing key 'version'"),
        (
            lambda d: d["nodes"]["CALL"]["NAME"].update(type="float"),
            "property CALL.NAME",
        ),
        (
            lambda d: d["nodes"]["CALL"]["NAME"].update(quantity="many"),
            "property CALL.NAME",
        ),
        (lambda d: d["nodes"].update(METHOD=3), "node label METHOD"),
        (lambda d: d["edges"]["CALL"].pop("property"), "edge type CALL"),
    ],
)
def test_schema_from_json_malformed_raises_schema_error(
    tmp_path: Path, change: Any, element: str
) -> None:
    data = json.loads(json.dumps(_SMALL))
    change(data)

    with pytest.raises(SchemaError) as excinfo:
        JoernSchema.from_json(_write(tmp_path / "s.json", data))

    (problem,) = excinfo.value.problems
    assert element in problem


def test_schema_from_json_invalid_json_raises_schema_error(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(SchemaError):
        JoernSchema.from_json(path)


def test_schema_check_joern_storage_passes(tiny_fg: Path, schema: JoernSchema) -> None:
    schema.check(Storage(flatgraph.read(tiny_fg, schema)))


def _storage() -> Storage:
    """Two CALL nodes, a METHOD node and a CALL edge between them."""
    storage = Storage()
    for nid, label in (("c1", "CALL"), ("c2", "CALL"), ("m1", "METHOD")):
        storage.add_node(nid)
        storage.set_node_property(nid, "label", label)
    storage.add_edge("c1", "m1", "CALL")
    return storage


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (lambda s: s.set_node_property("c1", "label", "CALLER"), ["c1", "CALLER"]),
        (lambda s: s.add_node("bare"), ["bare", "label"]),
        (lambda s: s.set_node_property("c1", "CODE", 3), ["c1", "CODE", "string"]),
        (lambda s: s.set_node_property("c1", "ORDER", "1"), ["c1", "ORDER", "int"]),
        (lambda s: s.set_node_property("c1", "ORDER", True), ["c1", "ORDER", "int"]),
        (lambda s: s.set_node_property("m1", "IS_EXTERNAL", 1), ["m1", "IS_EXTERNAL"]),
        (
            lambda s: s.set_node_property("c1", "IS_EXTERNAL", False),
            ["c1", "IS_EXTERNAL", "CALL"],
        ),
        (
            lambda s: s.set_node_property("c1", "POSSIBLE_TYPES", "int"),
            ["c1", "POSSIBLE_TYPES", "list"],
        ),
        (
            lambda s: s.set_node_property("c1", "POSSIBLE_TYPES", ["int", 2]),
            ["c1", "POSSIBLE_TYPES", "string"],
        ),
        (lambda s: s.set_node_property("c1", "NAME", ["a"]), ["c1", "NAME", "string"]),
        (lambda s: s.add_edge("c1", "c2", "CALLS"), ["c1", "c2", "CALLS"]),
        (
            lambda s: s.set_edge_property(("c1", "m1", "CALL"), "VARIABLE", "x"),
            ["c1", "m1", "VARIABLE"],
        ),
        (lambda s: s.set_node_property("c1", "ORDER", 2**31), ["c1", "ORDER", "32"]),
        (lambda s: s.set_node_property("c1", "ORDER", -(2**31) - 1), ["ORDER", "32"]),
        (
            lambda s: (
                s.add_edge("c1", "c2", "REACHING_DEF"),
                s.set_edge_property(("c1", "c2", "REACHING_DEF"), "VARIABLE", 3),
            ),
            ["c1", "c2", "VARIABLE", "string"],
        ),
    ],
)
def test_schema_check_problem_names_element(
    schema: JoernSchema, change: Any, words: list[str]
) -> None:
    storage = _storage()
    change(storage)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert len(excinfo.value.problems) == 1
    for word in words:
        assert word in excinfo.value.problems[0]


def test_schema_check_reference_naming_no_node_is_problem(
    schema: JoernSchema,
) -> None:
    storage = _storage()
    storage.add_node("t")
    storage.set_node_properties("t", {"label": "TAG_NODE_PAIR", "node": "nowhere"})

    with pytest.raises(SchemaError, match="nowhere"):
        schema.check(storage)


def test_schema_check_valid_values_pass(schema: JoernSchema) -> None:
    storage = _storage()
    storage.set_node_properties(
        "c1",
        {"NAME": "f", "ORDER": 2**31 - 1, "POSSIBLE_TYPES": ["int"], "LINE_NUMBER": 3},
    )
    storage.set_node_property("c2", "ORDER", -(2**31))
    storage.set_node_property("m1", "IS_EXTERNAL", True)
    storage.add_node("t")
    storage.set_node_properties(
        "t", {"label": "TAG_NODE_PAIR", "node": "m1", "tag": "c2"}
    )
    storage.add_edge("c1", "c2", "REACHING_DEF")
    storage.set_edge_property(("c1", "c2", "REACHING_DEF"), "VARIABLE", "x")

    schema.check(storage)


def test_schema_check_stops_at_limit(schema: JoernSchema) -> None:
    storage = Storage()
    for i in range(5):
        storage.add_node(str(i))

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage, limit=3)

    assert len(excinfo.value.problems) == 3


@pytest.mark.parametrize(
    ("unlabelled", "collected"),
    [
        (19, 19),  # one below the default limit
        (20, 20),  # the default limit
        (21, 20),  # one above the default limit
    ],
)
def test_schema_check_default_limit_collects_at_most_20_problems(
    schema: JoernSchema, unlabelled: int, collected: int
) -> None:
    storage = Storage()
    for i in range(unlabelled):
        storage.add_node(str(i))

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert len(excinfo.value.problems) == collected


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_schema_check_limit_keeps_first_problems_nodes_before_edges(
    schema: JoernSchema, limit: int
) -> None:
    storage = _storage()
    storage.add_node("bare")
    storage.set_node_property("c2", "ORDER", "1")
    storage.add_edge("c1", "c2", "CALLS")
    in_order = ["c2", "bare", "CALLS"]

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage, limit=limit)

    problems = excinfo.value.problems
    assert len(problems) == limit
    for problem, word in zip(problems, in_order):
        assert word in problem


@pytest.mark.xfail(
    strict=True,
    reason="JoernSchema.properties returns the dictionary the schema holds, "
    "so a write to it changes the cached bundled schema",
)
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


@pytest.mark.xfail(
    strict=True,
    reason="JoernSchema.check raises the TypeError of looking up a label "
    "that is not hashable, and the ValueError of writing an int of more "
    "than 4300 digits into the problem text",
)
@pytest.mark.parametrize(
    ("key", "value"),
    [("label", []), ("label", {}), ("ORDER", 10**4300)],
    ids=["list-label", "dict-label", "int-of-4301-digits"],
)
def test_schema_check_unhashable_label_or_long_int_raises_schema_error(
    schema: JoernSchema, key: str, value: Any
) -> None:
    storage = _storage()
    storage.set_node_property("c1", key, value)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert "c1" in excinfo.value.problems[0]


@pytest.mark.xfail(
    strict=True,
    reason="JoernSchema.from_json does not check the type of version, of an "
    "edge property name or of defaults, and loads the file",
)
@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(version=3),
        lambda d: d["edges"]["CALL"].update(property=3),
        lambda d: d.update(defaults=[]),
    ],
)
def test_schema_from_json_value_of_other_type_raises_schema_error(
    tmp_path: Path, change: Any
) -> None:
    data = json.loads(json.dumps(_SMALL))
    change(data)

    with pytest.raises(SchemaError):
        JoernSchema.from_json(_write(tmp_path / "s.json", data))
