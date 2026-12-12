from __future__ import annotations

from .._abc import EdgeQuerier


def _decimal(*texts: str) -> int | None:
    """Return the first text of digits as an integer, else None."""
    return next((int(text) for text in texts if text.isnumeric()), None)


class CpgEdge(EdgeQuerier):
    """Edge of a code property graph with accessors for its columns.

    An accessor that names several columns returns the first present
    one.

    Attributes:
        start: Column "start" or "start:START_ID" as an integer; the
            source node identifier as an integer when that is absent or
            not a decimal number; None when neither is a decimal number.
        end: Column "end" or "end:END_ID" as an integer; the target
            node identifier as an integer when that is absent or not a
            decimal number; None when neither is a decimal number.
        type: Column "type" or "type:TYPE".
        variable: Column "var".
    """

    @property
    def start(self) -> int | None:
        column = self.first_property("start", "start:START_ID")
        return _decimal(str(column), self.source_id)

    @property
    def end(self) -> int | None:
        column = self.first_property("end", "end:END_ID")
        return _decimal(str(column), self.target_id)

    @property
    def type(self) -> str | None:
        return self.first_property("type", "type:TYPE")

    @property
    def variable(self) -> str | None:
        return self.get_property("var")
