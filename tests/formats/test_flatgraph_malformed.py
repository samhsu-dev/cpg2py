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
    A negative node count, a deleted position below 0 or past the node
    count, or an edge direction other than 0 and 1 raises FormatError
    naming the file.
test_flatgraph_read_keeps_the_format_error_of_an_inner_step:
    A FormatError raised while a manifest list entry or the string
    pool is read leaves with its own message and cause, not inside
    another FormatError.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import flatgraph
from cpg2py._formats.schema import JoernSchema


def _non_ascii_field(desc: dict[str, Any], field: str) -> None:
    digits = str.maketrans("0123456789", "０１２３４５６７８９")
    desc[field] = str(desc[field]).translate(digits)


@pytest.fixture(
    params=[
        lambda raw, broken: broken(raw, lambda m: m["nodes"][0].update(nnodes="٠")),
        *(
            pytest.param(
                lambda raw, broken, field=field: broken(
                    raw, lambda m: _non_ascii_field(m["stringPoolLength"], field)
                ),
                id=f"non-ascii-{field}",
            )
            for field in ("startOffset", "compressedLength", "decompressedLength")
        ),
        lambda raw, _: b"FLT GRPX" + raw[8:],  # wrong magic bytes
        lambda raw, _: raw[:12],  # header cut off
        lambda raw, _: raw[:8] + struct.pack("<q", len(raw) + 5) + raw[16:],
        lambda raw, _: raw[:-3],  # manifest cut off
        lambda raw, broken: broken(raw, lambda m: m.pop("nodes")),
        lambda raw, broken: broken(
            raw, lambda m: m["properties"][0]["qty"].update(startOffset=1)
        ),
        lambda raw, broken: broken(
            raw, lambda m: m["properties"][0]["property"].update(type="text")
        ),
        lambda raw, broken: broken(
            raw, lambda m: m["edges"][1].update(nodeLabel="NO_SUCH")
        ),  # an outgoing entry
        lambda raw, broken: broken(
            raw, lambda m: m["edges"][1]["neighbors"].update(type="int")
        ),  # neighbor count differs from the counts
        lambda raw, broken: broken(
            raw, lambda m: m["stringPoolLength"].update(type="long")
        ),  # byte size is no multiple of the value width
        lambda raw, broken: broken(raw, lambda m: m["nodes"][5].update(nnodes=1)),
        lambda raw, broken: broken(
            raw, lambda m: m["edges"][2].update(edgeLabel="CFG")
        ),  # an incoming entry naming edges no outgoing entry holds
    ],
)
def broken_flatgraph(
    request: pytest.FixtureRequest, tiny_fg: Path, break_manifest: Callable[..., bytes]
) -> bytes:
    corrupt: Callable[..., bytes] = request.param
    return corrupt(tiny_fg.read_bytes(), break_manifest)


def test_flatgraph_read_broken_file_raises_format_error(
    tmp_path: Path, schema: JoernSchema, broken_flatgraph: bytes
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(broken_flatgraph)

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    ("change", "message", "cause"),
    [
        (
            lambda m: [e.update(inout=3) for e in m["edges"]],
            "edge entry direction 3",
            type(None),
        ),  # raised inside a manifest list entry
        (
            lambda m: m["stringPoolLength"].pop("type"),
            "stringPoolLength: bad descriptor",
            KeyError,
        ),  # raised inside the string pool
    ],
)
def test_flatgraph_read_keeps_the_format_error_of_an_inner_step(
    tiny_fg: Path,
    tmp_path: Path,
    schema: JoernSchema,
    break_manifest: Callable[..., bytes],
    change: Any,
    message: str,
    cause: type,
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(break_manifest(tiny_fg.read_bytes(), change))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.message.startswith(message)
    assert type(excinfo.value.__cause__) is cause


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
    tiny_fg: Path,
    tmp_path: Path,
    schema: JoernSchema,
    break_manifest: Callable[..., bytes],
    change: Any,
    element: str,
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(break_manifest(tiny_fg.read_bytes(), change))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.message.startswith(f"malformed {element}: KeyError")


def test_flatgraph_read_several_values_of_single_property_raises(
    tmp_path: Path, schema: JoernSchema, write_flatgraph: Callable[..., Any]
) -> None:
    storage = Storage()
    storage.add_node("a")
    storage.set_node_properties("a", {"label": "LOCAL", "NAME": ["x", "y"]})
    write_flatgraph(storage, tmp_path / "cpg.bin", schema)

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(tmp_path / "cpg.bin", schema)

    assert "LOCAL.NAME" in excinfo.value.message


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
    tiny_fg: Path,
    tmp_path: Path,
    schema: JoernSchema,
    break_manifest: Callable[..., bytes],
    change: Any,
) -> None:
    path = tmp_path / "cpg.bin"
    path.write_bytes(break_manifest(tiny_fg.read_bytes(), change))

    with pytest.raises(FormatError) as excinfo:
        flatgraph.read(path, schema)

    assert excinfo.value.path == str(path)
