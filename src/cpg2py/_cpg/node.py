"""Node querier of a code property graph read from a phpjoern CSV
pair."""

from __future__ import annotations

from .._abc import NodeQuerier
from ._columns import decimal


class CpgNode(NodeQuerier):
    """Node of a code property graph with accessors for its properties.

    An accessor that names several property keys returns the first of
    their values that is not None. An integer accessor returns None
    when every value is None or str.isdecimal rejects the text of the
    value.

    Attributes:
        code: Property "code".
        label: Property "labels:label" or "labels".
        flags: Property "flags:string_array", "flags:string[]" or
            "flags", split at spaces; empty when every value is None.
        line_number: Property "lineno:int" or "lineno" as an integer.
        child_index: Property "childnum:int" or "childnum" as an
            integer, the child index of the node.
        func_id: Property "funcid:int" or "funcid" as an integer.
        class_name: Property "classname".
        namespace: Property "namespace".
        name: Property "name".
        end_line_number: Property "endlineno:int" or "endlineno" as an
            integer.
        comment: Property "doccomment".
        type: Property "type".
    """

    def __integer(self, *names: str) -> int | None:
        return decimal(str(self.first_property(*names)))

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
        return self.__integer("lineno:int", "lineno")

    @property
    def child_index(self) -> int | None:
        return self.__integer("childnum:int", "childnum")

    @property
    def func_id(self) -> int | None:
        return self.__integer("funcid:int", "funcid")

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
        return self.__integer("endlineno:int", "endlineno")

    @property
    def comment(self) -> str | None:
        return self.get_property("doccomment")

    @property
    def type(self) -> str | None:
        return self.get_property("type")
