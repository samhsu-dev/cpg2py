"""Tests of the exception classes (cpg2py._exceptions).

test_exceptions_subclass_inherits_from_cpg_error:
    Each concrete exception derives from CpgError.
test_exceptions_cpg_error_derives_from_exception:
    CpgError derives from Exception.
test_exceptions_concrete_error_is_caught_as_cpg_error:
    An except CpgError clause catches the NodeNotFoundError a storage
    raises for an absent node.
test_exceptions_node_not_found_message_names_node:
    The message names the node and node_id is set.
test_exceptions_edge_not_found_message_names_edge:
    The message names the edge parts, edge key included, and they are
    set.
test_exceptions_edge_not_found_takes_edge_identifier_by_position:
    The four components of an edge identifier are the first four
    positional arguments.
test_exceptions_edge_not_found_names_a_key_above_the_digit_limit:
    A key of more digits than Python writes as decimal text is kept
    and named by its type in the message.
test_exceptions_edge_not_found_writes_a_key_as_format_does:
    A text key stands in the message without quotes and an IntEnum
    key as its number.
test_exceptions_top_file_not_found_message_names_node:
    The message names the node and node_id is set.
test_exceptions_not_found_error_takes_no_message:
    A message argument, by position or by keyword, raises TypeError
    for each of the three not-found errors.
test_exceptions_format_error_names_path_and_message:
    FormatError keeps the path and message and names both.
test_exceptions_format_error_is_value_error:
    FormatError derives from ValueError; the other concrete
    exceptions do not.
test_exceptions_schema_error_lists_problems:
    SchemaError keeps the problem list and its message names each one.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import IntEnum
from typing import Any

import pytest

from cpg2py import (
    CpgError,
    EdgeNotFoundError,
    NodeNotFoundError,
    Storage,
    TopFileNotFoundError,
)
from cpg2py._exceptions import FormatError, SchemaError


@pytest.mark.parametrize(
    "error_type",
    [
        NodeNotFoundError,  # node lookup failure
        EdgeNotFoundError,  # edge lookup failure
        TopFileNotFoundError,  # file search failure
        FormatError,  # graph file layout failure
        SchemaError,  # Joern schema check failure
    ],
)
def test_exceptions_subclass_inherits_from_cpg_error(
    error_type: type[Exception],
) -> None:
    assert issubclass(error_type, CpgError)


def test_exceptions_cpg_error_derives_from_exception() -> None:
    assert issubclass(CpgError, Exception)


def test_exceptions_format_error_is_value_error() -> None:
    others = (NodeNotFoundError, EdgeNotFoundError, TopFileNotFoundError, SchemaError)

    assert issubclass(FormatError, ValueError)
    assert [issubclass(error, ValueError) for error in others] == [False] * 4


def test_exceptions_concrete_error_is_caught_as_cpg_error() -> None:
    caught = None

    try:
        Storage().node_properties("n1")
    except CpgError as error:
        caught = error

    assert type(caught) is NodeNotFoundError


@pytest.mark.parametrize(
    "node_id",
    [
        "node1",  # ordinary identifier
        "",  # empty identifier
    ],
)
def test_exceptions_node_not_found_message_names_node(node_id: str) -> None:
    error = NodeNotFoundError(node_id)

    assert str(error) == f"Node with id '{node_id}' not found in graph"
    assert error.node_id == node_id


@pytest.mark.parametrize(
    "key",
    [
        0,  # default edge key
        2,  # key of a parallel edge
    ],
)
def test_exceptions_edge_not_found_message_names_edge(key: int) -> None:
    error = EdgeNotFoundError("node1", "node2", "TYPE", key=key)

    assert str(error) == (
        f"Edge from 'node1' to 'node2' with type 'TYPE' and key {key}"
        " not found in graph"
    )
    assert (error.source, error.target, error.edge_type, error.key) == (
        "node1",
        "node2",
        "TYPE",
        key,
    )


def test_exceptions_edge_not_found_takes_edge_identifier_by_position() -> None:
    error = EdgeNotFoundError(*("node1", "node2", "TYPE", 2))

    assert (error.source, error.target, error.edge_type, error.key) == (
        "node1",
        "node2",
        "TYPE",
        2,
    )
    assert "key 2" in str(error)


def test_exceptions_edge_not_found_names_a_key_above_the_digit_limit() -> None:
    error = EdgeNotFoundError("node1", "node2", "TYPE", 10**4300)

    assert str(error) == (
        "Edge from 'node1' to 'node2' with type 'TYPE' and key"
        " a int too long to write not found in graph"
    )
    assert error.key == 10**4300


class _Slot(IntEnum):
    FOURTH = 4


@pytest.mark.parametrize(
    ("key", "text"),
    [
        pytest.param("x", "key x not", id="text"),
        pytest.param(_Slot.FOURTH, "key 4 not", id="int-enum"),
    ],
)
def test_exceptions_edge_not_found_writes_a_key_as_format_does(
    key: Any, text: str
) -> None:
    error = EdgeNotFoundError("node1", "node2", "TYPE", key)

    assert text in str(error)
    assert error.key is key


def test_exceptions_top_file_not_found_message_names_node() -> None:
    error = TopFileNotFoundError("node1")

    assert str(error) == "Cannot find top file node from node 'node1'"
    assert error.node_id == "node1"


@pytest.mark.parametrize(
    ("error_type", "arguments"),
    [
        (NodeNotFoundError, ("node1",)),  # one identifier
        (EdgeNotFoundError, ("node1", "node2", "TYPE", 0)),  # four components
        (TopFileNotFoundError, ("node1",)),  # one identifier
    ],
)
def test_exceptions_not_found_error_takes_no_message(
    error_type: Callable[..., CpgError], arguments: tuple[Any, ...]
) -> None:
    with pytest.raises(TypeError) as by_position:
        error_type(*arguments, "Custom message")
    with pytest.raises(TypeError) as by_keyword:
        error_type(*arguments, message="Custom message")

    assert "positional argument" in by_position.value.args[0]
    assert "'message'" in by_keyword.value.args[0]


def test_exceptions_format_error_names_path_and_message() -> None:
    error = FormatError("out/cpg.bin", "bad magic bytes")

    assert (error.path, error.message) == ("out/cpg.bin", "bad magic bytes")
    assert str(error) == "out/cpg.bin: bad magic bytes"


def test_exceptions_schema_error_lists_problems() -> None:
    error = SchemaError(["node 1: no label", "edge (1, 2, X, 0): unknown"])

    assert error.problems == ["node 1: no label", "edge (1, 2, X, 0): unknown"]
    assert "node 1: no label" in str(error)
    assert "edge (1, 2, X, 0): unknown" in str(error)
