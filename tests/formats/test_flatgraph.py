"""Tests of the flatgraph reader and writer (cpg2py._formats.flatgraph).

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
    A property the schema lacks is a list only when a node holds more
    than one value.
test_flatgraph_read_broken_file_raises_format_error:
    A broken header, manifest or array raises FormatError naming the
    file.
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
test_flatgraph_write_edge_without_property_gets_empty_marker:
    An edge of a type with an edge property but without the property
    reads back with "<empty>".
test_flatgraph_write_non_ascii_string_round_trips:
    The string pool stores UTF-8 bytes.
test_flatgraph_write_multi_valued_count_zero_reads_as_list:
    A node lacking a multi-valued property another node of its label
    holds reads back with an empty list (design-formats Open Gaps).
test_flatgraph_write_schema_violation_raises_schema_error:
    The writer rejects a missing or unknown node label, an unknown
    property, a reference naming no node and an unknown edge type, and
    writes no file.
test_flatgraph_read_several_values_of_single_property_raises:
    A single-valued property with a count above 1 raises FormatError.
test_flatgraph_write_unwritable_target_raises_os_error:
    A missing target folder raises OSError and leaves no file.
"""

from __future__ import annotations

import json
import struct
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError, SchemaError
from cpg2py._formats import flatgraph
from cpg2py._formats.schema import JoernSchema


def _snapshot(storage: Storage) -> dict[str, Any]:
    """Nodes with properties and edges with keys and properties."""
    return {
        "nodes": {n: storage.get_node_props(n) for n in storage.get_nodes()},
        "edges": {e: storage.get_edge_props(e) for e in storage.get_edges()},
    }


def _read(path: Path, schema: JoernSchema) -> Storage:
    return Storage(flatgraph.read(path, schema))


def _write(storage: Storage, path: Path, schema: JoernSchema) -> dict[str, str]:
    return flatgraph.FlatgraphWriter(storage, schema).write(path)


def _nid(schema: JoernSchema, label: str, seq: int) -> str:
    return str(schema.kind(label) << 32 | seq)


def _by_prop(storage: Storage, label: str, key: str, value: Any) -> str:
    """The identifier of the only node of label with key = value."""
    found = [
        n
        for n in storage.get_nodes()
        if storage.get_node_prop(n, "label") == label
        and storage.get_node_prop(n, key) == value
    ]
    assert len(found) == 1
    return found[0]


@pytest.fixture
def tiny(tiny_fg: Path, schema: JoernSchema) -> Storage:
    return _read(tiny_fg, schema)


def test_flatgraph_read_counts_match_manifest(
    tiny: Storage, tiny_manifest: dict[str, Any], tiny_fg: Path
) -> None:
    file = flatgraph._File(tiny_fg)
    nodes = sum(n["nnodes"] - len(n["deletions"] or []) for n in tiny_manifest["nodes"])
    out_edges = sum(
        sum(file.array(e["qty"]))
        for e in tiny_manifest["edges"]
        if e["inout"] == flatgraph.OUTGOING
    )
    in_edges = sum(
        sum(file.array(e["qty"]))
        for e in tiny_manifest["edges"]
        if e["inout"] == flatgraph.INCOMING
    )

    assert (tiny.node_count(), tiny.edge_count()) == (nodes, out_edges)
    assert (nodes, out_edges, in_edges) == (193, 910, 910)


def test_flatgraph_read_node_ids_and_labels(tiny: Storage, schema: JoernSchema) -> None:
    meta = _nid(schema, "META_DATA", 0)

    assert tiny.get_node_prop(meta, "label") == "META_DATA"
    assert tiny.get_node_prop(_nid(schema, "CALL", 21), "label") == "CALL"
    assert not tiny.contains_node(_nid(schema, "CALL", 22))
    labels = Counter(tiny.get_node_prop(n, "label") for n in tiny.get_nodes())
    assert labels["CALL"] == 22
    assert labels["METHOD"] == 16


