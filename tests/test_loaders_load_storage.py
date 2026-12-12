"""Tests of the format dispatch of the graph loaders (cpg2py._loaders).

test_load_storage_flatgraph_reads_base_layer:
    The flatgraph sample, by detection, format name or GraphFormat,
    becomes a new Storage with the nodes and edges of read_graph.
test_load_storage_json_reads_graph:
    A JSON file, detected or named, given as a Path or a str, becomes
    a new Storage with its nodes, edges and properties.
test_load_storage_json_missing_file_raises_os_error:
    An absent JSON file raises OSError.
test_load_storage_passes_schema_to_reader:
    The schema argument, not the bundled schema, names the edge
    property of the reader.
test_load_storage_unknown_format_name_raises_value_error:
    A format name no GraphFormat has, "csv" included, raises
    ValueError.
test_load_storage_undetectable_raises_format_error:
    A file that matches no format raises FormatError.
test_load_storage_export_folder_reads_its_export_file:
    Disabled reproduction: load_storage of a folder whose only graph
    file is export.xml or export.json reads the 193 nodes and 910
    edges of that file.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import FormatError, GraphFormat, JoernSchema, load_storage
from cpg2py._abc import Storage
from cpg2py._formats import read_graph


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _expected(directory: Path) -> Any:
    return json.loads((directory / "expected.json").read_text(encoding="utf-8"))


def _tiny_fg(data_dir: Path) -> Path:
    return data_dir / "tiny-fg.bin"


def _snapshot(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return a copy of every node and edge of a storage with its
    properties, which a later change of the storage leaves as it is."""
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
    return copy.deepcopy((nodes, edges))


@pytest.mark.parametrize("fmt", [None, "flatgraph", GraphFormat.FLATGRAPH])
def test_load_storage_flatgraph_reads_base_layer(
    data_dir: Path, fmt: GraphFormat | str | None
) -> None:
    path = _tiny_fg(data_dir)
    expected = Storage(read_graph(path, GraphFormat.FLATGRAPH, JoernSchema.bundled()))

    loaded = load_storage(str(path), fmt)

    assert isinstance(loaded, Storage)
    assert loaded.node_count() == 193
    assert _snapshot(loaded) == _snapshot(expected)


@pytest.mark.parametrize("fmt", [None, "json", GraphFormat.JSON])
@pytest.mark.parametrize(
    "as_type",
    [
        Path,  # path object
        str,  # path text
    ],
)
def test_load_storage_json_reads_graph(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    as_type: Callable[[Path], Any],
    fmt: GraphFormat | str | None,
) -> None:
    directory = _case(data_dir, "load_storage_json_populates")

    loaded = load_storage(as_type(directory / "graph.json"), fmt)

    assert isinstance(loaded, Storage)
    assert graph_snapshot(loaded) == _expected(directory)["graph"]


def test_load_storage_json_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        load_storage(tmp_path / "absent.json", "json")


def test_load_storage_passes_schema_to_reader(data_dir: Path) -> None:
    bundled = JoernSchema.bundled()
    without_reaching_def = JoernSchema(
        bundled.version,
        {label: bundled.properties(label) for label in bundled.node_labels},
        {
            etype: bundled.edge_property(etype)
            for etype in bundled.edge_types
            if etype != "REACHING_DEF"
        },
        {},
    )
    eid = ("30064771072", "124554051584", "REACHING_DEF", 0)

    default = load_storage(_tiny_fg(data_dir))
    given = load_storage(_tiny_fg(data_dir), schema=without_reaching_def)

    assert list(default.edge_properties(eid)) == ["VARIABLE"]
    assert list(given.edge_properties(eid)) == ["PROPERTY"]


@pytest.mark.parametrize(
    "name",
    [
        "no-such-format",  # never a format name
        "csv",  # names neither PHPJOERN_CSV nor NEO4J_CSV
    ],
)
def test_load_storage_unknown_format_name_raises_value_error(
    data_dir: Path, name: str
) -> None:
    with pytest.raises(ValueError):
        load_storage(_tiny_fg(data_dir), name)


def test_load_storage_undetectable_raises_format_error(tmp_path: Path) -> None:
    path = tmp_path / "plain.txt"
    path.write_text("not a graph", encoding="utf-8")

    with pytest.raises(FormatError):
        load_storage(path)


@pytest.mark.xfail(
    strict=True,
    reason="load_storage passes an export folder, not its export file, "
    "to the GraphML and GraphSON readers and raises IsADirectoryError",
)
@pytest.mark.parametrize("folder", ["graphml", "graphson"])
def test_load_storage_export_folder_reads_its_export_file(
    data_dir: Path, folder: str
) -> None:
    loaded = load_storage(data_dir / "tiny-exp" / folder)

    assert loaded.node_count() == 193
    assert loaded.edge_count() == 910
