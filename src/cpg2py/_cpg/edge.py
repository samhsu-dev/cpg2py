"""Edge querier for a code property graph.

The graph is read from a phpjoern CSV pair.
"""

from __future__ import annotations

from .._abc import EdgeQuerier
from ._columns import decimal


class CpgEdge(EdgeQuerier):
    """Edge of a code property graph with accessors for its properties.

    An accessor that names several property keys returns the first of
    their values that is not None. For start and end, use the first
    text consisting of one or more ASCII decimal digits. Return None
    when neither text qualifies.

    Attributes:
        start: Property "start" or "start:START_ID" as an integer,
            falling back to the source node identifier.
        end: Property "end" or "end:END_ID" as an integer, falling
            back to the target node identifier.
        type: Property "type" or "type:TYPE".
        variable: Property "var".
    """

    @property
    def start(self) -> int | None:
        """The start of the edge as an integer, or None."""
        value = self.first_property("start", "start:START_ID")
        return decimal(str(value), self.source_id)

    @property
    def end(self) -> int | None:
        """The end of the edge as an integer, or None."""
        value = self.first_property("end", "end:END_ID")
        return decimal(str(value), self.target_id)

    @property
    def type(self) -> str | None:
        """The property "type" or "type:TYPE"."""
        return self.first_property("type", "type:TYPE")

    @property
    def variable(self) -> str | None:
        """The property "var"."""
        return self.get_property("var")
