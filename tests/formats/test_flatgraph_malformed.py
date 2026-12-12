"""Tests of reading a malformed flatgraph file
(cpg2py._formats.flatgraph).

test_flatgraph_read_broken_file_raises_format_error:
    A broken header, manifest or array raises FormatError naming the
    file.
test_flatgraph_read_manifest_lacking_key_names_the_entry:
    A manifest that lacks a list, or an entry that lacks a key, raises
    FormatError whose message names the list or the entry by index.
test_flatgraph_read_several_values_of_single_property_raises:
    A single-valued property with a count above 1 raises FormatError.
test_flatgraph_read_manifest_value_out_of_range_raises_format_error:
    Disabled reproduction: a negative node count, a deleted position
    below 0 or past the node count, or an edge direction other than 0
    and 1 raises FormatError naming the file.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import flatgraph
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema


def _write(storage: Storage, path: Path, schema: JoernSchema) -> dict[str, str]:
    return FlatgraphWriter(storage, schema).write(path)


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


def test_flatgraph_read_several_values_of_single_property_raises(
    tmp_path: Path, schema: JoernSchema
) -> None:
    storage = Storage()
    storage.add_node("a")
    storage.set_node_properties("a", {"label": "LOCAL", "NAME": ["x", "y"]})
    _write(storage, tmp_path / "cpg.bin", schema)

    with pytest.raises(FormatError, match="LOCAL.NAME"):
        flatgraph.read(tmp_path / "cpg.bin", schema)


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
