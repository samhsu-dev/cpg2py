"""Tests of the property encoding of the flatgraph writer
(cpg2py._formats._flatgraph_writer).

test_flatgraph_write_invalid_integer_default_raises_value_error:
    A non-ASCII digit in a default fails like other invalid text.
test_flatgraph_write_reference_values_follow_renamed_nodes:
    A reference property value is written as the new identifier of
    its target.
test_flatgraph_write_edge_without_property_gets_schema_default:
    An edge of a type with an edge property but without the property
    reads back with the schema default "<empty>".
test_flatgraph_write_non_ascii_string_round_trips:
    The string pool stores UTF-8 bytes.
test_flatgraph_write_moved_node_keeps_self_loop_and_limit_values:
    A node that moves to a position of its own kind reads back under
    its new identifier with its self-loop under edge key 0, its
    values at both ends of the 32-bit range, a long non-ASCII string
    and the schema defaults; the written storage stays unchanged.
test_flatgraph_write_multi_valued_count_zero_reads_as_list:
    A node lacking a multi-valued property another node of its label
    holds reads back with an empty list, and an empty list no node of
    its label extends reads back as absent (model.md Flatgraph file).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py import PropertyQuantity, PropertySpec, PropertyType, save_flatgraph
from cpg2py._abc import Storage
from cpg2py._formats.schema import JoernSchema

_Read = Callable[[Path, JoernSchema], Storage]
_Write = Callable[[Storage, Path, JoernSchema], dict[str, str]]
_NodeId = Callable[[JoernSchema, str, int], str]
_Snapshot = Callable[[Storage], Any]


@pytest.mark.parametrize("default", ["x", "٣"])
def test_flatgraph_write_invalid_integer_default_raises_value_error(
    tmp_path: Path, default: str
) -> None:
    spec = PropertySpec(PropertyType.INT, PropertyQuantity.ONE)
    schema = JoernSchema("test", {"CALL": {"ORDER": spec}}, {}, {"ORDER": default})
    storage = Storage()
    storage.add_node("1")
    storage.set_node_property("1", "label", "CALL")
    path = tmp_path / "cpg.bin"

    with pytest.raises(ValueError) as excinfo:
        save_flatgraph(storage, path, schema=schema)

    assert repr(default) in excinfo.value.args[0]
    assert not path.exists()


def test_flatgraph_write_reference_values_follow_renamed_nodes(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    node_by_property: Callable[..., str],
) -> None:
    greet = node_by_property(tiny, "METHOD", ("NAME", "greet"))
    for nid, props in (
        ("tag", {"label": "TAG", "NAME": "source", "VALUE": ""}),
        ("pair", {"label": "TAG_NODE_PAIR", "node": greet, "tag": "tag"}),
        ("finding", {"label": "FINDING", "evidence": [greet, "tag", "pair"]}),
    ):
        tiny.add_node(nid)
        tiny.set_node_properties(nid, props)
    schema.check(tiny)

    renamed = write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    pair = back.node_properties(renamed["pair"])
    assert (pair["node"], pair["tag"]) == (greet, renamed["tag"])
    assert back.node_property(renamed["finding"], "evidence") == [
        greet,
        renamed["tag"],
        renamed["pair"],
    ]


def test_flatgraph_write_edge_without_property_gets_schema_default(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    src, dst = flatgraph_id(schema, "CALL", 0), flatgraph_id(schema, "CALL", 1)
    eid = tiny.add_edge(src, dst, "REACHING_DEF")

    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    assert read_flatgraph(tmp_path / "cpg.bin", schema).edge_properties(eid) == {
        "VARIABLE": schema.default("VARIABLE")
    }
    assert schema.default("VARIABLE") == "<empty>"


def test_flatgraph_write_non_ascii_string_round_trips(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
    storage_snapshot: _Snapshot,
) -> None:
    call = flatgraph_id(schema, "CALL", 0)
    tiny.set_node_property(call, "CODE", '$t = "héllo 世界"')
    expected = storage_snapshot(tiny)

    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert back.node_property(call, "CODE") == '$t = "héllo 世界"'
    assert storage_snapshot(tiny) == expected
    assert storage_snapshot(back) == expected


# Properties of a METHOD node at the limits of their types: a string
# of more than 65535 UTF-8 bytes and the smallest and largest 32-bit
# integers.
_LIMIT_PROPS = {
    "label": "METHOD",
    "CODE": "é世" * 70_000,
    "LINE_NUMBER": 2**31 - 1,
    "COLUMN_NUMBER": -(2**31),
}


def test_flatgraph_write_moved_node_keeps_self_loop_and_limit_values(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
    storage_snapshot: _Snapshot,
) -> None:
    old, new = flatgraph_id(schema, "CALL", 3), flatgraph_id(schema, "METHOD", 0)
    props = dict(_LIMIT_PROPS)
    storage = Storage()
    storage.add_node(old)
    storage.set_node_properties(old, props)
    storage.add_edge(old, old, "CALL", 6)
    schema.check(storage)
    expected = {"nodes": {old: props}, "edges": {(old, old, "CALL", 6): {}}}

    renamed = write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert renamed == {old: new}
    assert list(back.nodes()) == [new]
    assert list(back.edges()) == [(new, new, "CALL", 0)]
    read = back.node_properties(new)
    assert {key: read[key] for key in props} == props
    assert read["NAME"] == "<empty>"
    assert read["IS_EXTERNAL"] is False
    assert storage_snapshot(storage) == expected


def test_flatgraph_write_multi_valued_count_zero_reads_as_list(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
) -> None:
    storage = Storage()
    for nid, props in (
        ("a", {"label": "LOCAL", "POSSIBLE_TYPES": ["int"]}),
        ("b", {"label": "LOCAL"}),
        ("c", {"label": "MEMBER", "POSSIBLE_TYPES": []}),
    ):
        storage.add_node(nid)
        storage.set_node_properties(nid, props)

    renamed = write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert back.node_property(renamed["a"], "POSSIBLE_TYPES") == ["int"]
    assert back.node_property(renamed["b"], "POSSIBLE_TYPES") == []
    assert "POSSIBLE_TYPES" not in back.node_properties(renamed["c"])
