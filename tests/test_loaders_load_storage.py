"""Tests of the format dispatch of the graph loaders (cpg2py._loaders).

test_load_storage_flatgraph_reads_base_layer:
    The flatgraph sample, by detection, format name or GraphFormat,
    becomes a new Storage with the nodes and edges of read_graph.
test_load_storage_json_reads_graph:
    A JSON file, detected or named, given as a Path or a str, becomes
    a new Storage with its nodes, edges and properties.
test_load_storage_names_its_second_parameter_graph_format:
    The keyword graph_format names the format; the keyword format
    raises TypeError.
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
    load_storage of a folder whose only graph file is export.xml or
    export.json reads the 193 nodes and 910 edges of that file, with
    a detected and with a given format.
test_load_storage_export_folder_without_its_file_raises_os_error:
    A folder given as graphml that holds no export.xml raises
    OSError naming that file.
"""

from __future__ import annotations

import errno
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py import FormatError, GraphFormat, JoernSchema, load_storage
from cpg2py._abc import Storage
from cpg2py._formats import read_graph


@pytest.mark.parametrize("fmt", [None, "flatgraph", GraphFormat.FLATGRAPH])
def test_load_storage_flatgraph_reads_base_layer(
    tiny_fg: Path,
    storage_copy: Callable[[Storage], Any],
    fmt: GraphFormat | str | None,
) -> None:
    path = tiny_fg
    expected = Storage(read_graph(path, GraphFormat.FLATGRAPH, JoernSchema.bundled()))

    loaded = load_storage(str(path), fmt)

    assert isinstance(loaded, Storage)
    assert loaded.node_count() == 193
    assert storage_copy(loaded) == storage_copy(expected)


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
    case_dir: Callable[..., Path],
    expected_json: Callable[[Path], Any],
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    as_type: Callable[[Path], Any],
    fmt: GraphFormat | str | None,
) -> None:
    directory = case_dir(data_dir, "load_storage_json_populates")

    loaded = load_storage(as_type(directory / "graph.json"), fmt)

    assert isinstance(loaded, Storage)
    assert graph_snapshot(loaded) == expected_json(directory)["graph"]


def test_load_storage_names_its_second_parameter_graph_format(
    tiny_fg: Path,
) -> None:
    loader: Callable[..., Storage] = load_storage

    loaded = loader(tiny_fg, graph_format="flatgraph")
    with pytest.raises(TypeError) as excinfo:
        loader(tiny_fg, format="flatgraph")

    assert loaded.node_count() == 193
    assert "'format'" in excinfo.value.args[0]


def test_load_storage_json_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError) as excinfo:
        load_storage(tmp_path / "absent.json", "json")

    assert excinfo.value.errno == errno.ENOENT


def test_load_storage_passes_schema_to_reader(tiny_fg: Path) -> None:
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

    default = load_storage(tiny_fg)
    given = load_storage(tiny_fg, schema=without_reaching_def)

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
    tiny_fg: Path, name: str
) -> None:
    with pytest.raises(ValueError) as excinfo:
        load_storage(tiny_fg, name)

    assert repr(name) in excinfo.value.args[0]


def test_load_storage_undetectable_raises_format_error(tmp_path: Path) -> None:
    path = tmp_path / "plain.txt"
    path.write_text("not a graph", encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        load_storage(path)

    assert excinfo.value.path == str(path)
    assert excinfo.value.message == "matches no graph file format"


@pytest.mark.parametrize(
    ("folder", "fmt"),
    [
        ("graphml", None),  # detected by export.xml
        ("graphson", None),  # detected by export.json
        ("graphml", "graphml"),  # given format, export.xml
        ("graphson", GraphFormat.GRAPHSON),  # given format, export.json
    ],
)
def test_load_storage_export_folder_reads_its_export_file(
    data_dir: Path, folder: str, fmt: GraphFormat | str | None
) -> None:
    loaded = load_storage(data_dir / "tiny-exp" / folder, fmt)

    assert loaded.node_count() == 193
    assert loaded.edge_count() == 910


def test_load_storage_export_folder_without_its_file_raises_os_error(
    tmp_path: Path,
) -> None:
    with pytest.raises(OSError) as excinfo:
        load_storage(tmp_path, "graphml")

    assert excinfo.value.filename == str(tmp_path / "export.xml")
