from __future__ import annotations

from .._abc import AbcEdgeQuerier


class CpgEdge(AbcEdgeQuerier):
    """Concrete edge implementation with CPG-specific property accessors."""

    @property
    def id(self) -> tuple[str, str, str]:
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
