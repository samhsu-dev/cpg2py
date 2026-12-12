"""Tests of reading a flatgraph file (cpg2py._formats.flatgraph).

test_flatgraph_read_counts_match_manifest:
    The sample yields the node count and the outgoing edge count of
    its manifest.
test_flatgraph_read_node_ids_and_labels:
    A node at position seq of kind index kind is str(kind << 32 | seq)
    and carries its node label as the property label.
test_flatgraph_read_property_values_follow_schema:
    Values get their Python type; a multi-valued property is a list,
    also with one value or none; a counted 0 of a single-valued
    property leaves it absent; trailing -1 entries carry no value.
test_flatgraph_read_edges_from_outgoing_side_with_keys:
    Edges come from outgoing entries, parallel edges get edge keys
    0, 1, and the edge property is named as the schema names it.
test_flatgraph_read_property_unknown_to_schema:
    A property the schema lacks is a list only when a node of the
    whole file holds more than one value, also on node labels whose
    nodes hold at most one.
test_flatgraph_read_incoming_edges_follow_incoming_entries:
    The incoming edges of each node follow its incoming entries in
    manifest order, each in neighbor array order.
test_flatgraph_sample_incoming_values_repeat_outgoing_values:
    In the sample, the edge property values of the incoming entries
    equal those of the outgoing entries edge for edge.
test_flatgraph_read_takes_edge_property_from_outgoing_entry:
    An incoming entry holding other edge property values than the
    outgoing entry leaves the read values those of the outgoing one.
"""

from __future__ import annotations

import json
import struct
from collections import Counter
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph
from cpg2py._formats._flatgraph_file import INCOMING, OUTGOING, FlatgraphFile
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema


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


def test_flatgraph_read_counts_match_manifest(
    tiny: Storage, tiny_manifest: dict[str, Any], tiny_fg: Path
) -> None:
    file = FlatgraphFile.read(tiny_fg)
    nodes = sum(n["nnodes"] - len(n["deletions"] or []) for n in tiny_manifest["nodes"])
    out_edges = sum(
        sum(file.array(e["qty"]))
        for e in tiny_manifest["edges"]
        if e["inout"] == OUTGOING
    )
    in_edges = sum(
        sum(file.array(e["qty"]))
        for e in tiny_manifest["edges"]
        if e["inout"] == INCOMING
    )

    assert (tiny.node_count(), tiny.edge_count()) == (nodes, out_edges)
    assert (nodes, out_edges, in_edges) == (193, 910, 910)


def test_flatgraph_read_node_ids_and_labels(tiny: Storage, schema: JoernSchema) -> None:
    meta = _nid(schema, "META_DATA", 0)

    assert tiny.node_property(meta, "label") == "META_DATA"
    assert tiny.node_property(_nid(schema, "CALL", 21), "label") == "CALL"
    assert not tiny.contains_node(_nid(schema, "CALL", 22))
    labels = Counter(tiny.node_property(n, "label") for n in tiny.nodes())
    assert labels["CALL"] == 22
    assert labels["METHOD"] == 16


def test_flatgraph_read_property_values_follow_schema(
    tiny: Storage, schema: JoernSchema
) -> None:
    meta = tiny.node_properties(_nid(schema, "META_DATA", 0))
    greet = _by_prop(tiny, "METHOD", "NAME", "greet")
    echo = _by_prop(tiny, "METHOD", "NAME", "echo")
    block = tiny.node_properties(_nid(schema, "BLOCK", 16))
    call = _by_prop(tiny, "CALL", "NAME", "greet")
    assign = _by_prop(tiny, "CALL", "CODE", '$text = "Hello, " . $name')

    assert meta["LANGUAGE"] == "PHP"
    assert meta["VERSION"] == "4.0.655"
    assert meta["OVERLAYS"][0] == "base"
    assert len(meta["OVERLAYS"]) == 6
    assert tiny.node_property(greet, "IS_EXTERNAL") is False
    assert tiny.node_property(echo, "IS_EXTERNAL") is True
    assert tiny.node_property(greet, "LINE_NUMBER") == 3
    assert "LINE_NUMBER" not in block
    assert block["ARGUMENT_INDEX"] == 1
    assert tiny.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]
    assert tiny.node_property(assign, "DYNAMIC_TYPE_HINT_FULL_NAME") == []
    assert tiny.node_property(assign, "SIGNATURE") == ""


def test_flatgraph_read_edges_from_outgoing_side_with_keys(
    tiny: Storage, schema: JoernSchema
) -> None:
    run_call = _by_prop(tiny, "CALL", "CODE", 'run($_GET["name"])')
    run_method = _by_prop(tiny, "METHOD", "NAME", "run")
    block = _nid(schema, "BLOCK", 5)
    reaching = [e for e in tiny.out_edges(block) if e[2] == "REACHING_DEF"]

    assert (run_call, run_method, "CALL", 0) in set(tiny.out_edges(run_call))
    assert sorted(e[3] for e in reaching) == [0, 0, 1]
    parallel = [e for e in reaching if e[3] == 1][0]
    assert tiny.edge_properties(parallel) == {"VARIABLE": ""}
    assert tiny.edge_properties(parallel[:3]) == {"VARIABLE": "<empty>"}


