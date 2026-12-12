"""Tests of loading a Joern schema from JSON (cpg2py._formats.schema).

test_schema_from_json_reads_layout:
    from_json reads a schema file of the dump script layout, named by
    a Path or by its text.
test_schema_from_json_malformed_raises_schema_error:
    A missing key, an unknown type or quantity or an entry that is no
    object raises SchemaError naming the broken element.
test_schema_from_json_invalid_json_raises_schema_error:
    A schema file that is not JSON raises SchemaError.
test_schema_from_json_value_of_other_type_raises_schema_error:
    A version that is no string, an edge property name that is neither
    a string nor null, or defaults that are no object raise
    SchemaError.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._exceptions import SchemaError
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


@pytest.mark.parametrize(
    "as_type",
    [
        Path,  # path object
        str,  # path text
    ],
)
def test_schema_from_json_reads_layout(
    tmp_path: Path, as_type: Callable[[Path], Path | str]
) -> None:
    schema = JoernSchema.from_json(as_type(_write(tmp_path / "s.json", _SMALL)))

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

    with pytest.raises(SchemaError) as excinfo:
        JoernSchema.from_json(path)

    assert len(excinfo.value.problems) == 1
    assert excinfo.value.problems[0].startswith(f"{path}: not JSON: ")


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(version=3),  # version
        lambda d: d["edges"]["CALL"].update(property=3),  # edge property name
        lambda d: d.update(defaults=[]),  # defaults
    ],
)
def test_schema_from_json_value_of_other_type_raises_schema_error(
    tmp_path: Path, change: Any
) -> None:
    data = json.loads(json.dumps(_SMALL))
    change(data)

    with pytest.raises(SchemaError) as excinfo:
        JoernSchema.from_json(_write(tmp_path / "s.json", data))

    # Each row holds one fault, so the error lists one problem.
    assert len(excinfo.value.problems) == 1
