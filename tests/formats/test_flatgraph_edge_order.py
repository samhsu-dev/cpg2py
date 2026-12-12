"""Tests of the edge ordering of the flatgraph writer
(cpg2py._formats._flatgraph_writer).

test_flatgraph_write_incoming_entries_repeat_outgoing_edges:
    Every edge is written to the outgoing entry of its source and the
    incoming entry of its target, with its edge property.
test_flatgraph_write_parallel_edges_keep_edge_keys:
    After removing the parallel edge with key 0 and adding a new one,
    which takes key 0, each edge key names the same edge after
    write -> read.
test_flatgraph_write_edge_keys_with_gap_renumbered_in_key_order:
    Parallel edges whose keys are not 0..n-1 read back numbered 0..n-1
    in edge key order.
test_flatgraph_write_incoming_entry_follows_storage_order:
    An incoming entry lists its sources in the order of
    Storage.in_edges, not by source identifier.
test_flatgraph_write_then_read_groups_incoming_edges_by_type:
    Incoming edges of two edge types interleaved in storage read back
    grouped by edge type in schema order, each in storage order.
test_flatgraph_write_incoming_parallel_edges_in_edge_key_order:
    Incoming parallel edges whose storage order is not edge key order
    are written and read back in edge key order.
test_flatgraph_write_keeps_incoming_entries_of_read_file:
    read -> write gives the qty and neighbor arrays of every incoming
    entry of the sample unchanged.
test_flatgraph_read_save_json_load_write_keeps_incoming_entries:
    read -> save_json -> load_storage -> write also gives every incoming
    entry of the sample unchanged.
"""

from __future__ import annotations

import copy
from collections import Counter
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph
from cpg2py._formats._flatgraph_file import INCOMING, OUTGOING, FlatgraphFile
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema
from cpg2py._loaders import load_storage, save_json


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


def _file_edges(path: Path, inout: int) -> Counter[tuple[str, str, str, Any]]:
    """Edges of the entries of one direction as (src, dst, type,
    edge property value)."""
    file = FlatgraphFile.read(path)
    pool = file.strings()
    kinds = {n["nodeLabel"]: k for k, n in enumerate(file.manifest["nodes"])}
    edges: Counter[tuple[str, str, str, Any]] = Counter()
    for entry in file.manifest["edges"]:
        if entry["inout"] != inout:
            continue
        counts = file.array(entry["qty"])
        neighbors = file.array(entry["neighbors"])
        values = file.array(entry["property"]) if entry["property"] else None
        at = 0
        for seq, count in enumerate(counts[:-1]):
            own = str(kinds[entry["nodeLabel"]] << 32 | seq)
            for i in range(at, at + count):
                other = str(neighbors[i])
                ends = (own, other) if inout == OUTGOING else (other, own)
                prop = pool[values[i]] if values is not None else None
                edges[(*ends, entry["edgeLabel"], prop)] += 1
            at += count
    return edges


