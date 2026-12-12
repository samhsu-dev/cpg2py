"""Fixtures of the tests of tests/abc."""

from __future__ import annotations

import pytest

from cpg2py._abc import Storage


@pytest.fixture
def three_edge_storage(storage: Storage) -> Storage:
    """Nodes 1, 2, 3 with edges (1,2,A), (1,3,B) and (3,2,A)."""
    for nid in ("1", "2", "3"):
        storage.add_node(nid)
    for source, target, edge_type in (
        ("1", "2", "A"),
        ("1", "3", "B"),
        ("3", "2", "A"),
    ):
        storage.add_edge(source, target, edge_type)
    return storage


@pytest.fixture
def tree_storage(storage: Storage) -> Storage:
    """Edges 1->2, 1->3, 2->4 and 3->4 of type T, 2->5 of type U."""
    for nid in ("1", "2", "3", "4", "5"):
        storage.add_node(nid)
    for eid in (
        ("1", "2", "T"),
        ("1", "3", "T"),
        ("2", "4", "T"),
        ("3", "4", "T"),
        ("2", "5", "U"),
    ):
        storage.add_edge(*eid)
    return storage
