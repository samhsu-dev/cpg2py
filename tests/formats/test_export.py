"""Tests of the rules the readers of the export formats share
(cpg2py._formats._export); test_export_node_table.py holds those of
NodeTable.

test_malformed_raises_block_error_as_format_error:
    A missing key, a value of the wrong type, a bad value and a
    missing attribute become a FormatError naming the path and the
    element, with the error as its cause.
test_malformed_names_index_of_item_being_read:
    After the block sets index, the message names element and index.
test_malformed_keeps_format_error_and_other_errors:
    A FormatError and an error of another type leave the block as
    they are.
test_file_edges_records_edges_and_incoming_order:
    add_edge, add_in_edges and freeze give the edges with their
    properties and the stated incoming order.
test_file_edges_unknown_node_raises_format_error:
    An edge or an incoming group that names no node raises FormatError
    naming the file and that node.
test_file_edges_freeze_unmatched_incoming_edge_raises_format_error:
    An incoming group naming an edge its target lacks raises
    FormatError at freeze.
test_edge_property_name_is_schema_name_or_property:
    The schema name of the edge property, or PROPERTY for an edge type
    without one and for an edge type the schema lacks.
test_single_edge_property_keeps_at_most_one_value:
    No value gives no property, one value the property under the edge
    property name, two values ValueError.
test_decoders_decode_text_by_type_name:
    string, int and boolean text decode to their values.
test_decoders_reject_text_of_another_type:
    Text that is no integer or neither true nor false raises
    ValueError.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import FormatError
from cpg2py._abc import Storage
from cpg2py._abc.base import GraphBuilder
from cpg2py._formats._export import (
    DECODERS,
    FileEdges,
    Malformed,
    edge_property_name,
    single_edge_property,
)
from cpg2py._formats.schema import JoernSchema


def _edges() -> FileEdges:
    builder = GraphBuilder()
    for nid in ("1", "2", "3"):
        builder.add_node(nid, {})
    return FileEdges(builder, "g.bin")


# Malformed


@pytest.mark.parametrize(
    "error",
    [
        KeyError("id"),  # missing key
        TypeError("not a list"),  # value of the wrong type
        ValueError("bad digit"),  # value that does not parse
        AttributeError("items"),  # value without the attribute read
    ],
    ids=["key", "type", "value", "attribute"],
)
def test_malformed_raises_block_error_as_format_error(error: Exception) -> None:
    with pytest.raises(FormatError) as excinfo, Malformed("g.json", "vertex"):
        raise error

    assert excinfo.value.path == "g.json"
    assert excinfo.value.message == f"malformed vertex: {error!r}"
    assert excinfo.value.__cause__ is error


def test_malformed_names_index_of_item_being_read() -> None:
    with pytest.raises(FormatError) as excinfo, Malformed("g.json", "edge") as reading:
        reading.index = 0
        reading.index = 4
        raise KeyError("inV")

    assert excinfo.value.message == "malformed edge 4: KeyError('inV')"


@pytest.mark.parametrize(
    "error",
    [
        FormatError("other.json", "kept"),  # already a FormatError
        OSError("unreadable"),  # no error of a malformed element
    ],
    ids=["format-error", "os-error"],
)
def test_malformed_keeps_format_error_and_other_errors(error: Exception) -> None:
    with pytest.raises(type(error)) as excinfo, Malformed("g.json", "vertex"):
        raise error

    assert excinfo.value is error


# FileEdges


def test_file_edges_records_edges_and_incoming_order() -> None:
    edges = _edges()
    edges.add_edge("1", "3", "A", {"w": 1})
    edges.add_edge("2", "3", "B", {})
    edges.add_in_edges([("3", "B", ["2"]), ("3", "A", ["1"])])

    storage = Storage(edges.freeze())

    assert list(storage.edges()) == [("1", "3", "A", 0), ("2", "3", "B", 0)]
    assert storage.edge_properties(("1", "3", "A", 0)) == {"w": 1}
    assert list(storage.in_edges("3")) == [("2", "3", "B", 0), ("1", "3", "A", 0)]


@pytest.mark.parametrize(
    ("src", "dst", "message"),
    [
        ("9", "2", "A edge 9 -> 2: no node '9'"),  # unknown source
        ("1", "9", "A edge 1 -> 9: no node '9'"),  # unknown target
    ],
    ids=["source", "target"],
)
def test_file_edges_unknown_node_raises_format_error(
    src: str, dst: str, message: str
) -> None:
    edges = _edges()

    with pytest.raises(FormatError) as excinfo:
        edges.add_edge(src, dst, "A", {})
    with pytest.raises(FormatError) as incoming:
        edges.add_in_edges([(dst, "A", [src])])

    assert excinfo.value.path == "g.bin"
    assert excinfo.value.message == message
    assert incoming.value.path == "g.bin"
    assert incoming.value.message == f"incoming A edge 9 -> {dst}: no node"


def test_file_edges_freeze_unmatched_incoming_edge_raises_format_error() -> None:
    edges = _edges()
    edges.add_edge("1", "3", "A", {})
    edges.add_in_edges([("3", "A", ["1", "1"])])

    with pytest.raises(FormatError) as excinfo:
        edges.freeze()

    assert excinfo.value.path == "g.bin"
    assert isinstance(excinfo.value.__cause__, ValueError)
    assert excinfo.value.message == str(excinfo.value.__cause__)


# Edge property rules


@pytest.mark.parametrize(
    ("etype", "expected"),
    [
        ("REACHING_DEF", "VARIABLE"),  # the schema names the property
        ("AST", "PROPERTY"),  # an edge type without an edge property
        ("X_OWN", "PROPERTY"),  # an edge type the schema lacks
    ],
)
def test_edge_property_name_is_schema_name_or_property(
    schema: JoernSchema, etype: str, expected: str
) -> None:
    assert edge_property_name(schema, etype) == expected


def test_single_edge_property_keeps_at_most_one_value(schema: JoernSchema) -> None:
    none = single_edge_property(schema, "REACHING_DEF", [])
    one = single_edge_property(schema, "REACHING_DEF", [""])
    with pytest.raises(ValueError) as excinfo:
        single_edge_property(schema, "REACHING_DEF", ["a", "b"])

    assert none == {}
    assert one == {"VARIABLE": ""}
    assert excinfo.value.args[0] == "REACHING_DEF edge holds 2 edge properties"


# Value decoders


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("string", "12", "12"),  # text stays text
        ("int", "-12", -12),  # a signed integer
        ("boolean", "true", True),
        ("boolean", "false", False),
    ],
)
def test_decoders_decode_text_by_type_name(name: str, text: str, expected: Any) -> None:
    found = DECODERS[name](text)

    assert found == expected
    assert type(found) is type(expected)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("int", "-٣"),  # non-ASCII digit after a sign
        ("int", "1.5"),  # no integer
        ("boolean", "True"),  # capitalized
        ("boolean", ""),  # empty
    ],
)
def test_decoders_reject_text_of_another_type(name: str, text: str) -> None:
    with pytest.raises(ValueError) as excinfo:
        DECODERS[name](text)

    assert repr(text) in excinfo.value.args[0]
