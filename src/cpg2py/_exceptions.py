"""Exceptions that cpg2py raises."""

from __future__ import annotations

from typing import Any

from ._decimal import shown


def _restored(kind: type[CpgError], args: tuple[Any, ...]) -> CpgError:
    """Return an error of kind with args.

    Skip the constructor of kind because its parameters differ from
    args.
    """
    error = kind.__new__(kind)
    error.args = args
    return error


class CpgError(Exception):
    """Base class of every cpg2py exception."""

    def __reduce__(self) -> tuple[Any, ...]:
        """Return the data pickle and copy use to rebuild this error.

        The data consists of its type, its args and its attributes.
        """
        return (_restored, (type(self), self.args), vars(self) or None)


class NodeNotFoundError(CpgError):
    """Raised when a node identifier does not exist in storage.

    Attributes:
        node_id: The missing node identifier.
    """

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        super().__init__(f"Node with id '{node_id}' not found in graph")


class EdgeNotFoundError(CpgError):
    """Raised when an edge identifier does not exist in storage.

    Attributes:
        source: Source node identifier of the missing edge.
        target: Target node identifier of the missing edge.
        edge_type: Edge type of the missing edge.
        key: Edge key of the missing edge. The message names a key
            whose decimal text Python refuses to write by its type,
            and writes every other key as format(key) does.
    """

    def __init__(
        self,
        source: str,
        target: str,
        edge_type: str,
        key: int = 0,
    ) -> None:
        self.source = source
        self.target = target
        self.edge_type = edge_type
        self.key = key
        try:
            text = f"{key}"
        except ValueError:
            text = shown(key)
        super().__init__(
            f"Edge from '{source}' to '{target}' with type '{edge_type}' "
            f"and key {text} not found in graph"
        )


class FormatError(CpgError, ValueError):
    """A ValueError for an invalid graph file format.

    The path matches no graph file format or the file breaks the layout
    of its format.

    Attributes:
        path: The file or folder.
        message: What is wrong, naming the broken element.
    """

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


class SchemaError(CpgError):
    """An error in a Joern schema check or schema file.

    The storage fails the Joern schema check or the schema file is
    malformed.

    Attributes:
        problems: One line per problem, naming its node or edge.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


class TopFileNotFoundError(CpgError):
    """Raised when no file node is found above a node.

    Attributes:
        node_id: Identifier of the node whose top file node is missing.
    """

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        super().__init__(f"Cannot find top file node from node '{node_id}'")
