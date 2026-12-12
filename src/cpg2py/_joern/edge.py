"""Edge querier of a CPG read from a Joern graph file format."""

from __future__ import annotations

from .._abc import EdgeQuerier


class JoernEdge(EdgeQuerier):
    """Edge of a Joern CPG with an accessor for its edge property.

    Attributes:
        variable: Property "VARIABLE", the variable of a REACHING_DEF
            edge; None when the edge lacks it.
    """

    @property
    def variable(self) -> str | None:
        """The property "VARIABLE"."""
        return self.get_property("VARIABLE")
