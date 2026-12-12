"""Tests of the Joern graph querier (cpg2py._joern.graph).

test_load_joern_graph_detects_format_or_takes_it:
    load_joern_graph reads the flatgraph sample by detection, by a
    format name and by a GraphFormat into the same JoernGraph.
test_load_joern_graph_names_its_second_parameter_graph_format:
    The keyword graph_format names the format; the keyword format
    raises TypeError.
test_node_and_edge_absent_raise_not_found:
    node and edge raise NodeNotFoundError and EdgeNotFoundError for an
    absent element.
test_nodes_by_label_yields_label_in_storage_order:
    nodes_by_label yields every node of that label, in storage order,
    and nothing for an absent label.
test_calls_and_methods_list_call_and_method_nodes:
    calls lists the 22 CALL nodes, methods the 16 METHOD nodes.
test_callees_follow_call_edges_to_methods:
    callees of the greet call site is the greet method, and a node
    without outgoing CALL edges has no callee.
test_callers_follow_call_edges_back_to_call_sites:
    callers of the assignment operator are its seven call sites;
    callers of a method no call site invokes is empty.
test_add_call_edge_adds_edge_with_key_zero:
    A new CALL edge gets edge key 0 and makes the pair callee and
    caller of each other.
test_add_call_edge_existing_edge_adds_nothing:
    When a CALL edge between the pair exists, under any edge key,
    add_call_edge returns it and the edge count stays.
test_add_call_edge_wrong_label_raises_value_error:
    A call node not labelled CALL, or a method node not labelled
    METHOD, raises ValueError and adds no edge.
test_save_writes_flatgraph_that_reads_back:
    save writes a flatgraph file that keeps an added CALL edge and
    returns the map of changed node identifiers, empty here.
test_load_joern_graph_reads_with_schema_and_keeps_it:
    The schema argument names the edge property of the file that is
    read, and the JoernGraph holds that schema.
test_joern_graph_without_schema_holds_bundled_schema:
    A JoernGraph created without a schema holds the bundled one.
test_joern_graph_positional_schema_raises_type_error:
    The schema is a keyword argument; a second positional argument
    raises TypeError.
test_save_checks_with_held_schema:
    save checks the storage against the schema the JoernGraph holds:
    a schema without the label FILE raises SchemaError, writes nothing.
test_joern_graph_deep_copy_holds_the_same_graph_and_schema:
    copy.deepcopy of a loaded JoernGraph gives another JoernGraph with
    the same nodes, edges and schema entries.
test_joern_graph_schema_takes_a_pickle_round_trip:
    pickle writes a loaded JoernGraph, and the schema it holds reads
    back from its pickle with the same entries.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable
from pathlib import Path

import pytest

from cpg2py import (
    EdgeNotFoundError,
    GraphFormat,
    JoernEdge,
    JoernGraph,
    JoernNode,
    JoernSchema,
    NodeNotFoundError,
    SchemaError,
    Storage,
    load_joern_graph,
)

GREET_CALL = "30064771083"
GREET_METHOD = "107374182402"
ASSIGNMENT_METHOD = "107374182406"
RUN_METHOD = "107374182405"
GLOBAL_METHOD = "107374182401"
FILE_NODE_LABEL = "FILE"


@pytest.mark.parametrize("fmt", [None, "flatgraph", GraphFormat.FLATGRAPH])
def test_load_joern_graph_detects_format_or_takes_it(
    tiny_fg: Path, fmt: GraphFormat | str | None
) -> None:
    graph = load_joern_graph(str(tiny_fg), fmt)

    assert isinstance(graph, JoernGraph)
    assert graph.storage.node_count() == 193
    assert graph.storage.edge_count() == 910


def test_load_joern_graph_names_its_second_parameter_graph_format(
    tiny_fg: Path,
) -> None:
    loader: Callable[..., JoernGraph] = load_joern_graph

    graph = loader(tiny_fg, graph_format="flatgraph")
    with pytest.raises(TypeError) as excinfo:
        loader(tiny_fg, format="flatgraph")

    assert graph.storage.node_count() == 193
    assert "'format'" in excinfo.value.args[0]


def test_node_and_edge_absent_raise_not_found(tiny: JoernGraph) -> None:
    assert isinstance(tiny.node(GREET_CALL), JoernNode)
    assert isinstance(tiny.edge(GREET_CALL, GREET_METHOD, "CALL"), JoernEdge)
    with pytest.raises(NodeNotFoundError) as no_node:
        tiny.node("0")
    assert no_node.value.node_id == "0"
    with pytest.raises(EdgeNotFoundError) as no_edge:
        tiny.edge(GREET_CALL, GREET_METHOD, "CALL", 1)
    assert no_edge.value.key == 1


def test_nodes_by_label_yields_label_in_storage_order(tiny: JoernGraph) -> None:
    order = list(tiny.storage.nodes())
    expected = [n for n in order if tiny.storage.node_property(n, "label") == "FILE"]

    found = [n.node_id for n in tiny.nodes_by_label(FILE_NODE_LABEL)]

    assert found == expected
    assert found
    assert list(tiny.nodes_by_label("NO_SUCH_LABEL")) == []


def test_calls_and_methods_list_call_and_method_nodes(tiny: JoernGraph) -> None:
    calls = list(tiny.calls())
    methods = list(tiny.methods())

    assert len(calls) == 22
    assert {c.label for c in calls} == {"CALL"}
    assert len(methods) == 16
    assert {m.label for m in methods} == {"METHOD"}


def test_callees_follow_call_edges_to_methods(tiny: JoernGraph) -> None:
    callees = list(tiny.callees(tiny.node(GREET_CALL)))

    assert [m.node_id for m in callees] == [GREET_METHOD]
    assert list(tiny.callees(tiny.node(GREET_METHOD))) == []


def test_callers_follow_call_edges_back_to_call_sites(tiny: JoernGraph) -> None:
    callers = list(tiny.callers(tiny.node(ASSIGNMENT_METHOD)))

    assert len(callers) == 7
    assert {c.method_full_name for c in callers} == {"<operator>.assignment"}
    assert list(tiny.callers(tiny.node(GLOBAL_METHOD))) == []


def test_add_call_edge_adds_edge_with_key_zero(tiny: JoernGraph) -> None:
    call, method = tiny.node(GREET_CALL), tiny.node(RUN_METHOD)
    before = tiny.storage.edge_count()

    edge = tiny.add_call_edge(call, method)

    assert edge.edge_id == (GREET_CALL, RUN_METHOD, "CALL", 0)
    assert tiny.storage.edge_count() == before + 1
    assert RUN_METHOD in [m.node_id for m in tiny.callees(call)]
    assert GREET_CALL in [c.node_id for c in tiny.callers(method)]


def test_add_call_edge_existing_edge_adds_nothing(tiny: JoernGraph) -> None:
    call, method = tiny.node(GREET_CALL), tiny.node(GREET_METHOD)
    before = tiny.storage.edge_count()

    assert tiny.add_call_edge(call, method).edge_id == (
        GREET_CALL,
        GREET_METHOD,
        "CALL",
        0,
    )
    assert tiny.storage.edge_count() == before

    tiny.storage.add_edge(GREET_CALL, GREET_METHOD, "CALL", 1)
    tiny.storage.remove_edge((GREET_CALL, GREET_METHOD, "CALL", 0))
    kept = tiny.storage.edge_count()

    assert tiny.add_call_edge(call, method).edge_key == 1
    assert tiny.storage.edge_count() == kept


@pytest.mark.parametrize(
    ("call", "method"),
    [(GREET_METHOD, GREET_METHOD), (GREET_CALL, GREET_CALL)],
    ids=["call-not-CALL", "method-not-METHOD"],
)
def test_add_call_edge_wrong_label_raises_value_error(
    tiny: JoernGraph, call: str, method: str
) -> None:
    before = tiny.storage.edge_count()

    with pytest.raises(ValueError) as excinfo:
        tiny.add_call_edge(tiny.node(call), tiny.node(method))

    assert "label" in excinfo.value.args[0]
    assert tiny.storage.edge_count() == before


def test_save_writes_flatgraph_that_reads_back(
    tiny: JoernGraph, tmp_path: Path
) -> None:
    tiny.add_call_edge(tiny.node(GREET_CALL), tiny.node(RUN_METHOD))
    out = tmp_path / "cpg.bin"
    edge_count = tiny.storage.edge_count()

    changed = tiny.save(out)
    again = load_joern_graph(out)

    assert changed == {}
    assert tiny.storage.edge_count() == edge_count
    assert again.storage.edge_count() == edge_count
    callees = [m.node_id for m in again.callees(again.node(GREET_CALL))]
    assert sorted(callees) == sorted([GREET_METHOD, RUN_METHOD])


def _schema_without(node_label: str = "", edge_type: str = "") -> JoernSchema:
    """The bundled schema without one node label or one edge type."""
    bundled = JoernSchema.bundled()
    return JoernSchema(
        bundled.version,
        {
            label: bundled.properties(label)
            for label in bundled.node_labels
            if label != node_label
        },
        {
            etype: bundled.edge_property(etype)
            for etype in bundled.edge_types
            if etype != edge_type
        },
        {},
    )


def test_load_joern_graph_reads_with_schema_and_keeps_it(tiny_fg: Path) -> None:
    schema = _schema_without(edge_type="REACHING_DEF")

    graph = load_joern_graph(tiny_fg, schema=schema)

    edge = graph.edge("30064771072", "124554051584", "REACHING_DEF")
    assert list(edge.properties) == ["PROPERTY"]
    assert graph.schema is schema


def test_joern_graph_without_schema_holds_bundled_schema() -> None:
    graph = JoernGraph(Storage())

    assert graph.schema.version == JoernSchema.bundled().version
    assert graph.schema.node_labels == JoernSchema.bundled().node_labels


def test_joern_graph_positional_schema_raises_type_error() -> None:
    with pytest.raises(TypeError) as excinfo:
        JoernGraph(Storage(), JoernSchema.bundled())  # type: ignore[misc]

    assert "positional" in excinfo.value.args[0]


def test_save_checks_with_held_schema(tiny: JoernGraph, tmp_path: Path) -> None:
    schema = _schema_without(node_label=FILE_NODE_LABEL)
    graph = JoernGraph(tiny.storage, schema=schema)
    out = tmp_path / "cpg.bin"

    with pytest.raises(SchemaError) as excinfo:
        graph.save(out)

    unknown = f"unknown node label '{FILE_NODE_LABEL}'"
    assert unknown in excinfo.value.problems[0]
    assert not out.exists()


def test_joern_graph_deep_copy_holds_the_same_graph_and_schema(
    tiny: JoernGraph,
) -> None:
    result = copy.deepcopy(tiny)

    assert result is not tiny
    assert result.schema is not tiny.schema
    assert list(result.storage.nodes()) == list(tiny.storage.nodes())
    assert list(result.storage.edges()) == list(tiny.storage.edges())
    assert result.node(GREET_METHOD).properties == tiny.node(GREET_METHOD).properties
    assert result.schema.node_labels == tiny.schema.node_labels
    assert result.schema.properties("CALL") == tiny.schema.properties("CALL")


def test_joern_graph_schema_takes_a_pickle_round_trip(tiny: JoernGraph) -> None:
    result: JoernSchema = pickle.loads(pickle.dumps(tiny.schema))

    assert result.node_labels == tiny.schema.node_labels
    assert result.properties("CALL") == tiny.schema.properties("CALL")
    assert b"JoernGraph" in pickle.dumps(tiny)
