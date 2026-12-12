"""Tests of the JSON file reader (cpg2py._json_file) on files that
break the JSON file layout, through load_storage.

Test index:

test_load_storage_json_invalid_file_raises_format_error:
    Each invalid sample file raises FormatError naming the file and
    the broken element.
test_load_storage_json_not_json_text_raises_format_error:
    A file of no bytes, of bytes that are not UTF-8, of text that is
    not JSON or of values nested too deep raises FormatError.
test_load_storage_json_wrong_value_type_raises_format_error:
    A value of another JSON type than the layout states at its place
    raises FormatError naming the place.
test_load_storage_json_incoming_bad_pair_raises_format_error:
    A pair naming an unknown node, or more edges than the file holds,
    raises FormatError.
test_load_storage_json_format_error_is_value_error:
    The error of an invalid file is caught as ValueError.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from cpg2py import FormatError, load_storage

_EDGE = '{"from": "1", "to": "2", "type": "T"}'


def _write(tmp_path: Path, data: str | bytes) -> Path:
    path = tmp_path / "graph.json"
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    return path


def _graph(edges: str = "[]", rest: str = "") -> str:
    return '{"nodes": {"1": {}, "2": {}}, "edges": ' + edges + rest + "}"


@pytest.mark.parametrize(
    "case",
    [
        "only_edges",  # "nodes" key missing
        "only_nodes",  # "edges" key missing
        "empty_object",  # both keys missing
        "malformed_json",  # text is not JSON
        "edge_without_from",  # edge object lacks "from"
        "edge_without_to",  # edge object lacks "to"
        "edge_without_type",  # edge object lacks "type"
        "duplicate_edge",  # one edge identifier named twice
    ],
)
def test_load_storage_json_invalid_file_raises_format_error(
    data_dir: Path, case: str
) -> None:
    folder = data_dir / "load_storage_json_rejects"
    expected = json.loads((folder / "expected.json").read_text(encoding="utf-8"))
    path = folder / f"{case}.json"

    with pytest.raises(FormatError, match=expected[case]["match"]) as excinfo:
        load_storage(path, "json")

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    ("data", "names"),
    [
        pytest.param(b"", "not JSON", id="no-bytes"),
        pytest.param(b"\xff\xfe\x00garbage\x80", "not UTF-8", id="not-utf-8"),
        pytest.param('{"nodes": {}, "edges": [', "not JSON", id="cut-off"),
        pytest.param("[" * 100000, "nested", id="nested-too-deep"),
    ],
)
def test_load_storage_json_not_json_text_raises_format_error(
    tmp_path: Path, data: str | bytes, names: str
) -> None:
    path = _write(tmp_path, data)

    with pytest.raises(FormatError) as excinfo:
        load_storage(path, "json")

    assert excinfo.value.path == str(path)
    assert names in excinfo.value.message


@pytest.mark.parametrize(
    ("text", "names"),
    [
        pytest.param("[]", "top-level", id="top-array"),
        pytest.param("null", "top-level", id="top-null"),
        pytest.param('{"nodes": [], "edges": []}', '"nodes"', id="nodes-array"),
        pytest.param('{"nodes": null, "edges": []}', '"nodes"', id="nodes-null"),
        pytest.param('{"nodes": {"7": null}, "edges": []}', "'7'", id="node-null"),
        pytest.param('{"nodes": {"7": []}, "edges": []}', "'7'", id="node-array"),
        pytest.param('{"nodes": {}, "edges": {}}', '"edges"', id="edges-object"),
        pytest.param(_graph("[1]"), "edge 0", id="edge-number"),
        pytest.param(_graph(f"[{_EDGE}, null]"), "edge 1", id="edge-null"),
        pytest.param(
            _graph('[{"from": null, "to": "2", "type": "T"}]'),
            '"from"',
            id="from-null",
        ),
        pytest.param(
            _graph('[{"from": "1", "to": true, "type": "T"}]'), '"to"', id="to-boolean"
        ),
        pytest.param(
            _graph('[{"from": "1", "to": "2", "type": 1.5}]'), '"type"', id="type-float"
        ),
        pytest.param(
            _graph('[{"from": "1", "to": "2", "type": ["T"]}]'),
            '"type"',
            id="type-array",
        ),
        pytest.param(
            _graph(f'[{_EDGE[:-1]}, "props": false}}]'), '"props"', id="props-false"
        ),
        pytest.param(
            _graph(f'[{_EDGE[:-1]}, "props": null}}]'), '"props"', id="props-null"
        ),
        pytest.param(
            _graph(f'[{_EDGE[:-1]}, "key": -1}}]'), "edge 0", id="key-negative"
        ),
        pytest.param(
            _graph(rest=', "incoming": []'), '"incoming"', id="incoming-array"
        ),
        pytest.param(
            _graph(rest=', "incoming": null'), '"incoming"', id="incoming-null"
        ),
        pytest.param(
            _graph(rest=', "incoming": {"2": 5}'), "'2'", id="incoming-entry-number"
        ),
        pytest.param(
            _graph(f"[{_EDGE}]", ', "incoming": {"2": [["T"]]}'),
            "'2'",
            id="incoming-pair-of-one",
        ),
        pytest.param(
            _graph(f"[{_EDGE}]", ', "incoming": {"2": [["T", "1", "x"]]}'),
            "'2'",
            id="incoming-pair-of-three",
        ),
        pytest.param(
            _graph(f"[{_EDGE}]", ', "incoming": {"2": ["T1"]}'),
            "'2'",
            id="incoming-pair-is-text",
        ),
        pytest.param(
            _graph(f"[{_EDGE}]", ', "incoming": {"2": [["T", null]]}'),
            "'2'",
            id="incoming-source-null",
        ),
    ],
)
def test_load_storage_json_wrong_value_type_raises_format_error(
    tmp_path: Path, text: str, names: str
) -> None:
    path = _write(tmp_path, text)

    with pytest.raises(FormatError) as excinfo:
        load_storage(path, "json")

    assert excinfo.value.path == str(path)
    assert names in excinfo.value.message


@pytest.mark.parametrize(
    ("pairs", "names"),
    [
        pytest.param({"9": [["T", "1"]]}, "'9'", id="unknown-target"),
        pytest.param({"2": [["T", "8"]]}, "'8'", id="unknown-source"),
        pytest.param(
            {"2": [["T", "1"], ["T", "1"]]}, "more edges", id="one-edge-named-twice"
        ),
        pytest.param({"2": [["U", "1"]]}, "more edges", id="no-edge-of-that-type"),
    ],
)
def test_load_storage_json_incoming_bad_pair_raises_format_error(
    tmp_path: Path, pairs: dict[str, Any], names: str
) -> None:
    path = _write(tmp_path, _graph(f"[{_EDGE}]", f', "incoming": {json.dumps(pairs)}'))

    with pytest.raises(FormatError) as excinfo:
        load_storage(path)

    assert excinfo.value.path == str(path)
    assert names in excinfo.value.message


def test_load_storage_json_format_error_is_value_error(tmp_path: Path) -> None:
    path = _write(tmp_path, "[]")

    with pytest.raises(ValueError) as excinfo:
        load_storage(path, "json")

    assert isinstance(excinfo.value, FormatError)