def test_flatgraph_read_property_values_follow_schema(
    tiny: Storage, schema: JoernSchema
) -> None:
    meta = tiny.get_node_props(_nid(schema, "META_DATA", 0)) or {}
    greet = _by_prop(tiny, "METHOD", "NAME", "greet")
    echo = _by_prop(tiny, "METHOD", "NAME", "echo")
    block = tiny.get_node_props(_nid(schema, "BLOCK", 16)) or {}
    call = _by_prop(tiny, "CALL", "NAME", "greet")
    assign = _by_prop(tiny, "CALL", "CODE", '$text = "Hello, " . $name')

    assert meta["LANGUAGE"] == "PHP"
    assert meta["VERSION"] == "4.0.655"
    assert meta["OVERLAYS"][0] == "base"
    assert len(meta["OVERLAYS"]) == 6
    assert tiny.get_node_prop(greet, "IS_EXTERNAL") is False
    assert tiny.get_node_prop(echo, "IS_EXTERNAL") is True
    assert tiny.get_node_prop(greet, "LINE_NUMBER") == 3
    assert "LINE_NUMBER" not in block
    assert block["ARGUMENT_INDEX"] == 1
    assert tiny.get_node_prop(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]
    assert tiny.get_node_prop(assign, "DYNAMIC_TYPE_HINT_FULL_NAME") == []
    assert tiny.get_node_prop(assign, "SIGNATURE") == ""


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
    assert tiny.get_edge_props(parallel) == {"VARIABLE": ""}
    assert tiny.get_edge_props(parallel[:3]) == {"VARIABLE": "<empty>"}


def test_flatgraph_read_property_unknown_to_schema(
    tiny_fg: Path, tmp_path: Path, schema: JoernSchema
) -> None:
    small = tmp_path / "schema.json"
    small.write_text(
        json.dumps({"version": "t", "nodes": {}, "edges": {}, "defaults": {}}),
        encoding="utf-8",
    )
    storage = _read(tiny_fg, JoernSchema.from_json(small))
    meta = storage.get_node_props(_nid(schema, "META_DATA", 0)) or {}

    assert meta["label"] == "META_DATA"
    assert meta["LANGUAGE"] == "PHP"
    assert len(meta["OVERLAYS"]) == 6
    reaching = [
        storage.get_edge_props(e) for e in storage.get_edges() if e[2] == "REACHING_DEF"
    ]
    assert {"PROPERTY"} == {k for props in reaching for k in props or {}}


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


