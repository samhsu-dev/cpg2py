"""Tests of the attribute names the subclassable classes keep as their
own state (cpg2py._abc.storage, cpg2py._abc.node, cpg2py._abc.edge,
cpg2py._abc.graph and the classes of cpg2py._cpg and cpg2py._joern
built on them).

test_state_names_are_those_the_documents_list:
    An object of each class holds exactly the attributes that the
    design document of the class and docs/llms/extending.md name as
    taken, so a new attribute needs a change of those sentences.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py import JoernGraph
from cpg2py._abc import EdgeQuerier, GraphQuerier, NodeQuerier, Storage
from cpg2py._cpg import CpgGraph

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
