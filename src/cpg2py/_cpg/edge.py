"""Edge querier of a code property graph read from a phpjoern CSV
pair."""

from __future__ import annotations

from .._abc import EdgeQuerier
from ._columns import decimal


class CpgEdge(EdgeQuerier):
    """Edge of a code property graph with accessors for its properties.

    An accessor that names several property keys returns the first of
    their values that is not None.

    Attributes:
        start: Property "start" or "start:START_ID" as an integer when
            str.isdecimal accepts its text. Otherwise the source node
            identifier as an integer when str.isdecimal accepts that.
            Otherwise None.
        end: Property "end" or "end:END_ID" as an integer when
            str.isdecimal accepts its text. Otherwise the target node
            identifier as an integer when str.isdecimal accepts that.
            Otherwise None.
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
