from __future__ import annotations

from .._abc import AbcNodeQuerier


class CpgNode(AbcNodeQuerier):
    """Concrete node implementation with CPG-specific property accessors."""

    @property
    def id(self) -> str:
        return self.node_id

    @property
    def code(self) -> str | None:
        return self.get_property("code")

    @property
    def label(self) -> str | None:
        return self.get_property("labels:label", "labels")

    @property
    def flags(self) -> list[str]:
        flags_str = self.get_property("flags:string_array", "flags:string[]", "flags")
        return str(flags_str).split(" ") if flags_str is not None else []

    @property
    def line_num(self) -> int | None:
        linenum_str = str(self.get_property("lineno:int", "lineno"))
        return int(linenum_str) if linenum_str.isnumeric() else None

    @property
    def children_num(self) -> int | None:
        num_str = str(self.get_property("childnum:int", "childnum"))
        return int(num_str) if num_str.isnumeric() else None

    @property
    def func_id(self) -> int | None:
        fid_str = str(self.get_property("funcid:int", "funcid"))
        return int(fid_str) if fid_str.isnumeric() else None

    @property
    def class_name(self) -> str | None:
        return self.get_property("classname")

    @property
    def namespace(self) -> str | None:
        return self.get_property("namespace")

    @property
    def name(self) -> str | None:
        return self.get_property("name")

    @property
    def end_num(self) -> int | None:
        end_str = str(self.get_property("endlineno:int", "endlineno"))
        return int(end_str) if end_str.isnumeric() else None

    @property
    def comment(self) -> str | None:
        return self.get_property("doccomment")

    @property
    def type(self) -> str | None:
        return self.get_property("type")