def test_flatgraph_read_property_unknown_to_schema(
    tiny_fg: Path, tmp_path: Path, schema: JoernSchema
) -> None:
    small = tmp_path / "schema.json"
    small.write_text(
        json.dumps({"version": "t", "nodes": {}, "edges": {}, "defaults": {}}),
        encoding="utf-8",
    )
    storage = _read(tiny_fg, JoernSchema.from_json(small))
    meta = storage.node_properties(_nid(schema, "META_DATA", 0))

    assert meta["label"] == "META_DATA"
    assert meta["LANGUAGE"] == "PHP"
    assert len(meta["OVERLAYS"]) == 6
    reaching = [
        storage.edge_properties(e) for e in storage.edges() if e[2] == "REACHING_DEF"
    ]
    assert {"PROPERTY"} == {k for props in reaching for k in props}
    # MEMBER nodes hold two values, CALL nodes at most one.
    call = _by_prop(storage, "CALL", "NAME", "greet")
    assert storage.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]


def _file_in_order(path: Path) -> dict[str, list[tuple[str, str]]]:
    """(edge type, source) of each incoming edge of each node, entry
    after entry in manifest order."""
    file = FlatgraphFile.read(path)
    kinds = {n["nodeLabel"]: k for k, n in enumerate(file.manifest["nodes"])}
    order: dict[str, list[tuple[str, str]]] = {}
    for entry in file.manifest["edges"]:
        if entry["inout"] != INCOMING:
            continue
        neighbors = file.array(entry["neighbors"])
        at = 0
        for seq, count in enumerate(file.array(entry["qty"])[:-1]):
            own = str(kinds[entry["nodeLabel"]] << 32 | seq)
            for other in neighbors[at : at + count]:
                order.setdefault(own, []).append((entry["edgeLabel"], str(other)))
            at += count
    return order


def test_flatgraph_read_incoming_edges_follow_incoming_entries(
    tiny: Storage, tiny_fg: Path
) -> None:
    read = {
        n: [(e[2], e[0]) for e in tiny.in_edges(n)]
        for n in tiny.nodes()
        if any(True for _ in tiny.in_edges(n))
    }

    assert read == _file_in_order(tiny_fg)


def _break_manifest(raw: bytes, change: Any) -> bytes:
    (offset,) = struct.unpack_from("<q", raw, 8)
    manifest = json.loads(raw[offset:])
    change(manifest)
    return raw[:offset] + json.dumps(manifest).encode()


def _identifiers(storage: Storage, schema: JoernSchema, n: int) -> list[str]:
    nids = [_nid(schema, "IDENTIFIER", seq) for seq in range(n)]
    for nid in nids:
        storage.add_node(nid)
        storage.set_node_property(nid, "label", "IDENTIFIER")
    return nids


def _edge_values(path: Path, inout: int) -> dict[tuple[int, int, str], list[Any]]:
    """Edge property values per (source, target, edge type), in
    neighbor array order, from the entries of one direction."""
    file = FlatgraphFile.read(path)
    pool = file.strings()
    kinds = {n["nodeLabel"]: k for k, n in enumerate(file.manifest["nodes"])}
    values: dict[tuple[int, int, str], list[Any]] = {}
    for entry in file.manifest["edges"]:
        if entry["inout"] != inout or not entry["property"]:
            continue
        neighbors = file.array(entry["neighbors"])
        held = file.array(entry["property"])
        at = 0
        for seq, count in enumerate(file.array(entry["qty"])[:-1]):
            own = kinds[entry["nodeLabel"]] << 32 | seq
            for i in range(at, at + count):
                ends = (own, neighbors[i])
                if inout == INCOMING:
                    ends = ends[::-1]
                key = (*ends, entry["edgeLabel"])
                values.setdefault(key, []).append(pool[held[i]])
            at += count
    return values


def test_flatgraph_sample_incoming_values_repeat_outgoing_values(
    tiny_fg: Path,
) -> None:
    outgoing = _edge_values(tiny_fg, OUTGOING)

    assert outgoing
    assert _edge_values(tiny_fg, INCOMING) == outgoing


def test_flatgraph_read_takes_edge_property_from_outgoing_entry(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    x, a, b = _identifiers(storage, schema, 3)
    for src, value in ((b, "q"), (a, "p")):
        eid = storage.add_edge(src, x, "REACHING_DEF")
        storage.set_edge_property(eid, "VARIABLE", value)
    path = tmp_path / "cpg.bin"
    _write(storage, path, schema)

    def swap(m: dict[str, Any]) -> None:
        # The outgoing array holds p, q (by source position) and the
        # incoming one q, p (in storage order); give the incoming entry
        # the outgoing array, so that each side holds another value.
        out, inc = (
            next(
                e
                for e in m["edges"]
                if (e["edgeLabel"], e["inout"]) == ("REACHING_DEF", side)
            )
            for side in (OUTGOING, INCOMING)
        )
        inc["property"] = out["property"]

    path.write_bytes(_break_manifest(path.read_bytes(), swap))
    assert _edge_values(path, INCOMING) != _edge_values(path, OUTGOING)

    back = _read(path, schema)

    assert back.edge_property((a, x, "REACHING_DEF"), "VARIABLE") == "p"
    assert back.edge_property((b, x, "REACHING_DEF"), "VARIABLE") == "q"
