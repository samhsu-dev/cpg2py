"""Tests of the Joern edge querier (cpg2py._joern.edge).

test_joern_edge_variable_reads_reaching_def_property:
    variable returns the VARIABLE property of a REACHING_DEF edge and
    None on an edge without it.
"""

from __future__ import annotations

from cpg2py import JoernGraph


def test_joern_edge_variable_reads_reaching_def_property(tiny: JoernGraph) -> None:
    reaching = tiny.edge("30064771072", "124554051584", "REACHING_DEF")
    call = tiny.edge("30064771083", "107374182402", "CALL")

    assert reaching.variable == '$text = "Hello, " . $name'
    assert call.variable is None
