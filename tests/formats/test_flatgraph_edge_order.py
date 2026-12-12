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

from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats._flatgraph_file import INCOMING, OUTGOING, read_file
from cpg2py._formats.schema import JoernSchema
from cpg2py._loaders import load_storage, save_json

_Read = Callable[[Path, JoernSchema], Storage]
_Write = Callable[[Storage, Path, JoernSchema], "dict[str, str]"]
_NodeId = Callable[[JoernSchema, str, int], str]
_Identifiers = Callable[[Storage, JoernSchema, int], "list[str]"]


def _file_edges(path: Path, inout: int) -> Counter[tuple[str, str, str, Any]]:
    """Edges of the entries of one direction as (src, dst, type,
    edge property value)."""
    file = read_file(path)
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
    tiny: Storage, tmp_path: Path, schema: JoernSchema, write_flatgraph: _Write
) -> None:
    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    written = _file_edges(tmp_path / "cpg.bin", OUTGOING)
    assert written == _file_edges(tmp_path / "cpg.bin", INCOMING)
    assert sum(written.values()) == tiny.edge_count()


def test_flatgraph_write_parallel_edges_keep_edge_keys(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
    storage_snapshot: Callable[[Storage], Any],
) -> None:
    block, call = flatgraph_id(schema, "BLOCK", 5), flatgraph_id(schema, "CALL", 12)
    group = (block, call, "REACHING_DEF")
    held = [tiny.edge_property(group + (k,), "VARIABLE") for k in (0, 1)]
    assert held == ["<empty>", ""]
    assert all(len(tiny.edge_properties(group + (k,))) == 1 for k in (0, 1))
    tiny.remove_edge(group + (0,))
    added = tiny.add_edge(*group)
    assert added == group + (0,)
    tiny.set_edge_property(added, "VARIABLE", "NEWVAR")
    schema.check(tiny)
    expected = storage_snapshot(tiny)

    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert back.edge_properties(group + (0,)) == {"VARIABLE": "NEWVAR"}
    assert back.edge_properties(group + (1,)) == {"VARIABLE": ""}
    assert storage_snapshot(tiny) == expected
    assert storage_snapshot(back) == expected


