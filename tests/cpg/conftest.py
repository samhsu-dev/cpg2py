"""Fixtures of the tests of the cpg package."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgGraph

AddEdge = Callable[[str, str, str], None]


@pytest.fixture
def graph(storage: Storage) -> CpgGraph:
    """CpgGraph over the empty storage fixture."""
    return CpgGraph(storage)


@pytest.fixture
def add_edge(storage: Storage) -> AddEdge:
    """Return a function that adds nodes and a typed edge.

    The edge identifier carries the type, and the "type" property of
    the edge is set to the same value, as the CSV loader does.
    """

    def add(source: str, target: str, edge_type: str) -> None:
        for nid in (source, target):
            if not storage.contains_node(nid):
                storage.add_node(nid)
        edge_id = storage.add_edge(source, target, edge_type)
        storage.set_edge_properties(edge_id, {"type": edge_type})

    return add
