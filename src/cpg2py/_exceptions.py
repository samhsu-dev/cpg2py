"""Exceptions that cpg2py raises."""

from __future__ import annotations


class CPGError(Exception):
    """Base class of every cpg2py exception."""


class NodeNotFoundError(CPGError):
    """Raised when a node identifier does not exist in storage.

    Attributes:
        node_id: The missing node identifier.
    """

    def __init__(self, node_id: str, message: str | None = None) -> None:
        self.node_id = node_id
        if message is None:
            message = f"Node with id '{node_id}' not found in graph"
        super().__init__(message)


class EdgeNotFoundError(CPGError):
    """Raised when an edge identifier does not exist in storage.

    Attributes:
        from_id: Source node identifier of the missing edge.
        to_id: Target node identifier of the missing edge.
        edge_type: Type of the missing edge.
        key: Edge key of the missing edge.
    """

    def __init__(
        self,
        from_id: str,
        to_id: str,
        edge_type: str,
        message: str | None = None,
        key: int = 0,
    ) -> None:
        self.from_id = from_id
        self.to_id = to_id
        self.edge_type = edge_type
        self.key = key
        if message is None:
            message = (
                f"Edge from '{from_id}' to '{to_id}' with type '{edge_type}' "
                f"and key {key} not found in graph"
            )
        super().__init__(message)


class FormatError(CPGError):
    """Raised when a path matches no graph file format, or a file breaks
    the layout of its format.

    Attributes:
        path: The file or folder.
        message: What is wrong, naming the broken element.
    """

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


class SchemaError(CPGError):
    """Raised when a storage fails the Joern schema check, or a schema
    file is malformed.

    Attributes:
        problems: One line per problem, naming its node or edge.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


class TopFileNotFoundError(CPGError):
    """Raised when no file node is found above a node.

    Attributes:
        node_id: Identifier of the node whose top file node is missing.
    """

    def __init__(self, node_id: str, message: str | None = None) -> None:
        self.node_id = node_id
        if message is None:
            message = f"Cannot find top file node from node '{node_id}'"
        super().__init__(message)
