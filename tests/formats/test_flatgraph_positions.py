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
    Disabled reproduction: a node whose identifier is a decimal text of
    4301 digits is written and takes a position of its node kind.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph
from cpg2py._formats._flatgraph_file import FlatgraphFile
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


def test_flatgraph_write_then_read_keeps_storage(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    expected = _snapshot(tiny)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    assert _snapshot(tiny) == expected
    assert _snapshot(_read(tmp_path / "cpg.bin", schema)) == expected


def test_flatgraph_write_removed_nodes_become_deleted_positions(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    removed = [_nid(schema, "LITERAL", 1), _nid(schema, "LITERAL", 4)]
    for nid in removed:
        tiny.remove_node(nid)
    expected = _snapshot(tiny)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    manifest = FlatgraphFile.read(tmp_path / "cpg.bin").manifest
    literal = manifest["nodes"][schema.kind("LITERAL")]
    assert (literal["nnodes"], literal["deletions"]) == (4, [1])
    assert _snapshot(tiny) == expected
    assert _snapshot(_read(tmp_path / "cpg.bin", schema)) == expected


def test_flatgraph_write_new_nodes_take_free_positions(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    greet = _by_prop(tiny, "METHOD", "NAME", "greet")
    tiny.add_node("new-call")
    tiny.set_node_properties("new-call", {"label": "CALL", "NAME": "greet"})
    tiny.add_node(_nid(schema, "METHOD", 0) + "x")
    tiny.set_node_properties(_nid(schema, "METHOD", 0) + "x", {"label": "LOCAL"})
    tiny.add_edge("new-call", greet, "CALL")

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    new_call = _nid(schema, "CALL", 22)
    assert renamed == {
        "new-call": new_call,
        _nid(schema, "METHOD", 0) + "x": _nid(schema, "LOCAL", 6),
    }
    back = _read(tmp_path / "cpg.bin", schema)
    assert (new_call, greet, "CALL", 0) in set(back.out_edges(new_call))
    props = back.node_properties(new_call)
    assert props["NAME"] == "greet"
    assert (props["CODE"], props["ORDER"], props["ARGUMENT_INDEX"]) == (
        "<empty>",
        -1,
        -1,
    )
    assert "LINE_NUMBER" not in props


def test_flatgraph_write_kept_identifier_beyond_count_leaves_gap(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    far = _nid(schema, "RETURN", 7)
    tiny.add_node(far)
    tiny.set_node_properties(far, {"label": "RETURN", "CODE": "return"})

    assert _write(tiny, tmp_path / "cpg.bin", schema) == {}

    manifest = FlatgraphFile.read(tmp_path / "cpg.bin").manifest
    ret = manifest["nodes"][schema.kind("RETURN")]
    assert (ret["nnodes"], ret["deletions"]) == (8, [3, 4, 5, 6])
    back = _read(tmp_path / "cpg.bin", schema)
    assert back.node_property(far, "CODE") == "return"


def test_flatgraph_write_identifier_of_other_kind_moves_node(
    tmp_path: Path, schema: JoernSchema
) -> None:
    call0, call1 = _nid(schema, "CALL", 0), _nid(schema, "CALL", 1)
    storage = Storage()
    for nid, props in (
        (call0, {"label": "LOCAL", "NAME": "moved"}),  # relabeled CALL 0
        (call1, {"label": "CALL", "NAME": "f"}),
    ):
        storage.add_node(nid)
        storage.set_node_properties(nid, props)
    schema.check(storage)

    renamed = _write(storage, tmp_path / "cpg.bin", schema)

    assert renamed == {call0: _nid(schema, "LOCAL", 0)}
    manifest = FlatgraphFile.read(tmp_path / "cpg.bin").manifest
    call = manifest["nodes"][schema.kind("CALL")]
    assert (call["nnodes"], call["deletions"]) == (2, [0])
    back = _read(tmp_path / "cpg.bin", schema)
    assert not back.contains_node(call0)
    assert back.node_property(renamed[call0], "NAME") == "moved"
    assert back.node_property(call1, "NAME") == "f"


def test_flatgraph_write_empty_storage_reads_back_empty(
    tmp_path: Path, schema: JoernSchema
) -> None:
    renamed = _write(Storage(), tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert renamed == {}
    assert _snapshot(back) == {"nodes": {}, "edges": {}}


@pytest.mark.xfail(
    strict=True,
    reason="the flatgraph writer raises the ValueError of Python's limit of "
    "4300 digits when it parses a node identifier of more digits",
)
def test_flatgraph_write_node_identifier_of_4301_digits_takes_position(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    storage.add_node("9" * 4301)
    storage.set_node_property("9" * 4301, "label", "CALL")

    _write(storage, tmp_path / "cpg.bin", schema)

    assert list(_read(tmp_path / "cpg.bin", schema).nodes()) == [
        _nid(schema, "CALL", 0)
    ]
