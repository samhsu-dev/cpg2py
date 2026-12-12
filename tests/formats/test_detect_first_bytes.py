"""Tests of format detection from the first bytes of a file
(cpg2py._formats).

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
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import Storage, load_storage, save_json
from cpg2py._exceptions import FormatError
from cpg2py._formats import GraphFormat, detect_format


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


def _file_with_text_ending_at(path: Path, texts: tuple[bytes, bytes], end: int) -> Path:
    """Write the first of texts, then the second so that it ends at
    byte end (counted from 1), then 8192 spaces, which keep it out of
    the last 4096 bytes."""
    first, text = texts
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
    path = _file_with_text_ending_at(tmp_path / "graph", (b"{", b'"@type"'), end)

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
    texts = (b"<?xml?>", b"<graphml")
    inside = _file_with_text_ending_at(tmp_path / "in", texts, end)
    outside = _file_with_text_ending_at(tmp_path / "out", texts, 4097)

    assert detect_format(inside) is GraphFormat.GRAPHML
    with pytest.raises(FormatError) as excinfo:
        detect_format(outside)

    assert excinfo.value.path == str(outside)
