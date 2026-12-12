"""Tests of the edge key column of the phpjoern CSV reader
(cpg2py._phpjoern_csv), through load_cpg_graph.

test_load_cpg_graph_key_column_sets_edge_key:
    A key:int cell sets the edge key and is no property; empty is 0.
test_load_cpg_graph_key_column_keeps_large_keys:
    A key:int cell of 2**32 and one of more digits than the digit
    limit of Python are read.
test_load_cpg_graph_key_column_not_decimal_digits_raises_value_error:
    A non-empty key:int cell with a sign, a space, a point or a
    letter raises ValueError.
test_load_cpg_graph_key_column_repeated_key_overwrites_properties:
    A second row with the same nonzero key adds no edge and its cells
    replace the properties.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import load_cpg_graph

_HEADER = "start\tend\ttype\tkey:int"


def _write_pair(tmp_path: Path, nodes: str, edges: str) -> tuple[Path, Path]:
    node_csv, edge_csv = tmp_path / "nodes.csv", tmp_path / "edges.csv"
    node_csv.write_text(nodes, encoding="utf-8")
    edge_csv.write_text(edges, encoding="utf-8")
    return node_csv, edge_csv


def test_load_cpg_graph_key_column_sets_edge_key(tmp_path: Path) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        f"{_HEADER}\n1\t2\tR\t0\n1\t2\tR\t3\n1\t2\tS\t\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert sorted(storage.edges()) == [
        ("1", "2", "R", 0),
        ("1", "2", "R", 3),
        ("1", "2", "S", 0),
    ]
    assert storage.edge_properties(("1", "2", "R", 3)) == {
        "start": "1",
        "end": "2",
        "type": "R",
    }


@pytest.mark.parametrize(
    "digits",
    [
        pytest.param("4294967296", id="first-above-32-bits"),
        pytest.param("7" * 4301, id="above-digit-limit"),
    ],
)
def test_load_cpg_graph_key_column_keeps_large_keys(
    tmp_path: Path, digits: str
) -> None:
    pair = _write_pair(tmp_path, "id:int\n1\n2\n", f"{_HEADER}\n1\t2\tR\t{digits}\n")

    storage = load_cpg_graph(*pair).storage

    (edge,) = storage.edges()
    assert edge[3] % 10**6 == int(digits[-6:])
    assert edge[3] // 10 ** (len(digits) - 1) == int(digits[0])


@pytest.mark.parametrize(
    "cell",
    [
        pytest.param("٣", id="arabic-indic"),
        pytest.param("x", id="letter"),
        pytest.param("-1", id="minus"),
        pytest.param("+1", id="plus"),
        pytest.param(" 1", id="space"),
        pytest.param("1.0", id="point"),
        pytest.param("1_0", id="underscore"),
    ],
)
def test_load_cpg_graph_key_column_not_decimal_digits_raises_value_error(
    tmp_path: Path, cell: str
) -> None:
    pair = _write_pair(tmp_path, "id:int\n1\n", f"{_HEADER}\n1\t1\tR\t{cell}\n")

    with pytest.raises(ValueError) as excinfo:
        load_cpg_graph(*pair)

    assert "non-negative integer" in str(excinfo.value)


def test_load_cpg_graph_key_column_repeated_key_overwrites_properties(
    tmp_path: Path,
) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        f"{_HEADER}\tvar\n1\t2\tR\t2\ta\n1\t2\tR\t2\tb\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert list(storage.edges()) == [("1", "2", "R", 2)]
    assert storage.edge_property(("1", "2", "R", 2), "var") == "b"
