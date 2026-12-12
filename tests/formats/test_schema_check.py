"""Tests of the schema check of a storage (cpg2py._formats.schema).

test_schema_check_joern_storage_passes:
    The storage read from the flatgraph sample passes the check.
test_schema_check_problem_names_element:
    Each rule of the schema check reports the node or edge breaking it,
    including an int outside 32 bits and an edge property value that
    is not a string.
test_schema_check_reference_naming_no_node_is_problem:
    A reference property value must name a node of the storage.
test_schema_check_valid_values_pass:
    Values of every schema type and quantity pass, ints at both ends of
    the 32-bit range included.
test_schema_check_stops_at_limit:
    At most limit problems are collected.
test_schema_check_default_limit_collects_at_most_20_problems:
    Without a limit, 19, 20 and 21 problems give 19, 20 and 20.
test_schema_check_limit_keeps_first_problems_nodes_before_edges:
    A limit keeps the first problems, those of the nodes in storage
    order before those of the edges.
test_schema_check_unhashable_label_or_long_int_raises_schema_error:
    A label that is a list or a dictionary, or an int value of 4301
    digits, alone or in a list, raises SchemaError naming the node.
test_schema_check_edge_key_of_4301_digits_raises_schema_error:
    Each edge rule reports an edge whose edge key has 4301 digits by
    its source, target and edge type.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import SchemaError
from cpg2py._formats import flatgraph
from cpg2py._formats.schema import JoernSchema


def test_schema_check_joern_storage_passes(tiny_fg: Path, schema: JoernSchema) -> None:
    schema.check(Storage(flatgraph.read(tiny_fg, schema)))


def _storage() -> Storage:
    """Two CALL nodes, a METHOD node and a CALL edge between them."""
    storage = Storage()
    for nid, label in (("c1", "CALL"), ("c2", "CALL"), ("m1", "METHOD")):
        storage.add_node(nid)
        storage.set_node_property(nid, "label", label)
    storage.add_edge("c1", "m1", "CALL")
    return storage


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (lambda s: s.set_node_property("c1", "label", "CALLER"), ["c1", "CALLER"]),
        (lambda s: s.add_node("bare"), ["bare", "label"]),
        (lambda s: s.set_node_property("c1", "CODE", 3), ["c1", "CODE", "string"]),
        (lambda s: s.set_node_property("c1", "ORDER", "1"), ["c1", "ORDER", "int"]),
        (lambda s: s.set_node_property("c1", "ORDER", True), ["c1", "ORDER", "int"]),
        (lambda s: s.set_node_property("m1", "IS_EXTERNAL", 1), ["m1", "IS_EXTERNAL"]),
        (
            lambda s: s.set_node_property("c1", "IS_EXTERNAL", False),
            ["c1", "IS_EXTERNAL", "CALL"],
        ),
        (
            lambda s: s.set_node_property("c1", "POSSIBLE_TYPES", "int"),
            ["c1", "POSSIBLE_TYPES", "list"],
        ),
        (
            lambda s: s.set_node_property("c1", "POSSIBLE_TYPES", ["int", 2]),
            ["c1", "POSSIBLE_TYPES", "string"],
        ),
        (lambda s: s.set_node_property("c1", "NAME", ["a"]), ["c1", "NAME", "string"]),
        (lambda s: s.add_edge("c1", "c2", "CALLS"), ["c1", "c2", "CALLS"]),
        (
            lambda s: s.set_edge_property(("c1", "m1", "CALL"), "VARIABLE", "x"),
            ["c1", "m1", "VARIABLE"],
        ),
        (lambda s: s.set_node_property("c1", "ORDER", 2**31), ["c1", "ORDER", "32"]),
        (lambda s: s.set_node_property("c1", "ORDER", -(2**31) - 1), ["ORDER", "32"]),
        (
            lambda s: (
                s.add_edge("c1", "c2", "REACHING_DEF"),
                s.set_edge_property(("c1", "c2", "REACHING_DEF"), "VARIABLE", 3),
            ),
            ["c1", "c2", "VARIABLE", "string"],
        ),
    ],
)
def test_schema_check_problem_names_element(
    schema: JoernSchema, change: Any, words: list[str]
) -> None:
    storage = _storage()
    change(storage)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert len(excinfo.value.problems) == 1
    for word in words:
        assert word in excinfo.value.problems[0]


def test_schema_check_reference_naming_no_node_is_problem(
    schema: JoernSchema,
) -> None:
    storage = _storage()
    storage.add_node("t")
    storage.set_node_properties("t", {"label": "TAG_NODE_PAIR", "node": "nowhere"})

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert "nowhere" in excinfo.value.problems[0]


def test_schema_check_valid_values_pass(schema: JoernSchema) -> None:
    storage = _storage()
    storage.set_node_properties(
        "c1",
        {"NAME": "f", "ORDER": 2**31 - 1, "POSSIBLE_TYPES": ["int"], "LINE_NUMBER": 3},
    )
    storage.set_node_property("c2", "ORDER", -(2**31))
    storage.set_node_property("m1", "IS_EXTERNAL", True)
    storage.add_node("t")
    storage.set_node_properties(
        "t", {"label": "TAG_NODE_PAIR", "node": "m1", "tag": "c2"}
    )
    storage.add_edge("c1", "c2", "REACHING_DEF")
    storage.set_edge_property(("c1", "c2", "REACHING_DEF"), "VARIABLE", "x")

    schema.check(storage)


def test_schema_check_stops_at_limit(schema: JoernSchema) -> None:
    storage = Storage()
    for i in range(5):
        storage.add_node(str(i))

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage, limit=3)

    assert len(excinfo.value.problems) == 3


@pytest.mark.parametrize(
    ("unlabelled", "collected"),
    [
        (19, 19),  # one below the default limit
        (20, 20),  # the default limit
        (21, 20),  # one above the default limit
    ],
)
def test_schema_check_default_limit_collects_at_most_20_problems(
    schema: JoernSchema, unlabelled: int, collected: int
) -> None:
    storage = Storage()
    for i in range(unlabelled):
        storage.add_node(str(i))

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert len(excinfo.value.problems) == collected


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_schema_check_limit_keeps_first_problems_nodes_before_edges(
    schema: JoernSchema, limit: int
) -> None:
    storage = _storage()
    storage.add_node("bare")
    storage.set_node_property("c2", "ORDER", "1")
    storage.add_edge("c1", "c2", "CALLS")
    in_order = ["c2", "bare", "CALLS"]

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage, limit=limit)

    problems = excinfo.value.problems
    assert len(problems) == limit
    for problem, word in zip(problems, in_order, strict=False):
        assert word in problem


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("label", []),
        ("label", {}),
        ("ORDER", 10**4300),
        ("DYNAMIC_TYPE_HINT_FULL_NAME", [10**4300]),
    ],
    ids=["list-label", "dict-label", "int-of-4301-digits", "list-of-such-an-int"],
)
def test_schema_check_unhashable_label_or_long_int_raises_schema_error(
    schema: JoernSchema, key: str, value: Any
) -> None:
    storage = _storage()
    storage.set_node_property("c1", key, value)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    assert "c1" in excinfo.value.problems[0]


@pytest.mark.parametrize(
    ("edge_type", "properties", "word"),
    [
        # an edge type the schema lacks
        ("CALLS", {}, "unknown edge type"),
        # an edge property that is not the one of the edge type
        ("CALL", {"VARIABLE": "x"}, "VARIABLE"),
        # an edge property value that is not a string
        ("REACHING_DEF", {"VARIABLE": 3}, "must be string"),
    ],
)
def test_schema_check_edge_key_of_4301_digits_raises_schema_error(
    schema: JoernSchema, edge_type: str, properties: dict[str, Any], word: str
) -> None:
    storage = _storage()
    eid = storage.add_edge("c1", "c2", edge_type, 10**4300)
    storage.set_edge_properties(eid, properties)

    with pytest.raises(SchemaError) as excinfo:
        schema.check(storage)

    (problem,) = excinfo.value.problems
    assert problem.startswith(f"edge ('c1', 'c2', '{edge_type}', <int too long")
    assert word in problem
