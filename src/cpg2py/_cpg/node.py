from __future__ import annotations

from .._abc import NodeQuerier


class CpgNode(NodeQuerier):
    """Node of a code property graph with accessors for its columns.

    An accessor that names several columns returns the first present
    one.
    An integer accessor returns None when the column is absent or
    str.isdecimal rejects its text.

    Attributes:
        code: Column "code".
        label: Column "labels:label" or "labels".
        flags: Column "flags:string_array", "flags:string[]" or "flags"
            split at spaces; empty when absent.
        line_number: Column "lineno:int" or "lineno" as an integer.
        child_index: Column "childnum:int" or "childnum" as an integer,
            the child index of the node.
        func_id: Column "funcid:int" or "funcid" as an integer.
        class_name: Column "classname".
        namespace: Column "namespace".
        name: Column "name".
        end_line_number: Column "endlineno:int" or "endlineno" as an
            integer.
        comment: Column "doccomment".
        type: Column "type".
    """

    @property
    def code(self) -> str | None:
        return self.get_property("code")

    @property
    def label(self) -> str | None:
        return self.first_property("labels:label", "labels")

    @property
    def flags(self) -> list[str]:
        flags_str = self.first_property("flags:string_array", "flags:string[]", "flags")
        return str(flags_str).split(" ") if flags_str is not None else []

    @property
    def line_number(self) -> int | None:
        line_str = str(self.first_property("lineno:int", "lineno"))
        return int(line_str) if line_str.isdecimal() else None

    @property
    def child_index(self) -> int | None:
        index_str = str(self.first_property("childnum:int", "childnum"))
        return int(index_str) if index_str.isdecimal() else None

    @property
    def func_id(self) -> int | None:
        fid_str = str(self.first_property("funcid:int", "funcid"))
        return int(fid_str) if fid_str.isdecimal() else None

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
    def end_line_number(self) -> int | None:
        end_str = str(self.first_property("endlineno:int", "endlineno"))
        return int(end_str) if end_str.isdecimal() else None

    @property
    def comment(self) -> str | None:
        return self.get_property("doccomment")

    @property
    def type(self) -> str | None:
        return self.get_property("type")
