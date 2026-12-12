"""Tests of the copies of a CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_copy_reads_equal_storage:
    A deep copy and a pickle round trip of a CpgGraph give a CpgGraph
    over a storage of its own with the same nodes, edges and
    properties, whose queries return the same node identifiers.
test_cpg_graph_copy_keeps_original_unchanged:
    A node removed from the copy stays in the original.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgGraph

AddEdge = Callable[[str, str, str], None]


def _pickled(graph: CpgGraph) -> CpgGraph:
    copied: CpgGraph = pickle.loads(pickle.dumps(graph))
    return copied


_COPIES = [
    pytest.param(copy.deepcopy, id="deepcopy"),
    pytest.param(_pickled, id="pickle"),
]


def _content(storage: Storage) -> Any:
    return (
        [(n, storage.node_properties(n)) for n in storage.nodes()],
        [(e, storage.edge_properties(e)) for e in storage.edges()],
    )


@pytest.mark.parametrize("copied", _COPIES)
def test_cpg_graph_copy_reads_equal_storage(
    graph: CpgGraph, add_edge: AddEdge, copied: Callable[[CpgGraph], CpgGraph]
) -> None:
    add_edge("1", "2", "PARENT_OF")
    add_edge("2", "3", "FLOWS_TO")
    graph.storage.set_node_property("1", "type", "AST_TOPLEVEL")

    back = copied(graph)

    assert type(back) is CpgGraph
    assert back.storage is not graph.storage
    assert _content(back.storage) == _content(graph.storage)
    children = [n.node_id for n in back.successors(back.node("1"))]
    assert children == [n.node_id for n in graph.successors(graph.node("1"))]
    assert children == ["2"]


@pytest.mark.parametrize("copied", _COPIES)
def test_cpg_graph_copy_keeps_original_unchanged(
    graph: CpgGraph, add_edge: AddEdge, copied: Callable[[CpgGraph], CpgGraph]
) -> None:
    add_edge("1", "2", "PARENT_OF")
    back = copied(graph)

    assert back.storage.remove_node("2")

    assert graph.storage.contains_node("2")
    assert graph.storage.contains_edge(("1", "2", "PARENT_OF", 0))
