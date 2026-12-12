"""Tests of the Joern edge querier (cpg2py._joern.edge).

test_joern_edge_variable_reads_reaching_def_property:
    variable returns the VARIABLE property of a REACHING_DEF edge and
    None on an edge without it.
test_joern_edge_variable_removed_edge_raises_edge_not_found:
    variable raises EdgeNotFoundError once the edge is removed.
"""

from __future__ import annotations

import pytest

from cpg2py import EdgeNotFoundError, JoernGraph, Storage
from cpg2py._joern import JoernEdge


def test_joern_edge_variable_reads_reaching_def_property(tiny: JoernGraph) -> None:
    reaching = tiny.edge("30064771072", "124554051584", "REACHING_DEF")
    call = tiny.edge("30064771083", "107374182402", "CALL")

    assert reaching.variable == '$text = "Hello, " . $name'
    assert call.variable is None


def test_joern_edge_variable_removed_edge_raises_edge_not_found(
    storage_with_single_edge: Storage,
) -> None:
    edge = JoernEdge(storage_with_single_edge, "1", "2", "T")
    storage_with_single_edge.remove_edge(("1", "2", "T"))

    with pytest.raises(EdgeNotFoundError) as excinfo:
        _ = edge.variable

    error = excinfo.value
    assert (error.source, error.target, error.edge_type) == ("1", "2", "T")