def test_flatgraph_write_incoming_entries_repeat_outgoing_edges(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    _write(tiny, tmp_path / "cpg.bin", schema)

    written = _file_edges(tmp_path / "cpg.bin", OUTGOING)
    assert written == _file_edges(tmp_path / "cpg.bin", INCOMING)
    assert sum(written.values()) == tiny.edge_count()


def test_flatgraph_write_parallel_edges_keep_edge_keys(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    group = (_nid(schema, "BLOCK", 5), _nid(schema, "CALL", 12), "REACHING_DEF")
    assert [tiny.edge_properties(group + (k,)) for k in (0, 1)] == [
        {"VARIABLE": "<empty>"},
        {"VARIABLE": ""},
    ]
    tiny.remove_edge(group + (0,))
    added = tiny.add_edge(*group)
    assert added == group + (0,)
    tiny.set_edge_property(added, "VARIABLE", "NEWVAR")
    schema.check(tiny)
    expected = _snapshot(tiny)

    _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.edge_properties(group + (0,)) == {"VARIABLE": "NEWVAR"}
    assert back.edge_properties(group + (1,)) == {"VARIABLE": ""}
    assert _snapshot(tiny) == expected
    assert _snapshot(back) == expected


def test_flatgraph_write_edge_keys_with_gap_renumbered_in_key_order(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    group = (_nid(schema, "BLOCK", 5), _nid(schema, "CALL", 12), "REACHING_DEF")
    tiny.remove_edge(group + (0,))

    _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.edge_properties(group + (0,)) == {"VARIABLE": ""}
    assert not back.contains_edge(group + (1,))


def test_flatgraph_write_incoming_entry_follows_storage_order(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    method = _nid(schema, "METHOD", 0)
    calls = [_nid(schema, "CALL", 0), _nid(schema, "CALL", 1)]
    for nid, label in ((method, "METHOD"), (calls[0], "CALL"), (calls[1], "CALL")):
        storage.add_node(nid)
        storage.set_node_property(nid, "label", label)
    storage.add_edge(calls[1], method, "CALL")
    storage.add_edge(calls[0], method, "CALL")

    _write(storage, tmp_path / "cpg.bin", schema)

    file = FlatgraphFile.read(tmp_path / "cpg.bin")
    (entry,) = [
        e
        for e in file.manifest["edges"]
        if (e["nodeLabel"], e["edgeLabel"], e["inout"]) == ("METHOD", "CALL", INCOMING)
    ]
    assert [str(n) for n in file.array(entry["neighbors"])] == calls[::-1]


def _identifiers(storage: Storage, schema: JoernSchema, n: int) -> list[str]:
    nids = [_nid(schema, "IDENTIFIER", seq) for seq in range(n)]
    for nid in nids:
        storage.add_node(nid)
        storage.set_node_property(nid, "label", "IDENTIFIER")
    return nids


def test_flatgraph_write_then_read_groups_incoming_edges_by_type(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    x, a, b, c = _identifiers(storage, schema, 4)
    storage.add_edge(a, x, "REACHING_DEF")
    storage.add_edge(b, x, "CFG")
    storage.add_edge(c, x, "REACHING_DEF")
    storage.add_edge(a, x, "CFG")
    stored = list(storage.in_edges(x))

    _write(storage, tmp_path / "cpg.bin", schema)
    back = list(_read(tmp_path / "cpg.bin", schema).in_edges(x))

    rank = schema.edge_types.index
    grouped = sorted(stored, key=lambda e: rank(e[2]))
    assert grouped != stored
    assert back == grouped


def test_flatgraph_write_incoming_parallel_edges_in_edge_key_order(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    x, a, b = _identifiers(storage, schema, 3)
    storage.add_edge(a, x, "REACHING_DEF")
    storage.add_edge(a, x, "REACHING_DEF")
    storage.add_edge(b, x, "REACHING_DEF")
    storage.remove_edge((a, x, "REACHING_DEF", 0))
    storage.add_edge(a, x, "REACHING_DEF")
    for eid in storage.in_edges(x):
        storage.set_edge_property(eid, "VARIABLE", f"{eid[0]}:{eid[3]}")
    assert list(storage.in_edges(x)) == [
        (a, x, "REACHING_DEF", 1),
        (b, x, "REACHING_DEF", 0),
        (a, x, "REACHING_DEF", 0),
    ]

    _write(storage, tmp_path / "cpg.bin", schema)

    file = FlatgraphFile.read(tmp_path / "cpg.bin")
    pool = file.strings()
    (entry,) = [
        e
        for e in file.manifest["edges"]
        if (e["nodeLabel"], e["edgeLabel"], e["inout"])
        == ("IDENTIFIER", "REACHING_DEF", INCOMING)
    ]
    # x is position 0, so its incoming edges come first.
    assert [str(n) for n in file.array(entry["neighbors"])][:3] == [a, b, a]
    assert [pool[i] for i in file.array(entry["property"])][:3] == [
        f"{a}:0",
        f"{b}:0",
        f"{a}:1",
    ]
    assert list(_read(tmp_path / "cpg.bin", schema).in_edges(x)) == [
        (a, x, "REACHING_DEF", 0),
        (b, x, "REACHING_DEF", 0),
        (a, x, "REACHING_DEF", 1),
    ]


def test_flatgraph_write_keeps_incoming_entries_of_read_file(
    tiny: Storage, tiny_fg: Path, tmp_path: Path, schema: JoernSchema
) -> None:
    _write(tiny, tmp_path / "cpg.bin", schema)

    assert _incoming_entries(tmp_path / "cpg.bin") == _incoming_entries(tiny_fg)


def _incoming_entries(
    path: Path,
) -> dict[tuple[str, str], tuple[list[int], list[int]]]:
    """The qty and neighbor arrays of each incoming entry."""
    file = FlatgraphFile.read(path)
    return {
        (e["nodeLabel"], e["edgeLabel"]): (
            list(file.array(e["qty"])),
            list(file.array(e["neighbors"])),
        )
        for e in file.manifest["edges"]
        if e["inout"] == INCOMING
    }


def test_flatgraph_read_save_json_load_write_keeps_incoming_entries(
    tiny: Storage, tiny_fg: Path, tmp_path: Path, schema: JoernSchema
) -> None:
    save_json(tiny, tmp_path / "tiny.json")
    loaded = load_storage(tmp_path / "tiny.json")

    _write(loaded, tmp_path / "cpg.bin", schema)

    assert _incoming_entries(tmp_path / "cpg.bin") == _incoming_entries(tiny_fg)
