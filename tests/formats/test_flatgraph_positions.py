"""Tests of the position assignment of the flatgraph writer
(cpg2py._formats._flatgraph_writer).

test_flatgraph_write_then_read_keeps_storage:
    read -> write -> read keeps every node, edge, edge key and
    property, and no node identifier changes.
test_flatgraph_write_removed_nodes_become_deleted_positions:
    Removed nodes leave deleted positions; the other nodes keep their
    identifiers.
test_flatgraph_write_new_nodes_take_free_positions:
    A node without a kind << 32 | seq identifier of its label gets the
    next free position and appears in the returned map; a required
    property it lacks is written as the schema default.
test_flatgraph_write_kept_identifier_beyond_count_leaves_gap:
    A node keeping a large seq extends the node count, and the
    positions in between are deleted.
test_flatgraph_write_identifier_of_other_kind_moves_node:
    A node whose identifier holds another kind's kind << 32 | seq gets
    a position of its own kind, and its old position is deleted.
test_flatgraph_write_empty_storage_reads_back_empty:
    An empty storage writes a file that reads back with no node and
    no edge, and no identifier changes.
test_flatgraph_write_node_identifier_of_4301_digits_takes_position:
    A node whose identifier is a decimal text of 4301 digits is written
    and takes a position of its node kind.
test_flatgraph_write_non_ascii_digits_get_new_identifier:
    Non-ASCII digits do not specify a position of the node kind.
test_flatgraph_write_identifier_with_leading_zero_takes_free_position:
    A node whose identifier is kind << 32 | seq of its label behind a
    leading zero does not keep that seq and appears in the returned
    map.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats._flatgraph_file import read_file
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema

_Read = Callable[[Path, JoernSchema], Storage]
_Write = Callable[[Storage, Path, JoernSchema], dict[str, str]]
_NodeId = Callable[[JoernSchema, str, int], str]
_Snapshot = Callable[[Storage], Any]


def test_flatgraph_write_then_read_keeps_storage(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    storage_snapshot: _Snapshot,
) -> None:
    expected = storage_snapshot(tiny)

    renamed = write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    assert storage_snapshot(tiny) == expected
    assert storage_snapshot(read_flatgraph(tmp_path / "cpg.bin", schema)) == expected


def test_flatgraph_write_removed_nodes_become_deleted_positions(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
    storage_snapshot: _Snapshot,
) -> None:
    removed = [flatgraph_id(schema, "LITERAL", 1), flatgraph_id(schema, "LITERAL", 4)]
    for nid in removed:
        tiny.remove_node(nid)
    expected = storage_snapshot(tiny)

    renamed = write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    manifest = read_file(tmp_path / "cpg.bin").manifest
    literal = manifest["nodes"][schema.kind("LITERAL")]
    assert (literal["nnodes"], literal["deletions"]) == (4, [1])
    assert storage_snapshot(tiny) == expected
    assert storage_snapshot(read_flatgraph(tmp_path / "cpg.bin", schema)) == expected


def test_flatgraph_write_new_nodes_take_free_positions(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
    node_by_property: Callable[..., str],
) -> None:
    greet = node_by_property(tiny, "METHOD", ("NAME", "greet"))
    tiny.add_node("new-call")
    tiny.set_node_properties("new-call", {"label": "CALL", "NAME": "greet"})
    local = flatgraph_id(schema, "METHOD", 0) + "x"
    tiny.add_node(local)
    tiny.set_node_properties(local, {"label": "LOCAL"})
    tiny.add_edge("new-call", greet, "CALL")

    renamed = write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    new_call = flatgraph_id(schema, "CALL", 22)
    assert renamed == {"new-call": new_call, local: flatgraph_id(schema, "LOCAL", 6)}
    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert (new_call, greet, "CALL", 0) in set(back.out_edges(new_call))
    props = back.node_properties(new_call)
    assert props["NAME"] == "greet"
    defaults = [props[key] for key in ("CODE", "ORDER", "ARGUMENT_INDEX")]
    assert defaults == ["<empty>", -1, -1]
    assert "LINE_NUMBER" not in props


def test_flatgraph_write_kept_identifier_beyond_count_leaves_gap(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    far = flatgraph_id(schema, "RETURN", 7)
    tiny.add_node(far)
    tiny.set_node_properties(far, {"label": "RETURN", "CODE": "return"})

    assert write_flatgraph(tiny, tmp_path / "cpg.bin", schema) == {}

    manifest = read_file(tmp_path / "cpg.bin").manifest
    ret = manifest["nodes"][schema.kind("RETURN")]
    assert (ret["nnodes"], ret["deletions"]) == (8, [3, 4, 5, 6])
    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert back.node_property(far, "CODE") == "return"


def test_flatgraph_write_identifier_of_other_kind_moves_node(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    call0, call1 = flatgraph_id(schema, "CALL", 0), flatgraph_id(schema, "CALL", 1)
    storage = Storage()
    for nid, props in (
        (call0, {"label": "LOCAL", "NAME": "moved"}),  # relabeled CALL 0
        (call1, {"label": "CALL", "NAME": "f"}),
    ):
        storage.add_node(nid)
        storage.set_node_properties(nid, props)
    schema.check(storage)

    renamed = write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    assert renamed == {call0: flatgraph_id(schema, "LOCAL", 0)}
    manifest = read_file(tmp_path / "cpg.bin").manifest
    call = manifest["nodes"][schema.kind("CALL")]
    assert (call["nnodes"], call["deletions"]) == (2, [0])
    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert not back.contains_node(call0)
    assert back.node_property(renamed[call0], "NAME") == "moved"
    assert back.node_property(call1, "NAME") == "f"


def test_flatgraph_write_empty_storage_reads_back_empty(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    storage_snapshot: _Snapshot,
) -> None:
    renamed = write_flatgraph(Storage(), tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert renamed == {}
    assert storage_snapshot(back) == {"nodes": {}, "edges": {}}


def test_flatgraph_write_node_identifier_of_4301_digits_takes_position(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    storage = Storage()
    storage.add_node("9" * 4301)
    storage.set_node_property("9" * 4301, "label", "CALL")

    write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    assert list(read_flatgraph(tmp_path / "cpg.bin", schema).nodes()) == [
        flatgraph_id(schema, "CALL", 0)
    ]


def test_flatgraph_write_identifier_with_leading_zero_takes_free_position(
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    padded = "0" + flatgraph_id(schema, "CALL", 5)
    storage = Storage()
    storage.add_node(padded)
    storage.set_node_property(padded, "label", "CALL")

    renamed = write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    assert renamed == {padded: flatgraph_id(schema, "CALL", 0)}


def test_flatgraph_write_non_ascii_digits_get_new_identifier(
    tmp_path: Path, schema: JoernSchema, flatgraph_id: _NodeId
) -> None:
    digits = str.maketrans("0123456789", "０１２３４５６７８９")
    node_id = flatgraph_id(schema, "CALL", 5).translate(digits)
    storage = Storage()
    storage.add_node(node_id)
    storage.set_node_property(node_id, "label", "CALL")

    renamed = FlatgraphWriter(storage, schema).write(tmp_path / "cpg.bin")

    assert renamed == {node_id: flatgraph_id(schema, "CALL", 0)}
