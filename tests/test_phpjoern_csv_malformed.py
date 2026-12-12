"""Tests of the phpjoern CSV reader (cpg2py._phpjoern_csv) on files
that break the layout of a phpjoern CSV pair, through load_cpg_graph
and load_storage.

test_load_cpg_graph_node_file_breaking_layout_raises_format_error:
    A node file without a header row, without an identifier column,
    with an empty identifier, a short or long row or invalid UTF-8
    raises FormatError naming the node file.
test_load_cpg_graph_edge_file_breaking_layout_raises_format_error:
    An edge file without a header row, without one of the three edge
    columns, with an empty source or target, a short or long row, an
    invalid key:int cell or invalid UTF-8 raises FormatError naming
    the edge file.
test_load_cpg_graph_broken_row_is_named_by_its_line:
    The message names the line of the first broken row.
test_load_cpg_graph_line_without_character_is_no_row:
    A line without any character adds nothing and is no error.
test_load_cpg_graph_format_error_is_value_error:
    The error of a broken file is caught as ValueError.
test_load_storage_phpjoern_csv_broken_pair_raises_format_error:
    load_storage of a folder with a broken pair raises the same
    FormatError.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import FormatError, load_cpg_graph, load_storage

_NODES = "id:int\tname\n1\ta\n2\tb\n"
_EDGES = "start\tend\ttype\n1\t2\tT\n"


def _pair(folder: Path, nodes: str | bytes, edges: str | bytes) -> tuple[Path, Path]:
    paths = folder / "nodes.csv", folder / "rels.csv"
    for path, data in zip(paths, (nodes, edges), strict=True):
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    return paths


@pytest.mark.parametrize(
    ("nodes", "names"),
    [
        pytest.param("", "header", id="no-header-row"),
        pytest.param("name\tflags\nx\ty\n", "id:int", id="no-identifier-column"),
        pytest.param(
            'id:int\n""\n', "line 2: empty node identifier", id="empty-id-int"
        ),
        pytest.param(
            "id\tname\n1\ta\n\tb\n", "line 3: empty node identifier", id="empty-id"
        ),
        pytest.param(
            "id:int\tid\n\t1\n", "line 2: empty node identifier", id="id-int-first"
        ),
        pytest.param("id:int\tname\n1\n", "line 2", id="short-row"),
        pytest.param("id:int\tname\n1\ta\tb\n", "line 2", id="long-row"),
        pytest.param(b"id:int\n\xff\xfe\n", "UTF-8", id="not-utf-8"),
    ],
)
def test_load_cpg_graph_node_file_breaking_layout_raises_format_error(
    tmp_path: Path, nodes: str | bytes, names: str
) -> None:
    node_file, edge_file = _pair(tmp_path, nodes, _EDGES)

    with pytest.raises(FormatError) as excinfo:
        load_cpg_graph(node_file, edge_file)

    assert excinfo.value.path == str(node_file)
    assert names in excinfo.value.message


@pytest.mark.parametrize(
    ("edges", "names"),
    [
        pytest.param("", "header", id="no-header-row"),
        pytest.param("from\tto\tlabel\n1\t1\tT\n", "start", id="no-edge-column"),
        pytest.param("end\ttype\n2\tT\n", "start", id="no-source-column"),
        pytest.param("start\ttype:str\n1\tT\n", "end", id="no-target-column"),
        pytest.param("start:str\tend:str\n1\t2\n", "type", id="no-type-column"),
        pytest.param(
            "start\tend\ttype\n\t2\tT\n", "line 2: empty source", id="empty-start"
        ),
        pytest.param(
            "start\tend\ttype\n1\t\tT\n", "line 2: empty target", id="empty-end"
        ),
        pytest.param(
            "start:str\tend\ttype\n\t2\tT\n",
            "line 2: empty source",
            id="empty-start-str",
        ),
        pytest.param(
            "start\tend:str\ttype\n1\t\tT\n", "line 2: empty target", id="empty-end-str"
        ),
        pytest.param(
            "start\tstart:str\tend\ttype\n\t1\t2\tT\n",
            "line 2: empty source",
            id="start-first",
        ),
        pytest.param("start\tend\ttype\n1\t2\n", "line 2", id="short-row"),
        pytest.param("start\tend\ttype\n1\t2\tT\tx\n", "line 2", id="long-row"),
        pytest.param(
            "start\tend\ttype\tkey:int\n1\t2\tT\tx\n", "line 2", id="refused-key-cell"
        ),
        pytest.param(b"start\tend\ttype\n1\t\xff\tT\n", "UTF-8", id="not-utf-8"),
    ],
)
def test_load_cpg_graph_edge_file_breaking_layout_raises_format_error(
    tmp_path: Path, edges: str | bytes, names: str
) -> None:
    node_file, edge_file = _pair(tmp_path, _NODES, edges)

    with pytest.raises(FormatError) as excinfo:
        load_cpg_graph(node_file, edge_file)

    assert excinfo.value.path == str(edge_file)
    assert names in excinfo.value.message


def test_load_cpg_graph_broken_row_is_named_by_its_line(tmp_path: Path) -> None:
    edges = "start\tend\ttype\n1\t2\tT\n\n2\t1\tT\n1\t2\n2\n"
    pair = _pair(tmp_path, _NODES, edges)

    with pytest.raises(FormatError) as excinfo:
        load_cpg_graph(*pair)

    assert "line 5" in excinfo.value.message


def test_load_cpg_graph_line_without_character_is_no_row(tmp_path: Path) -> None:
    nodes = "id:int\tname\n1\ta\n\n2\tb\n"
    pair = _pair(tmp_path, nodes, "start\tend\ttype\n\n1\t2\tT\n\n")

    storage = load_cpg_graph(*pair).storage

    assert list(storage.nodes()) == ["1", "2"]
    assert list(storage.edges()) == [("1", "2", "T", 0)]


def test_load_cpg_graph_format_error_is_value_error(tmp_path: Path) -> None:
    pair = _pair(tmp_path, "", "")

    with pytest.raises(ValueError) as excinfo:
        load_cpg_graph(*pair)

    assert isinstance(excinfo.value, FormatError)


@pytest.mark.parametrize("fmt", [None, "phpjoern-csv"])
def test_load_storage_phpjoern_csv_broken_pair_raises_format_error(
    tmp_path: Path, fmt: str | None
) -> None:
    _, edge_file = _pair(tmp_path, _NODES, "start\tend\ttype\n1\t2\n")

    with pytest.raises(FormatError) as excinfo:
        load_storage(tmp_path, fmt)

    assert excinfo.value.path == str(edge_file)
