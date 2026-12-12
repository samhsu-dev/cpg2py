"""Tests of the edge keys the JSON file reader gives
(cpg2py._json_file), through load_storage.

test_load_storage_json_key_forms_state_the_edge_key:
    A JSON integer and a string of ASCII decimal digits state an
    edge key.
test_load_storage_json_edge_without_key_takes_smallest_unused_key:
    An edge object without "key", or with null, takes the smallest
    edge key no edge object states and no earlier one took.
test_load_storage_json_refused_key_raises_format_error:
    A boolean, a negative number, a fraction, an exponent or any
    other invalid key raises FormatError naming the file and edge.
test_load_storage_json_key_of_many_digits_is_read:
    A "key" of more digits than the digit limit of Python is read,
    written as a JSON number or as a string.
test_load_storage_json_property_of_many_digits_is_read:
    An integer property value of that many digits is read, also a
    negative one.
test_load_storage_json_key_above_array_range_round_trips:
    An edge key of 2**32 is the same after save_json and load_storage.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from cpg2py import FormatError, Storage, load_storage, save_json

_MANY_DIGITS = "7" * 4301


def _write_edges(tmp_path: Path, edges: str) -> Path:
    """Write a JSON file of the nodes 1 and 2 with the edges text."""
    path = tmp_path / "graph.json"
    text = '{"nodes": {"1": {}, "2": {}}, "edges": [' + edges + "]}"
    path.write_text(text, encoding="utf-8")
    return path


def _edge(key: str | None = None, props: str = "{}") -> str:
    """Return the text of an edge object from 1 to 2 of type T."""
    stated = "" if key is None else f', "key": {key}'
    return f'{{"from": "1", "to": "2", "type": "T"{stated}, "props": {props}}}'


def _keys(storage: Storage) -> list[int]:
    return [edge[3] for edge in storage.edges()]


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        pytest.param("3", 3, id="integer"),
        pytest.param('"3"', 3, id="decimal-string"),
        pytest.param("4294967296", 2**32, id="above-32-bits"),
    ],
)
def test_load_storage_json_key_forms_state_the_edge_key(
    tmp_path: Path, key: str, expected: int
) -> None:
    loaded = load_storage(_write_edges(tmp_path, _edge(key)))

    assert list(loaded.edges()) == [("1", "2", "T", expected)]
    assert type(_keys(loaded)[0]) is int


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        pytest.param([None, None], [0, 1], id="two-without-key"),
        pytest.param(["0", None], [0, 1], id="zero-then-none"),
        # the stated key is kept; the first edge takes the next one
        pytest.param([None, "0"], [1, 0], id="none-then-zero"),
        pytest.param(["null", "0"], [1, 0], id="null-then-zero"),
        pytest.param([None, "3", None], [0, 3, 1], id="gap-is-kept"),
        pytest.param([None, "1", "0", None], [2, 1, 0, 3], id="mixed"),
    ],
)
def test_load_storage_json_edge_without_key_takes_smallest_unused_key(
    tmp_path: Path, keys: list[str | None], expected: list[int]
) -> None:
    path = _write_edges(tmp_path, ", ".join(_edge(key) for key in keys))

    loaded = load_storage(path)

    assert _keys(loaded) == expected


@pytest.mark.parametrize(
    "key",
    [
        pytest.param("true", id="true"),
        pytest.param("false", id="false"),
        pytest.param("-1", id="negative"),
        pytest.param("3.0", id="number-of-integer-value"),
        pytest.param("1e2", id="number-with-exponent"),
        pytest.param("1.5", id="fraction"),
        pytest.param('"-1"', id="string-with-minus"),
        pytest.param('"1.0"', id="string-with-point"),
        pytest.param('""', id="empty-string"),
        pytest.param('"٣"', id="arabic-indic"),
        pytest.param('"x"', id="letters"),
        pytest.param("[1]", id="array"),
        pytest.param("{}", id="object"),
    ],
)
def test_load_storage_json_refused_key_raises_format_error(
    tmp_path: Path, key: str
) -> None:
    path = _write_edges(tmp_path, _edge(key))

    with pytest.raises(FormatError) as excinfo:
        load_storage(path)

    assert excinfo.value.path == str(path)
    assert excinfo.value.message.startswith(
        "edge 0: an edge key is a non-negative integer"
    )


@pytest.mark.parametrize(
    "key",
    [
        pytest.param(_MANY_DIGITS, id="number"),
        pytest.param(f'"{_MANY_DIGITS}"', id="string"),
    ],
)
def test_load_storage_json_key_of_many_digits_is_read(tmp_path: Path, key: str) -> None:
    path = _write_edges(tmp_path, _edge(key, '{"w": 1}') + ", " + _edge())

    loaded = load_storage(path)

    long_key, short_key = _keys(loaded)
    assert long_key // 10**4300 == 7
    assert long_key % 10**6 == 777777
    assert short_key == 0
    assert loaded.edge_property(("1", "2", "T", long_key), "w") == 1


@pytest.mark.parametrize(
    ("sign", "factor"),
    [
        pytest.param("", 1, id="positive"),
        pytest.param("-", -1, id="negative"),
    ],
)
def test_load_storage_json_property_of_many_digits_is_read(
    tmp_path: Path, sign: str, factor: int
) -> None:
    props = f'{{"w": {sign}{_MANY_DIGITS}, "f": 1.5, "n": -2}}'
    path = _write_edges(tmp_path, _edge("0", props))

    loaded = load_storage(path)

    value: Any = loaded.edge_property(("1", "2", "T"), "w")
    assert value * factor // 10**4300 == 7
    assert value * factor % 10**6 == 777777
    assert loaded.edge_property(("1", "2", "T"), "f") == 1.5
    assert loaded.edge_property(("1", "2", "T"), "n") == -2


def test_load_storage_json_key_above_array_range_round_trips(
    tmp_path: Path, storage_with_single_edge: Storage
) -> None:
    storage = storage_with_single_edge
    storage.add_edge("1", "2", "T", 2**32)
    path = tmp_path / "graph.json"

    save_json(storage, path)
    loaded = load_storage(path)

    assert json.loads(path.read_text(encoding="utf-8"))["edges"][1]["key"] == 2**32
    assert list(loaded.edges()) == [("1", "2", "T", 0), ("1", "2", "T", 2**32)]
