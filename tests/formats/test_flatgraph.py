"""Tests of the flatgraph reader and writer (cpg2py._formats.flatgraph
and cpg2py._formats._flatgraph_writer).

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
test_flatgraph_read_broken_file_raises_format_error:
    A broken header, manifest or array raises FormatError naming the
    file.
test_flatgraph_read_manifest_lacking_key_names_the_entry:
    A manifest that lacks a list, or an entry that lacks a key, raises
    FormatError whose message names the list or the entry by index.
test_flatgraph_write_then_read_keeps_storage:
    read -> write -> read keeps every node, edge, edge key and
    property, and no node identifier changes.
test_flatgraph_write_incoming_entries_repeat_outgoing_edges:
    Every edge is written to the outgoing entry of its source and the
    incoming entry of its target, with its edge property.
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
test_flatgraph_write_reference_values_follow_renamed_nodes:
    A reference property value is written as the new identifier of
    its target.
test_flatgraph_write_edge_without_property_gets_schema_default:
    An edge of a type with an edge property but without the property
    reads back with the schema default "<empty>".
test_flatgraph_write_parallel_edges_keep_edge_keys:
    After removing the parallel edge with key 0 and adding a new one,
    which takes key 0, each edge key names the same edge after
    write -> read.
test_flatgraph_write_edge_keys_with_gap_renumbered_in_key_order:
    Parallel edges whose keys are not 0..n-1 read back numbered 0..n-1
    in edge key order.
test_flatgraph_write_identifier_of_other_kind_moves_node:
    A node whose identifier holds another kind's kind << 32 | seq gets
    a position of its own kind, and its old position is deleted.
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
test_flatgraph_sample_incoming_values_repeat_outgoing_values:
    In the sample, the edge property values of the incoming entries
    equal those of the outgoing entries edge for edge.
test_flatgraph_read_takes_edge_property_from_outgoing_entry:
    An incoming entry holding other edge property values than the
    outgoing entry leaves the read values those of the outgoing one.
test_flatgraph_write_non_ascii_string_round_trips:
    The string pool stores UTF-8 bytes.
test_flatgraph_write_empty_storage_reads_back_empty:
    An empty storage writes a file that reads back with no node and
    no edge, and no identifier changes.
test_flatgraph_write_moved_node_keeps_self_loop_and_limit_values:
    A node that moves to a position of its own kind reads back under
    its new identifier with its self-loop under edge key 0, its
    values at both ends of the 32-bit range, a long non-ASCII string
    and the schema defaults; the written storage stays unchanged.
test_flatgraph_write_multi_valued_count_zero_reads_as_list:
    A node lacking a multi-valued property another node of its label
    holds reads back with an empty list, and an empty list no node of
    its label extends reads back as absent (model.md Flatgraph file).
test_flatgraph_read_several_values_of_single_property_raises:
    A single-valued property with a count above 1 raises FormatError.
test_flatgraph_write_unwritable_target_raises_os_error:
    A missing target folder raises OSError and leaves no file.
test_flatgraph_write_directory_target_raises_and_leaves_no_temp:
    A target that is a directory raises OSError after the temporary
    file exists; the target is unchanged and no temporary file stays.
test_flatgraph_read_manifest_value_out_of_range_raises_format_error:
    Disabled reproduction: a negative node count, a deleted position
    below 0 or past the node count, or an edge direction other than 0
    and 1 raises FormatError naming the file.
test_flatgraph_write_node_identifier_of_4301_digits_takes_position:
    Disabled reproduction: a node whose identifier is a decimal text of
    4301 digits is written and takes a position of its node kind.
"""

from __future__ import annotations

import copy
import json
import struct
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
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


