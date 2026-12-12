"""Tests of the names the subclassable classes keep for themselves
(cpg2py._abc.storage, cpg2py._abc.node, cpg2py._abc.edge,
cpg2py._abc.graph and the classes of cpg2py._cpg and cpg2py._joern
built on them).

test_state_names_are_those_the_documents_list:
    An object of each class holds exactly the attributes that the
    design document of the class and docs/llms/extending.md name as
    taken, so a new attribute needs a change of those sentences.
test_method_names_are_those_the_documents_list:
    The names with one leading underscore that the classes of the
    package define for each class are exactly the methods those
    documents name, so a new such method needs a change of those
    sentences.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import JoernGraph
from cpg2py._abc import EdgeQuerier, GraphQuerier, NodeQuerier, Storage
from cpg2py._cpg import CpgEdge, CpgGraph, CpgNode
from cpg2py._joern import JoernEdge, JoernNode

_STORAGE_STATE = {
    "_base",
    "_type_index",
    "_node_delta",
    "_edge_delta",
    "_added_nodes",
    "_removed_nodes",
    "_added_edges",
    "_removed_edges",
    "_added_out",
    "_added_in",
    "_changes",
}
_NODE_STATE = {"_storage", "_node_id"}
_EDGE_STATE = {"_storage", "_edge_id"}
_STORAGE_METHODS = {
    "_base_node",
    "_base_edge",
    "_base_edge_id",
    "_base_source",
    "_check",
    "_nodes",
    "_edges",
    "_out_edges",
    "_in_edges",
    "_free_key",
    "_remove_added_edge",
    "_remove_base_node",
}
_GRAPH_METHODS = {"_check_storage", "_successors", "_predecessors"}
_NODE_METHODS = {"_reads"}
# The name the abc module of the standard library adds to a class.
_ABC_NAME = "_abc_impl"


def _storage() -> Storage:
    storage = Storage()
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "T")
    return storage


@pytest.mark.parametrize(
    ("made", "names"),
    [
        pytest.param(lambda s, g: s, _STORAGE_STATE, id="Storage"),
        pytest.param(lambda s, g: g(s), {"_storage"}, id="GraphQuerier"),
        pytest.param(lambda s, g: NodeQuerier(s, "1"), _NODE_STATE, id="NodeQuerier"),
        pytest.param(
            lambda s, g: EdgeQuerier(s, "1", "2", "T"), _EDGE_STATE, id="EdgeQuerier"
        ),
        pytest.param(lambda s, g: CpgGraph(s), {"_storage"}, id="CpgGraph"),
        pytest.param(lambda s, g: CpgGraph(s).node("1"), _NODE_STATE, id="CpgNode"),
        pytest.param(
            lambda s, g: CpgGraph(s).edge("1", "2", "T"), _EDGE_STATE, id="CpgEdge"
        ),
        pytest.param(
            lambda s, g: JoernGraph(s), {"_storage", "_schema"}, id="JoernGraph"
        ),
        pytest.param(lambda s, g: JoernGraph(s).node("1"), _NODE_STATE, id="JoernNode"),
        pytest.param(
            lambda s, g: JoernGraph(s).edge("1", "2", "T"), _EDGE_STATE, id="JoernEdge"
        ),
    ],
)
def test_state_names_are_those_the_documents_list(
    graph_type: type[GraphQuerier[NodeQuerier, EdgeQuerier]],
    made: Any,
    names: set[str],
) -> None:
    held = made(_storage(), graph_type)

    assert set(vars(held)) == names


@pytest.mark.parametrize(
    ("owner", "names"),
    [
        pytest.param(Storage, _STORAGE_METHODS, id="Storage"),
        pytest.param(GraphQuerier, _GRAPH_METHODS, id="GraphQuerier"),
        pytest.param(NodeQuerier, _NODE_METHODS, id="NodeQuerier"),
        pytest.param(EdgeQuerier, set(), id="EdgeQuerier"),
        pytest.param(CpgGraph, _GRAPH_METHODS, id="CpgGraph"),
        pytest.param(CpgNode, _NODE_METHODS | {"_integer"}, id="CpgNode"),
        pytest.param(CpgEdge, set(), id="CpgEdge"),
        pytest.param(JoernGraph, _GRAPH_METHODS, id="JoernGraph"),
        pytest.param(JoernNode, _NODE_METHODS, id="JoernNode"),
        pytest.param(JoernEdge, set(), id="JoernEdge"),
    ],
)
def test_method_names_are_those_the_documents_list(
    owner: type, names: set[str]
) -> None:
    defined = {
        name
        for base in owner.__mro__
        if base.__module__.startswith("cpg2py.")
        for name in vars(base)
        if name.startswith("_") and not name.startswith("__")
    }

    assert defined - {_ABC_NAME} == names
