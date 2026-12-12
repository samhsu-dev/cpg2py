"""Node querier of a CPG read from a Joern graph file format."""

from __future__ import annotations

from .._abc import NodeQuerier


class JoernNode(NodeQuerier):
    """Node of a Joern CPG with accessors for its Joern properties.

    Each accessor returns None when the node lacks its property key.

    Attributes:
        label: Property "label", the node label.
        name: Property "NAME".
        full_name: Property "FULL_NAME".
        method_full_name: Property "METHOD_FULL_NAME".
        signature: Property "SIGNATURE".
        code: Property "CODE".
        filename: Property "FILENAME".
        line_number: Property "LINE_NUMBER".
    """

    @property
    def label(self) -> str | None:
        """The node label, the property "label"."""
        return self.get_property("label")

    @property
    def name(self) -> str | None:
        """The property "NAME"."""
        return self.get_property("NAME")

    @property
    def full_name(self) -> str | None:
        """The property "FULL_NAME"."""
        return self.get_property("FULL_NAME")

    @property
    def method_full_name(self) -> str | None:
        """The property "METHOD_FULL_NAME"."""
        return self.get_property("METHOD_FULL_NAME")

    @property
    def signature(self) -> str | None:
        """The property "SIGNATURE"."""
        return self.get_property("SIGNATURE")

    @property
    def code(self) -> str | None:
        """The property "CODE"."""
        return self.get_property("CODE")

    @property
    def filename(self) -> str | None:
        """The property "FILENAME"."""
        return self.get_property("FILENAME")

    @property
    def line_number(self) -> int | None:
        """The property "LINE_NUMBER"."""
        return self.get_property("LINE_NUMBER")
