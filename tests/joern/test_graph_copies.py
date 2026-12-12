"""Tests of the copies of a JoernGraph (cpg2py._joern.graph).

test_joern_graph_copy_reads_equal_storage_and_schema:
    A deep copy and a pickle round trip of a JoernGraph give a
    JoernGraph over a storage of its own with the same nodes, edges
    and properties, holding a Joern schema of its own with the same
    version, node labels and edge types.
test_joern_graph_copy_keeps_original_unchanged:
    An edge added to the copy is absent from the original.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable
from typing import Any

import pytest

from cpg2py import JoernGraph
from cpg2py._abc import Storage


def _pickled(graph: JoernGraph) -> JoernGraph:
    copied: JoernGraph = pickle.loads(pickle.dumps(graph))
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
def test_joern_graph_copy_reads_equal_storage_and_schema(
    tiny: JoernGraph, copied: Callable[[JoernGraph], JoernGraph]
) -> None:
    back = copied(tiny)

    assert type(back) is JoernGraph
    assert back.storage is not tiny.storage
    assert _content(back.storage) == _content(tiny.storage)
    assert back.schema is not tiny.schema
    assert (back.schema.version, back.schema.node_labels) == (
        tiny.schema.version,
        tiny.schema.node_labels,
    )
    assert back.schema.edge_types == tiny.schema.edge_types
    assert len(list(back.calls())) == len(list(tiny.calls()))


@pytest.mark.parametrize("copied", _COPIES)
def test_joern_graph_copy_keeps_original_unchanged(
    tiny: JoernGraph, copied: Callable[[JoernGraph], JoernGraph]
) -> None:
    back = copied(tiny)
    first, second = list(back.storage.nodes())[:2]
    count = tiny.storage.edge_count()

    added = back.storage.add_edge(first, second, "X_COPY")

    assert back.storage.contains_edge(added)
    assert not tiny.storage.contains_edge(added)
    assert tiny.storage.edge_count() == count
