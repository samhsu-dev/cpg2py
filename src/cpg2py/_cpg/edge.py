from __future__ import annotations

from .._abc import AbcEdgeQuerier


class CpgEdge(AbcEdgeQuerier):
    """Edge of a code property graph with accessors for its columns.

    An accessor that names several columns returns the first present
    one.

    Attributes:
        id: Edge identifier, the same as edge_id.
        start: Column "start" or "start:START_ID" as an integer; the
            source node identifier as an integer when that is absent or
            not a decimal number.
        end: Column "end" or "end:END_ID" as an integer; the target
            node identifier as an integer when that is absent or not a
            decimal number.
        type: Column "type" or "type:TYPE".
        var: Column "var".
    """

    @property
    def id(self) -> tuple[str, str, str, int]:
        return self.edge_id

    @property
    def start(self) -> int | None:
        start_str = str(self.get_property("start", "start:START_ID"))
        return int(start_str) if start_str.isnumeric() else int(self.from_nid)

    @property
    def end(self) -> int | None:
        end_str = str(self.get_property("end", "end:END_ID"))
        return int(end_str) if end_str.isnumeric() else int(self.to_nid)

    @property
    def type(self) -> str | None:
        return self.get_property("type", "type:TYPE")

    @property
    def var(self) -> str | None:
        return self.get_property("var")
