"""Node querier for a code property graph.

The graph is read from a phpjoern CSV pair.
"""

from __future__ import annotations

from .._abc import NodeQuerier
from ._columns import decimal


class CpgNode(NodeQuerier):
    """Node of a code property graph with accessors for its properties.

    An accessor that names several property keys returns the first of
    their values that is not None. An integer accessor returns None
    unless that value's text consists of one or more ASCII decimal
    digits.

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

    def _integer(self, *names: str) -> int | None:
        return decimal(str(self.first_property(*names)))

    @property
    def code(self) -> str | None:
        """The property "code"."""
        return self.get_property("code")

    @property
    def label(self) -> str | None:
        """The property "labels:label" or "labels"."""
        return self.first_property("labels:label", "labels")

    @property
    def flags(self) -> list[str]:
        """The flags of the node, split at spaces."""
        flags_str = self.first_property("flags:string_array", "flags:string[]", "flags")
        return str(flags_str).split(" ") if flags_str is not None else []

    @property
    def line_number(self) -> int | None:
        """The property "lineno:int" or "lineno" as an integer."""
        return self._integer("lineno:int", "lineno")

    @property
    def child_index(self) -> int | None:
        """The child index of the node as an integer."""
        return self._integer("childnum:int", "childnum")

    @property
    def func_id(self) -> int | None:
        """The property "funcid:int" or "funcid" as an integer."""
        return self._integer("funcid:int", "funcid")

    @property
    def class_name(self) -> str | None:
        """The property "classname"."""
        return self.get_property("classname")

    @property
    def namespace(self) -> str | None:
        """The property "namespace"."""
        return self.get_property("namespace")

    @property
    def name(self) -> str | None:
        """The property "name"."""
        return self.get_property("name")

    @property
    def end_line_number(self) -> int | None:
        """The property "endlineno:int" or "endlineno" as an integer."""
        return self._integer("endlineno:int", "endlineno")

    @property
    def comment(self) -> str | None:
        """The property "doccomment"."""
        return self.get_property("doccomment")

    @property
    def type(self) -> str | None:
        """The property "type"."""
        return self.get_property("type")
