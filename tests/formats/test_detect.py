"""Tests of format detection and reader selection (cpg2py._formats).

test_detect_format_joern_samples_named_by_format:
    Each Joern 4 sample of tests/data, file or folder, gets its format.
test_detect_format_storage_json_files_are_json:
    The JSON files of the load_storage tests are JSON.
test_graph_format_values_name_formats:
    GraphFormat has seven members, each with its documented value, and
    "csv" names no format.
test_detect_format_phpjoern_folder_is_phpjoern_csv:
    A folder holding nodes.csv and rels.csv is a phpjoern CSV pair.
test_detect_format_first_bytes_name_format:
    The first bytes of a file decide among the file formats.
test_detect_format_graphson_key_counts_within_first_4096_bytes:
    A first key "@type" that ends at byte 4095 or 4096 gives GRAPHSON;
    one that ends at byte 4097 gives JSON.
test_detect_format_text_inside_object_leaves_json:
    A JSON object whose first key is another one stays JSON, whatever
    GraphSON text it holds as a value, a later key or a nested key.
test_detect_format_saved_tinker_graph_property_is_json:
    A storage saved with the property value "tinker:graph" is detected
    as JSON.
test_detect_format_graphml_element_counts_within_first_4096_bytes:
    A "<graphml" text that ends at byte 4095 or 4096 gives GRAPHML; one
    that ends at byte 4097 matches no format.
test_detect_format_unmatched_path_raises_format_error:
    A file that no rule matches raises FormatError naming it.
test_detect_format_unmatched_folder_raises_format_error:
    A folder that no rule matches raises FormatError naming it.
test_detect_format_missing_path_raises_os_error:
    A path that does not exist raises OSError.
test_detect_format_takes_path_as_str:
    A path given as str gets the format of each Joern 4 sample.
test_read_graph_takes_path_as_str:
    Each reader gives the nodes of its sample for a path given as str.
test_read_graph_flatgraph_returns_base_layer:
    read_graph runs the flatgraph reader, named by GraphFormat or by
    its value.
test_read_graph_unknown_format_name_raises_value_error:
    A format name no GraphFormat has raises ValueError.
test_read_graph_empty_file_raises_format_error:
    Each reader of a single file rejects a file of no bytes.
test_read_graph_json_and_phpjoern_raise_format_error:
    JSON and phpjoern CSV have no reader under read_graph.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import Storage, load_storage, save_json
from cpg2py._exceptions import FormatError
from cpg2py._formats import GraphFormat, detect_format, read_graph
from cpg2py._formats.schema import JoernSchema


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("tiny-fg.bin", GraphFormat.FLATGRAPH),  # joern-parse output
        ("tiny-exp/neo4jcsv", GraphFormat.NEO4J_CSV),  # export folder
        ("tiny-exp/graphml", GraphFormat.GRAPHML),  # folder of export.xml
        ("tiny-exp/graphml/export.xml", GraphFormat.GRAPHML),  # the file
        ("tiny-exp/graphson", GraphFormat.GRAPHSON),  # folder of export.json
        ("tiny-exp/graphson/export.json", GraphFormat.GRAPHSON),  # the file
    ],
)
def test_detect_format_joern_samples_named_by_format(
    data_dir: Path, relative: str, expected: GraphFormat
) -> None:
    assert detect_format(data_dir / relative) is expected


def test_detect_format_storage_json_files_are_json(data_dir: Path) -> None:
    files = sorted((data_dir / "load_storage_json_accepts").glob("*.json"))

    assert files
    assert {detect_format(f) for f in files} == {GraphFormat.JSON}


def test_graph_format_values_name_formats() -> None:
    assert {member.name: member.value for member in GraphFormat} == {
        "FLATGRAPH": "flatgraph",
        "OVERFLOWDB": "overflowdb",
        "NEO4J_CSV": "neo4jcsv",
        "GRAPHML": "graphml",
        "GRAPHSON": "graphson",
        "JSON": "json",
        "PHPJOERN_CSV": "phpjoern-csv",
    }
    assert GraphFormat("phpjoern-csv") is GraphFormat.PHPJOERN_CSV
    with pytest.raises(ValueError):
        GraphFormat("csv")


def test_detect_format_phpjoern_folder_is_phpjoern_csv(tmp_path: Path) -> None:
    (tmp_path / "nodes.csv").write_text("id:int\n1\n", encoding="utf-8")
    (tmp_path / "rels.csv").write_text("start\tend\ttype\n", encoding="utf-8")

    assert detect_format(tmp_path) is GraphFormat.PHPJOERN_CSV


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (b"H:2,block:2,blockSize:1000\n", GraphFormat.OVERFLOWDB),
        (b"\n  <?xml version='1.0'?><graphml>", GraphFormat.GRAPHML),
        (b' {"@type": "tinker:graph", "@value": {}}', GraphFormat.GRAPHSON),
        (
            b'{"@value": {}' + b" " * 8000 + b', "@type": "tinker:graph"}',
            GraphFormat.GRAPHSON,
        ),
        (b'\t{"nodes": {}, "edges": []}', GraphFormat.JSON),
    ],
)
def test_detect_format_first_bytes_name_format(
    tmp_path: Path, head: bytes, expected: GraphFormat
) -> None:
    path = tmp_path / "graph"
    path.write_bytes(head)

    assert detect_format(path) is expected


def _file_with_text_ending_at(path: Path, first: bytes, text: bytes, end: int) -> Path:
    """Write first, then text so that it ends at byte end (counted
    from 1), then 8192 spaces, which keep text out of the last 4096
    bytes."""
    gap = b" " * (end - len(first) - len(text))
    path.write_bytes(first + gap + text + b" " * 8192)
    return path


@pytest.mark.parametrize(
    ("end", "expected"),
    [
        (4095, GraphFormat.GRAPHSON),  # one byte before the limit
        (4096, GraphFormat.GRAPHSON),  # last byte within the limit
        (4097, GraphFormat.JSON),  # last byte past the limit
    ],
)
def test_detect_format_graphson_key_counts_within_first_4096_bytes(
    tmp_path: Path, end: int, expected: GraphFormat
) -> None:
    path = _file_with_text_ending_at(tmp_path / "graph", b"{", b'"@type"', end)

    assert detect_format(path) is expected


@pytest.mark.parametrize(
    "content",
    [
        b'{"nodes": {"1": {"a": "tinker:graph"}}, "edges": []}',  # value
        b'{"nodes": {}, "edges": [], "@type": "tinker:graph"}',  # later key
        b'{"nodes": {"@type": {"@value": 1}}, "edges": []}',  # nested key
        b'{"@types": "tinker:graph"}',  # longer first key
        b"{}",  # no key
    ],
)
def test_detect_format_text_inside_object_leaves_json(
    tmp_path: Path, content: bytes
) -> None:
    path = tmp_path / "graph"
    path.write_bytes(content)

    assert detect_format(path) is GraphFormat.JSON


def test_detect_format_saved_tinker_graph_property_is_json(tmp_path: Path) -> None:
    storage = Storage()
    storage.add_node("1")
    storage.set_node_property("1", "name", "tinker:graph")
    path = tmp_path / "graph.json"

    save_json(storage, path)

    assert detect_format(path) is GraphFormat.JSON
    assert load_storage(path).node_properties("1") == {"name": "tinker:graph"}


@pytest.mark.parametrize(
    "end",
    [
        4095,  # one byte before the limit
        4096,  # last byte within the limit
    ],
)
def test_detect_format_graphml_element_counts_within_first_4096_bytes(
    tmp_path: Path, end: int
) -> None:
    inside = _file_with_text_ending_at(tmp_path / "in", b"<?xml?>", b"<graphml", end)
    outside = _file_with_text_ending_at(tmp_path / "out", b"<?xml?>", b"<graphml", 4097)

    assert detect_format(inside) is GraphFormat.GRAPHML
    with pytest.raises(FormatError) as excinfo:
        detect_format(outside)

    assert excinfo.value.path == str(outside)


@pytest.mark.parametrize(
    "content",
    [
        b"",  # empty file
        b"plain text",  # no rule matches
        b"<html></html>",  # XML that is not GraphML
        b"[1, 2]",  # JSON that is not an object
    ],
)
def test_detect_format_unmatched_path_raises_format_error(
    tmp_path: Path, content: bytes
) -> None:
    path = tmp_path / "graph"
    path.write_bytes(content)

    with pytest.raises(FormatError) as excinfo:
        detect_format(path)

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    "names",
    [
        (),  # empty folder
        ("export.xml", "export.json"),  # two candidate files
        ("nodes.csv",),  # phpjoern node file without edge file
    ],
)
def test_detect_format_unmatched_folder_raises_format_error(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    for name in names:
        (tmp_path / name).write_text("{}", encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        detect_format(tmp_path)

    assert excinfo.value.path == str(tmp_path)


def test_detect_format_missing_path_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        detect_format(tmp_path / "missing.bin")


_SAMPLES = [
    ("tiny-fg.bin", GraphFormat.FLATGRAPH),
    ("tiny-odb.bin", GraphFormat.OVERFLOWDB),
    ("tiny-exp/neo4jcsv", GraphFormat.NEO4J_CSV),
    ("tiny-exp/graphml/export.xml", GraphFormat.GRAPHML),
    ("tiny-exp/graphson/export.json", GraphFormat.GRAPHSON),
]


@pytest.mark.parametrize(("relative", "expected"), _SAMPLES)
def test_detect_format_takes_path_as_str(
    data_dir: Path, relative: str, expected: GraphFormat
) -> None:
    assert detect_format(str(data_dir / relative)) is expected  # type: ignore[arg-type]


@pytest.mark.parametrize(("relative", "fmt"), _SAMPLES)
def test_read_graph_takes_path_as_str(
    data_dir: Path, schema: JoernSchema, relative: str, fmt: GraphFormat
) -> None:
    path = data_dir / relative

    base = read_graph(str(path), fmt, schema)  # type: ignore[arg-type]

    assert base.ids == read_graph(path, fmt, schema).ids
    assert base.ids


@pytest.mark.parametrize("fmt", [GraphFormat.FLATGRAPH, "flatgraph"])
def test_read_graph_flatgraph_returns_base_layer(
    tiny_fg: Path, schema: JoernSchema, fmt: GraphFormat | str
) -> None:
    base = read_graph(tiny_fg, fmt, schema)

    assert len(base.ids) == 193


def test_read_graph_unknown_format_name_raises_value_error(
    tiny_fg: Path, schema: JoernSchema
) -> None:
    with pytest.raises(ValueError, match="cpgbin"):
        read_graph(tiny_fg, "cpgbin", schema)


@pytest.mark.parametrize(
    "fmt",
    [
        GraphFormat.FLATGRAPH,
        GraphFormat.OVERFLOWDB,
        GraphFormat.GRAPHML,
        GraphFormat.GRAPHSON,
    ],
)
def test_read_graph_empty_file_raises_format_error(
    tmp_path: Path, schema: JoernSchema, fmt: GraphFormat
) -> None:
    path = tmp_path / "graph"
    path.write_bytes(b"")

    with pytest.raises(FormatError) as excinfo:
        read_graph(path, fmt, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize("fmt", [GraphFormat.JSON, GraphFormat.PHPJOERN_CSV])
def test_read_graph_json_and_phpjoern_raise_format_error(
    tmp_path: Path, schema: JoernSchema, fmt: GraphFormat
) -> None:
    with pytest.raises(FormatError):
        read_graph(tmp_path, fmt, schema)
