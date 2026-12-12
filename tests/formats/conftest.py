"""Fixtures of the graph file format tests."""

from __future__ import annotations

import copy
import json
import struct
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph, overflowdb
from cpg2py._formats._flatgraph_writer import FlatgraphWriter
from cpg2py._formats.schema import JoernSchema


@pytest.fixture(scope="session")
def tiny_exp(data_dir: Path) -> Path:
    """Exports of tiny-fg.bin by joern-export, one folder per format."""
    return data_dir / "tiny-exp"


@pytest.fixture(scope="session")
def schema() -> JoernSchema:
    return JoernSchema.bundled()


@pytest.fixture(scope="session")
def tiny_manifest(tiny_fg: Path) -> dict[str, Any]:
    """The JSON manifest at the end of tiny-fg.bin."""
    raw = tiny_fg.read_bytes()
    (offset,) = struct.unpack_from("<q", raw, 8)
    manifest: dict[str, Any] = json.loads(raw[offset:])
    return manifest


@pytest.fixture
def read_flatgraph() -> Callable[[Path, JoernSchema], Storage]:
    """Return a function that reads a flatgraph file into a Storage."""

    def read(path: Path, schema: JoernSchema) -> Storage:
        return Storage(flatgraph.read(path, schema))

    return read


@pytest.fixture
def read_overflowdb() -> Callable[[Path, JoernSchema], Storage]:
    """Return a function that reads an OverflowDB file into a
    Storage."""

    def read(path: Path, schema: JoernSchema) -> Storage:
        return Storage(overflowdb.read(path, schema))

    return read


@pytest.fixture
def write_cpg_bin() -> Callable[[Path, bytes], Path]:
    """Return a function that writes data to cpg.bin of a directory
    and returns the path of the file."""

    def write(tmp_path: Path, data: bytes) -> Path:
        path = tmp_path / "cpg.bin"
        path.write_bytes(data)
        return path

    return write


@pytest.fixture
def write_flatgraph() -> Callable[[Storage, Path, JoernSchema], dict[str, str]]:
    """Return a function that writes a storage as a flatgraph file and
    returns the changed node identifiers."""

    def write(storage: Storage, path: Path, schema: JoernSchema) -> dict[str, str]:
        return FlatgraphWriter(storage, schema).write(path)

    return write


@pytest.fixture
def tiny(
    tiny_fg: Path,
    schema: JoernSchema,
    read_flatgraph: Callable[[Path, JoernSchema], Storage],
) -> Storage:
    return read_flatgraph(tiny_fg, schema)


@pytest.fixture
def flatgraph_id() -> Callable[[JoernSchema, str, int], str]:
    """Return a function that gives the node identifier of a position
    of a node label."""

    def node_id(schema: JoernSchema, label: str, seq: int) -> str:
        return str(schema.kind(label) << 32 | seq)

    return node_id


@pytest.fixture
def check_sample_edges(
    schema: JoernSchema, flatgraph_id: Callable[[JoernSchema, str, int], str]
) -> Callable[[dict[Any, Any]], None]:
    """Return a function that checks the edges read from an export of
    the tiny sample: their number, and the edge properties of the two
    parallel REACHING_DEF edges, the second of which the export writes
    as an empty value."""

    def check(edges: dict[Any, Any]) -> None:
        block = flatgraph_id(schema, "BLOCK", 5)
        call = flatgraph_id(schema, "CALL", 12)
        assert len(edges) == 910
        assert edges[(block, call, "REACHING_DEF", 0)] == {"VARIABLE": "<empty>"}
        assert edges[(block, call, "REACHING_DEF", 1)] == {"VARIABLE": ""}

    return check


@pytest.fixture
def storage_snapshot() -> Callable[[Storage], dict[str, Any]]:
    """Return a function that copies the nodes with properties and the
    edges with keys and properties, which a later change of the
    storage leaves as it is."""

    def snapshot(storage: Storage) -> dict[str, Any]:
        return copy.deepcopy(
            {
                "nodes": {n: storage.node_properties(n) for n in storage.nodes()},
                "edges": {e: storage.edge_properties(e) for e in storage.edges()},
            }
        )

    return snapshot


@pytest.fixture
def node_by_property() -> Callable[[Storage, str, tuple[str, Any]], str]:
    """Return a function that gives the identifier of the only node of
    a label that holds a (property key, value)."""

    def by_property(storage: Storage, label: str, held: tuple[str, Any]) -> str:
        key, value = held
        found = [
            n
            for n in storage.nodes()
            if storage.node_property(n, "label") == label
            and storage.node_property(n, key) == value
        ]
        assert len(found) == 1
        return found[0]

    return by_property


@pytest.fixture
def break_manifest() -> Callable[[bytes, Any], bytes]:
    """Return a function that applies a change to the manifest of the
    bytes of a flatgraph file and returns the changed bytes."""

    def broken(raw: bytes, change: Any) -> bytes:
        (offset,) = struct.unpack_from("<q", raw, 8)
        manifest = json.loads(raw[offset:])
        change(manifest)
        return raw[:offset] + json.dumps(manifest).encode()

    return broken


@pytest.fixture
def add_identifiers(
    flatgraph_id: Callable[[JoernSchema, str, int], str],
) -> Callable[[Storage, JoernSchema, int], list[str]]:
    """Return a function that adds n IDENTIFIER nodes to a storage and
    returns their identifiers."""

    def identifiers(storage: Storage, schema: JoernSchema, n: int) -> list[str]:
        nids = [flatgraph_id(schema, "IDENTIFIER", seq) for seq in range(n)]
        for nid in nids:
            storage.add_node(nid)
            storage.set_node_property(nid, "label", "IDENTIFIER")
        return nids

    return identifiers
