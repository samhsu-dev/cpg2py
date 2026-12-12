"""Tests of the CpgEdge column accessors (cpg2py._cpg.edge).

test_cpg_edge_end_point_reads_column_as_int:
    start and end convert their columns of digits to int.
test_cpg_edge_end_point_prefers_first_listed_column:
    The plain column wins over the suffixed column.
test_cpg_edge_end_point_without_number_falls_back_to_node_id:
    A missing or non-digit column gives the endpoint node id.
test_cpg_edge_end_point_non_numeric_node_id_returns_none:
    When str.isdecimal rejects both the column and the node id, a
    superscript digit included, start and end are None.
test_cpg_edge_type_reads_first_present_column:
    type reads "type", else "type:TYPE", else None.
test_cpg_edge_variable_returns_column_value:
    variable reads the "var" column, or None when absent.
test_cpg_edge_accessor_removed_edge_raises_edge_not_found:
    Each accessor raises EdgeNotFoundError once the edge is removed.
test_cpg_edge_end_point_converts_decimal_text_of_4301_digits:
    Disabled reproduction: start and end convert a column text of
    4301 digits to int.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import EdgeNotFoundError
from cpg2py._abc import Storage
from cpg2py._cpg import CpgEdge, CpgGraph


@pytest.fixture
def make_edge(storage_with_single_edge: Storage) -> Any:
    """Return a function that sets props of edge (1, 2, T)."""

    def make(props: dict[str, Any]) -> CpgEdge:
        storage_with_single_edge.set_edge_properties(("1", "2", "T"), props)
        return CpgGraph(storage_with_single_edge).edge("1", "2", "T")

    return make


@pytest.mark.parametrize(
    "accessor,column,expected",
    [
        ("start", "start", 7),  # first column
        ("start", "start:START_ID", 7),  # second column
        ("start", "start", 0),  # lower boundary
        ("end", "end", 7),  # first column
        ("end", "end:END_ID", 7),  # second column
        ("end", "end", 0),  # lower boundary
    ],
)
def test_cpg_edge_end_point_reads_column_as_int(
    make_edge: Any, accessor: str, column: str, expected: int
) -> None:
    edge = make_edge({column: str(expected)})

    assert getattr(edge, accessor) == expected


@pytest.mark.parametrize(
    "accessor,props",
    [
        ("start", {"start": "7", "start:START_ID": "8"}),
        ("end", {"end": "7", "end:END_ID": "8"}),
    ],
)
def test_cpg_edge_end_point_prefers_first_listed_column(
    make_edge: Any, accessor: str, props: dict[str, str]
) -> None:
    assert getattr(make_edge(props), accessor) == 7


@pytest.mark.parametrize(
    "accessor,column,expected",
    [
        ("start", None, 1),  # column absent
        ("start", "abc", 1),  # letters
        ("start", "-3", 1),  # sign is not a digit
        ("start", "²", 1),  # superscript two: a digit int() rejects
        ("end", None, 2),  # column absent
        ("end", "abc", 2),  # letters
        ("end", "-3", 2),  # sign is not a digit
        ("end", "²", 2),  # superscript two: a digit int() rejects
    ],
)
def test_cpg_edge_end_point_without_number_falls_back_to_node_id(
    make_edge: Any, accessor: str, column: str | None, expected: int
) -> None:
    edge = make_edge({} if column is None else {accessor: column})

    assert getattr(edge, accessor) == expected


@pytest.mark.parametrize(
    "accessor,node_ids",
    [
        ("start", ("a", "2")),  # source id is letters
        ("end", ("1", "b")),  # target id is letters
        ("start", ("-1", "2")),  # sign is not a digit
        ("end", ("1", "")),  # empty target id
        ("start", ("²", "2")),  # superscript two: a digit int() rejects
        ("end", ("1", "²")),  # superscript two: a digit int() rejects
    ],
)
def test_cpg_edge_end_point_non_numeric_node_id_returns_none(
    storage: Storage, accessor: str, node_ids: tuple[str, str]
) -> None:
    for nid in node_ids:
        storage.add_node(nid)
    storage.add_edge(node_ids[0], node_ids[1], "T")
    edge = CpgGraph(storage).edge(node_ids[0], node_ids[1], "T")

    assert getattr(edge, accessor) is None


@pytest.mark.parametrize(
    "props,expected",
    [
        ({"type": "PARENT_OF"}, "PARENT_OF"),  # first column
        ({"type:TYPE": "PARENT_OF"}, "PARENT_OF"),  # second column
        ({"type": "A", "type:TYPE": "B"}, "A"),  # both: first wins
        ({}, None),  # absent
    ],
)
def test_cpg_edge_type_reads_first_present_column(
    make_edge: Any, props: dict[str, str], expected: str | None
) -> None:
    assert make_edge(props).type == expected


@pytest.mark.parametrize(
    "props,expected",
    [
        ({"var": "x"}, "x"),  # present
        ({}, None),  # absent
    ],
)
def test_cpg_edge_variable_returns_column_value(
    make_edge: Any, props: dict[str, str], expected: str | None
) -> None:
    assert make_edge(props).variable == expected


@pytest.mark.parametrize("accessor", ["start", "end", "type", "variable"])
def test_cpg_edge_accessor_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage, make_edge: Any, accessor: str
) -> None:
    edge = make_edge({})
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        getattr(edge, accessor)

    error = excinfo.value
    assert (error.source, error.target, error.edge_type) == ("1", "2", "T")


@pytest.mark.xfail(
    strict=True,
    reason="start and end raise the ValueError of Python's limit of 4300 "
    "digits on the conversion of decimal text",
)
@pytest.mark.parametrize("accessor", ["start", "end"])
def test_cpg_edge_end_point_converts_decimal_text_of_4301_digits(
    make_edge: Any, accessor: str
) -> None:
    edge = make_edge({accessor: "1" + "0" * 4300})

    assert getattr(edge, accessor) == 10**4300
