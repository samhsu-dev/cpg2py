"""Tests of the property encoding of the flatgraph writer
(cpg2py._formats._flatgraph_writer).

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

import copy
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema


def _snapshot(storage: Storage) -> dict[str, Any]:
    """A copy of the nodes with properties and of the edges with keys
    and properties, which a later change of the storage leaves as it
    is."""
    return copy.deepcopy(
        {
            "nodes": {n: storage.node_properties(n) for n in storage.nodes()},
            "edges": {e: storage.edge_properties(e) for e in storage.edges()},
        }
    )


def _read(path: Path, schema: JoernSchema) -> Storage:
    return Storage(flatgraph.read(path, schema))


def _write(storage: Storage, path: Path, schema: JoernSchema) -> dict[str, str]:
    return FlatgraphWriter(storage, schema).write(path)


def _nid(schema: JoernSchema, label: str, seq: int) -> str:
    return str(schema.kind(label) << 32 | seq)


def _by_prop(storage: Storage, label: str, key: str, value: Any) -> str:
    """The identifier of the only node of label with key = value."""
    found = [
        n
        for n in storage.nodes()
        if storage.node_property(n, "label") == label
        and storage.node_property(n, key) == value
    ]
    assert len(found) == 1
    return found[0]


def test_flatgraph_write_reference_values_follow_renamed_nodes(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    greet = _by_prop(tiny, "METHOD", "NAME", "greet")
    for nid, props in (
        ("tag", {"label": "TAG", "NAME": "source", "VALUE": ""}),
        ("pair", {"label": "TAG_NODE_PAIR", "node": greet, "tag": "tag"}),
        ("finding", {"label": "FINDING", "evidence": [greet, "tag", "pair"]}),
    ):
        tiny.add_node(nid)
        tiny.set_node_properties(nid, props)
    schema.check(tiny)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    pair = back.node_properties(renamed["pair"])
    assert (pair["node"], pair["tag"]) == (greet, renamed["tag"])
    assert back.node_property(renamed["finding"], "evidence") == [
        greet,
        renamed["tag"],
        renamed["pair"],
    ]


def test_flatgraph_write_edge_without_property_gets_schema_default(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    src, dst = _nid(schema, "CALL", 0), _nid(schema, "CALL", 1)
    eid = tiny.add_edge(src, dst, "REACHING_DEF")

    _write(tiny, tmp_path / "cpg.bin", schema)

    assert _read(tmp_path / "cpg.bin", schema).edge_properties(eid) == {
        "VARIABLE": schema.default("VARIABLE")
    }
    assert schema.default("VARIABLE") == "<empty>"


def test_flatgraph_write_non_ascii_string_round_trips(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    call = _nid(schema, "CALL", 0)
    tiny.set_node_property(call, "CODE", '$t = "héllo 世界"')
    expected = _snapshot(tiny)

    _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.node_property(call, "CODE") == '$t = "héllo 世界"'
    assert _snapshot(tiny) == expected
    assert _snapshot(back) == expected


def test_flatgraph_write_moved_node_keeps_self_loop_and_limit_values(
    tmp_path: Path, schema: JoernSchema
) -> None:
    old, new = _nid(schema, "CALL", 3), _nid(schema, "METHOD", 0)
    text = "é世" * 70_000
    props = {
        "label": "METHOD",
        "CODE": text,
        "LINE_NUMBER": 2**31 - 1,
        "COLUMN_NUMBER": -(2**31),
    }
    storage = Storage()
    storage.add_node(old)
    storage.set_node_properties(old, props)
    storage.add_edge(old, old, "CALL", 6)
    schema.check(storage)

    renamed = _write(storage, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert renamed == {old: new}
    assert list(back.nodes()) == [new]
    assert list(back.edges()) == [(new, new, "CALL", 0)]
    read = back.node_properties(new)
    assert {key: read[key] for key in props} == props
    assert read["NAME"] == "<empty>"
    assert read["IS_EXTERNAL"] is False
    assert _snapshot(storage) == {
        "nodes": {old: props},
        "edges": {(old, old, "CALL", 6): {}},
    }


def test_flatgraph_write_multi_valued_count_zero_reads_as_list(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    for nid, props in (
        ("a", {"label": "LOCAL", "POSSIBLE_TYPES": ["int"]}),
        ("b", {"label": "LOCAL"}),
        ("c", {"label": "MEMBER", "POSSIBLE_TYPES": []}),
    ):
        storage.add_node(nid)
        storage.set_node_properties(nid, props)

    renamed = _write(storage, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.node_property(renamed["a"], "POSSIBLE_TYPES") == ["int"]
    assert back.node_property(renamed["b"], "POSSIBLE_TYPES") == []
    assert "POSSIBLE_TYPES" not in back.node_properties(renamed["c"])