def test_flatgraph_write_edge_keys_with_gap_renumbered_in_key_order(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    group = (
        flatgraph_id(schema, "BLOCK", 5),
        flatgraph_id(schema, "CALL", 12),
        "REACHING_DEF",
    )
    tiny.remove_edge(group + (0,))

    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    back = read_flatgraph(tmp_path / "cpg.bin", schema)
    assert back.edge_properties(group + (0,)) == {"VARIABLE": ""}
    assert not back.contains_edge(group + (1,))


def test_flatgraph_write_incoming_entry_follows_storage_order(
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: _Write,
    flatgraph_id: _NodeId,
) -> None:
    storage = Storage()
    method = flatgraph_id(schema, "METHOD", 0)
    calls = [flatgraph_id(schema, "CALL", 0), flatgraph_id(schema, "CALL", 1)]
    for nid, label in ((method, "METHOD"), (calls[0], "CALL"), (calls[1], "CALL")):
        storage.add_node(nid)
        storage.set_node_property(nid, "label", label)
    storage.add_edge(calls[1], method, "CALL")
    storage.add_edge(calls[0], method, "CALL")

    write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    file = read_file(tmp_path / "cpg.bin")
    (entry,) = [
        e
        for e in file.manifest["edges"]
        if (e["nodeLabel"], e["edgeLabel"], e["inout"]) == ("METHOD", "CALL", INCOMING)
    ]
    assert [str(n) for n in file.array(entry["neighbors"])] == calls[::-1]


def test_flatgraph_write_then_read_groups_incoming_edges_by_type(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    add_identifiers: _Identifiers,
) -> None:
    storage = Storage()
    x, a, b, c = add_identifiers(storage, schema, 4)
    storage.add_edge(a, x, "REACHING_DEF")
    storage.add_edge(b, x, "CFG")
    storage.add_edge(c, x, "REACHING_DEF")
    storage.add_edge(a, x, "CFG")
    stored = list(storage.in_edges(x))

    write_flatgraph(storage, tmp_path / "cpg.bin", schema)
    back = list(read_flatgraph(tmp_path / "cpg.bin", schema).in_edges(x))

    rank = schema.edge_types.index
    grouped = sorted(stored, key=lambda e: rank(e[2]))
    assert grouped != stored
    assert back == grouped


def _incoming_reaching_def(path: Path) -> tuple[list[str], list[str]]:
    """The neighbors and the edge property values of the incoming
    REACHING_DEF entry of the IDENTIFIER nodes of a file."""
    file = read_file(path)
    pool = file.strings()
    wanted = ("IDENTIFIER", "REACHING_DEF", INCOMING)
    (entry,) = [
        e
        for e in file.manifest["edges"]
        if (e["nodeLabel"], e["edgeLabel"], e["inout"]) == wanted
    ]
    neighbors = [str(n) for n in file.array(entry["neighbors"])]
    return neighbors, [pool[i] for i in file.array(entry["property"])]


def test_flatgraph_write_incoming_parallel_edges_in_edge_key_order(
    tmp_path: Path,
    schema: JoernSchema,
    read_flatgraph: _Read,
    write_flatgraph: _Write,
    add_identifiers: _Identifiers,
) -> None:
    storage = Storage()
    x, a, b = add_identifiers(storage, schema, 3)
    for src in (a, a, b):
        storage.add_edge(src, x, "REACHING_DEF")
    storage.remove_edge((a, x, "REACHING_DEF", 0))
    storage.add_edge(a, x, "REACHING_DEF")
    for eid in storage.in_edges(x):
        storage.set_edge_property(eid, "VARIABLE", f"{eid[0]}:{eid[3]}")
    stored = [(a, 1), (b, 0), (a, 0)]
    assert list(storage.in_edges(x)) == [(s, x, "REACHING_DEF", k) for s, k in stored]

    write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    # x is position 0, so its incoming edges come first.
    neighbors, values = _incoming_reaching_def(tmp_path / "cpg.bin")
    assert neighbors[:3] == [a, b, a]
    assert values[:3] == [f"{a}:0", f"{b}:0", f"{a}:1"]
    back = list(read_flatgraph(tmp_path / "cpg.bin", schema).in_edges(x))
    read = [(a, 0), (b, 0), (a, 1)]
    assert back == [(s, x, "REACHING_DEF", k) for s, k in read]


def test_flatgraph_write_keeps_incoming_entries_of_read_file(
    tiny: Storage,
    tiny_fg: Path,
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: _Write,
) -> None:
    write_flatgraph(tiny, tmp_path / "cpg.bin", schema)

    assert _incoming_entries(tmp_path / "cpg.bin") == _incoming_entries(tiny_fg)


def _incoming_entries(
    path: Path,
) -> dict[tuple[str, str], tuple[list[int], list[int]]]:
    """The qty and neighbor arrays of each incoming entry."""
    file = read_file(path)
    return {
        (e["nodeLabel"], e["edgeLabel"]): (
            list(file.array(e["qty"])),
            list(file.array(e["neighbors"])),
        )
        for e in file.manifest["edges"]
        if e["inout"] == INCOMING
    }


def test_flatgraph_read_save_json_load_write_keeps_incoming_entries(
    tiny: Storage,
    tiny_fg: Path,
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: _Write,
) -> None:
    save_json(tiny, tmp_path / "tiny.json")
    loaded = load_storage(tmp_path / "tiny.json")

    write_flatgraph(loaded, tmp_path / "cpg.bin", schema)

    assert _incoming_entries(tmp_path / "cpg.bin") == _incoming_entries(tiny_fg)