@pytest.fixture
def tiny(tiny_fg: Path, schema: JoernSchema) -> Storage:
    return _read(tiny_fg, schema)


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


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda raw: b"FLT GRPX" + raw[8:],  # wrong magic bytes
        lambda raw: raw[:12],  # header cut off
        lambda raw: raw[:8] + struct.pack("<q", len(raw) + 5) + raw[16:],
        lambda raw: raw[:-3],  # manifest cut off
        lambda raw: _break_manifest(raw, lambda m: m.pop("nodes")),
        lambda raw: _break_manifest(
            raw, lambda m: m["properties"][0]["qty"].update(startOffset=1)
        ),
        lambda raw: _break_manifest(
            raw, lambda m: m["properties"][0]["property"].update(type="text")
        ),
        lambda raw: _break_manifest(
            raw, lambda m: m["edges"][1].update(nodeLabel="NO_SUCH")
        ),  # an outgoing entry
        lambda raw: _break_manifest(
            raw, lambda m: m["edges"][1]["neighbors"].update(type="int")
        ),  # neighbor count differs from the counts
        lambda raw: _break_manifest(
            raw, lambda m: m["stringPoolLength"].update(type="long")
        ),  # byte size is no multiple of the value width
        lambda raw: _break_manifest(raw, lambda m: m["nodes"][5].update(nnodes=1)),
        lambda raw: _break_manifest(
            raw, lambda m: m["edges"][2].update(edgeLabel="CFG")
        ),  # an incoming entry naming edges no outgoing entry holds
    ],
)
def test_flatgraph_read_broken_file_raises_format_error(
    tiny_fg: Path, tmp_path: Path, schema: JoernSchema, corrupt: Any
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(corrupt(tiny_fg.read_bytes()))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    ("change", "element"),
    [
        (lambda m: m.pop("properties"), "manifest properties"),
        (lambda m: m["nodes"][5].pop("nnodes"), "manifest nodes entry 5"),
        (lambda m: m["edges"][1].pop("neighbors"), "manifest edges entry 1"),
        (lambda m: m.pop("stringPoolBytes"), "manifest string pool"),
    ],
)
def test_flatgraph_read_manifest_lacking_key_names_the_entry(
    tiny_fg: Path, tmp_path: Path, schema: JoernSchema, change: Any, element: str
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(_break_manifest(tiny_fg.read_bytes(), change))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.message.startswith(f"malformed {element}: KeyError")


def test_flatgraph_write_then_read_keeps_storage(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    expected = _snapshot(tiny)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    assert _snapshot(tiny) == expected
    assert _snapshot(_read(tmp_path / "cpg.bin", schema)) == expected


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


def test_flatgraph_write_empty_storage_reads_back_empty(
    tmp_path: Path, schema: JoernSchema
) -> None:
    renamed = _write(Storage(), tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert renamed == {}
    assert _snapshot(back) == {"nodes": {}, "edges": {}}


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


def test_flatgraph_read_several_values_of_single_property_raises(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    storage.add_node("a")
    storage.set_node_properties("a", {"label": "LOCAL", "NAME": ["x", "y"]})
    _write(storage, tmp_path / "cpg.bin", schema)

    with pytest.raises(FormatError, match="LOCAL.NAME"):
        flatgraph.read(tmp_path / "cpg.bin", schema)


def test_flatgraph_write_unwritable_target_raises_os_error(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    target = tmp_path / "missing" / "cpg.bin"

    with pytest.raises(OSError):
        _write(tiny, target, schema)

    assert not target.parent.exists()


def test_flatgraph_write_directory_target_raises_and_leaves_no_temp(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    target = tmp_path / "cpg.bin"
    target.mkdir()
    (target / "kept").write_text("x")

    with pytest.raises(OSError):
        _write(tiny, target, schema)

    assert [p.name for p in target.iterdir()] == ["kept"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cpg.bin"]


@pytest.mark.xfail(
    strict=True,
    reason="the flatgraph reader does not check the range of a node count, "
    "of a deleted position or of an edge direction, and skips an edge "
    "entry of an unknown direction",
)
@pytest.mark.parametrize(
    "change",
    [
        lambda m: m["nodes"][0].update(nnodes=-1),  # a node kind without nodes
        lambda m: m["nodes"][5].update(deletions=[-1]),
        lambda m: m["nodes"][5].update(deletions=[7]),  # its node count is 2
        lambda m: [e.update(inout=3) for e in m["edges"] if e["edgeLabel"] == "BINDS"],
    ],
)
def test_flatgraph_read_manifest_value_out_of_range_raises_format_error(
    tiny_fg: Path, tmp_path: Path, schema: JoernSchema, change: Any
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(_break_manifest(tiny_fg.read_bytes(), change))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.path == str(path)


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