def test_flatgraph_write_then_read_keeps_storage(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    assert _snapshot(_read(tmp_path / "cpg.bin", schema)) == _snapshot(tiny)


def _file_edges(path: Path, inout: int) -> Counter[tuple[str, str, str, Any]]:
    """Edges of the entries of one direction as (src, dst, type,
    edge property value)."""
    file = flatgraph._File(path)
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
                ends = (own, other) if inout == flatgraph.OUTGOING else (other, own)
                prop = pool[values[i]] if values is not None else None
                edges[(*ends, entry["edgeLabel"], prop)] += 1
            at += count
    return edges


def test_flatgraph_write_incoming_entries_repeat_outgoing_edges(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    _write(tiny, tmp_path / "cpg.bin", schema)

    written = _file_edges(tmp_path / "cpg.bin", flatgraph.OUTGOING)
    assert written == _file_edges(tmp_path / "cpg.bin", flatgraph.INCOMING)
    assert sum(written.values()) == tiny.edge_count()


def test_flatgraph_write_removed_nodes_become_deleted_positions(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    removed = [_nid(schema, "LITERAL", 1), _nid(schema, "LITERAL", 4)]
    for nid in removed:
        tiny.remove_node(nid)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    assert renamed == {}
    manifest = flatgraph._File(tmp_path / "cpg.bin").manifest
    literal = manifest["nodes"][schema.kind("LITERAL")]
    assert (literal["nnodes"], literal["deletions"]) == (4, [1])
    assert _snapshot(_read(tmp_path / "cpg.bin", schema)) == _snapshot(tiny)


def test_flatgraph_write_new_nodes_take_free_positions(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    greet = _by_prop(tiny, "METHOD", "NAME", "greet")
    tiny.add_node("new-call")
    tiny.set_node_props("new-call", {"label": "CALL", "NAME": "greet"})
    tiny.add_node(_nid(schema, "METHOD", 0) + "x")
    tiny.set_node_props(_nid(schema, "METHOD", 0) + "x", {"label": "LOCAL"})
    tiny.new_edge("new-call", greet, "CALL")

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    new_call = _nid(schema, "CALL", 22)
    assert renamed == {
        "new-call": new_call,
        _nid(schema, "METHOD", 0) + "x": _nid(schema, "LOCAL", 6),
    }
    back = _read(tmp_path / "cpg.bin", schema)
    assert (new_call, greet, "CALL", 0) in set(back.out_edges(new_call))
    props = back.get_node_props(new_call) or {}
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
    tiny.set_node_props(far, {"label": "RETURN", "CODE": "return"})

    assert _write(tiny, tmp_path / "cpg.bin", schema) == {}

    manifest = flatgraph._File(tmp_path / "cpg.bin").manifest
    ret = manifest["nodes"][schema.kind("RETURN")]
    assert (ret["nnodes"], ret["deletions"]) == (8, [3, 4, 5, 6])
    back = _read(tmp_path / "cpg.bin", schema)
    assert back.get_node_prop(far, "CODE") == "return"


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
        tiny.set_node_props(nid, props)
    schema.check(tiny)

    renamed = _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    pair = back.get_node_props(renamed["pair"]) or {}
    assert (pair["node"], pair["tag"]) == (greet, renamed["tag"])
    assert back.get_node_prop(renamed["finding"], "evidence") == [
        greet,
        renamed["tag"],
        renamed["pair"],
    ]


def test_flatgraph_write_edge_without_property_gets_empty_marker(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    src, dst = _nid(schema, "CALL", 0), _nid(schema, "CALL", 1)
    eid = tiny.new_edge(src, dst, "REACHING_DEF")
    assert eid is not None

    _write(tiny, tmp_path / "cpg.bin", schema)

    assert _read(tmp_path / "cpg.bin", schema).get_edge_props(eid) == {
        "VARIABLE": "<empty>"
    }


def test_flatgraph_write_non_ascii_string_round_trips(
    tiny: Storage, tmp_path: Path, schema: JoernSchema
) -> None:
    call = _nid(schema, "CALL", 0)
    tiny.set_node_prop(call, "CODE", '$t = "héllo 世界"')

    _write(tiny, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.get_node_prop(call, "CODE") == '$t = "héllo 世界"'
    assert _snapshot(back) == _snapshot(tiny)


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
        storage.set_node_props(nid, props)

    renamed = _write(storage, tmp_path / "cpg.bin", schema)

    back = _read(tmp_path / "cpg.bin", schema)
    assert back.get_node_prop(renamed["a"], "POSSIBLE_TYPES") == ["int"]
    assert back.get_node_prop(renamed["b"], "POSSIBLE_TYPES") == []
    assert "POSSIBLE_TYPES" not in (back.get_node_props(renamed["c"]) or {})


@pytest.mark.parametrize(
    ("props", "edge", "word"),
    [
        ({"label": "NO_SUCH"}, None, "NO_SUCH"),  # unknown node label
        ({}, None, "label"),  # no node label
        ({"label": "LOCAL", "NOPE": 1}, None, "NOPE"),  # unknown property
        ({"label": "TAG_NODE_PAIR", "node": "x"}, None, "'x'"),  # dangling
        ({"label": "LOCAL"}, "NO_EDGE", "NO_EDGE"),  # unknown edge type
    ],
)
def test_flatgraph_write_schema_violation_raises_schema_error(
    tmp_path: Path,
    schema: JoernSchema,
    props: dict[str, Any],
    edge: str | None,
    word: str,
) -> None:
    storage = Storage()
    storage.add_node("a")
    storage.set_node_props("a", props)
    if edge is not None:
        storage.new_edge("a", "a", edge)

    with pytest.raises(SchemaError, match=word):
        _write(storage, tmp_path / "cpg.bin", schema)

    assert not (tmp_path / "cpg.bin").exists()


def test_flatgraph_read_several_values_of_single_property_raises(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    storage.add_node("a")
    storage.set_node_props("a", {"label": "LOCAL", "NAME": ["x", "y"]})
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
