"""Tests of the CpgNode column accessors (cpg2py._cpg.node).

test_cpg_node_id_returns_node_identifier:
    id is the identifier the storage holds for the node.
test_cpg_node_text_accessor_returns_column_value:
    Each text accessor reads its documented column.
test_cpg_node_accessor_prefers_first_listed_column:
    With several columns present the first listed one wins.
test_cpg_node_accessor_absent_column_returns_none:
    An accessor returns None when its columns are absent.
test_cpg_node_int_accessor_converts_decimal_text:
    An integer accessor converts a text of digits to int.
test_cpg_node_int_accessor_non_decimal_text_returns_none:
    Text that is not all digits gives None.
test_cpg_node_flags_splits_value_at_spaces:
    flags splits the column value at single spaces.
test_cpg_node_flags_absent_column_returns_empty_list:
    flags is an empty list when no flag column exists.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgGraph, CpgNode


@pytest.fixture
def make_node(storage: Storage, graph: CpgGraph) -> Any:
    """Return a function that adds node 1 with props and wraps it."""

    def make(props: dict[str, Any]) -> CpgNode:
        storage.add_node("1")
        storage.set_node_properties("1", props)
        return graph.node("1")

    return make


def test_cpg_node_id_returns_node_identifier(make_node: Any) -> None:
    assert make_node({}).id == "1"


@pytest.mark.parametrize(
    "accessor,column",
    [
        ("code", "code"),  # code
        ("label", "labels:label"),  # label, first column
        ("label", "labels"),  # label, second column
        ("class_name", "classname"),  # class name
        ("namespace", "namespace"),  # namespace
        ("name", "name"),  # name
        ("comment", "doccomment"),  # documentation comment
        ("type", "type"),  # node type
    ],
)
def test_cpg_node_text_accessor_returns_column_value(
    make_node: Any, accessor: str, column: str
) -> None:
    node = make_node({column: "value"})

    assert getattr(node, accessor) == "value"


@pytest.mark.parametrize(
    "accessor,props,expected",
    [
        ("label", {"labels:label": "A", "labels": "B"}, "A"),
        ("line_num", {"lineno:int": "1", "lineno": "2"}, 1),
        ("children_num", {"childnum:int": "1", "childnum": "2"}, 1),
        ("func_id", {"funcid:int": "1", "funcid": "2"}, 1),
        ("end_num", {"endlineno:int": "1", "endlineno": "2"}, 1),
        (
            "flags",
            {"flags:string_array": "A", "flags:string[]": "B", "flags": "C"},
            ["A"],
        ),
        ("flags", {"flags:string[]": "B", "flags": "C"}, ["B"]),
    ],
)
def test_cpg_node_accessor_prefers_first_listed_column(
    make_node: Any, accessor: str, props: dict[str, Any], expected: Any
) -> None:
    assert getattr(make_node(props), accessor) == expected


@pytest.mark.parametrize(
    "accessor",
    [
        "code",
        "label",
        "line_num",
        "children_num",
        "func_id",
        "class_name",
        "namespace",
        "name",
        "end_num",
        "comment",
        "type",
    ],
)
def test_cpg_node_accessor_absent_column_returns_none(
    make_node: Any, accessor: str
) -> None:
    assert getattr(make_node({}), accessor) is None


@pytest.mark.parametrize(
    "accessor,column,text,expected",
    [
        ("line_num", "lineno:int", "42", 42),  # first column
        ("line_num", "lineno", "42", 42),  # second column
        ("line_num", "lineno", "0", 0),  # lower boundary
        ("children_num", "childnum:int", "5", 5),  # first column
        ("children_num", "childnum", "5", 5),  # second column
        ("func_id", "funcid:int", "10", 10),  # first column
        ("func_id", "funcid", "10", 10),  # second column
        ("end_num", "endlineno:int", "50", 50),  # first column
        ("end_num", "endlineno", "50", 50),  # second column
    ],
)
def test_cpg_node_int_accessor_converts_decimal_text(
    make_node: Any, accessor: str, column: str, text: str, expected: int
) -> None:
    assert getattr(make_node({column: text}), accessor) == expected


@pytest.mark.parametrize(
    "accessor,column",
    [
        ("line_num", "lineno"),
        ("children_num", "childnum"),
        ("func_id", "funcid"),
        ("end_num", "endlineno"),
    ],
)
@pytest.mark.parametrize(
    "text",
    [
        "invalid",  # letters
        "",  # empty cell
        "-1",  # sign is not a digit
        "1.5",  # decimal point is not a digit
    ],
)
def test_cpg_node_int_accessor_non_decimal_text_returns_none(
    make_node: Any, accessor: str, column: str, text: str
) -> None:
    assert getattr(make_node({column: text}), accessor) is None


@pytest.mark.parametrize(
    "column,text,expected",
    [
        ("flags", "FLAG1 FLAG2 FLAG3", ["FLAG1", "FLAG2", "FLAG3"]),
        ("flags", "ONLY", ["ONLY"]),  # one flag
        ("flags", "", [""]),  # empty cell
        ("flags:string_array", "A B", ["A", "B"]),  # first column
        ("flags:string[]", "A B", ["A", "B"]),  # second column
    ],
)
def test_cpg_node_flags_splits_value_at_spaces(
    make_node: Any, column: str, text: str, expected: list[str]
) -> None:
    assert make_node({column: text}).flags == expected


def test_cpg_node_flags_absent_column_returns_empty_list(
    make_node: Any,
) -> None:
    assert make_node({}).flags == []
