"""Load and write graph files.

Load a Storage from any graph file format and a CpgGraph from a phpjoern
CSV pair.

Write a Storage back as a JSON file, as the phpjoern CSV pair or
as a flatgraph file.
"""

from __future__ import annotations

from pathlib import Path

from . import _json_file, _phpjoern_csv
from ._abc import Storage
from ._cpg import CpgGraph
from ._formats import GraphFormat, JoernSchema, detect_format, read_graph
from ._formats._flatgraph_writer import FlatgraphWriter
from ._formats.schema import schema_or_bundled


def save_json(storage: Storage, path: Path | str) -> None:
    """Write a storage as a UTF-8 JSON file that load_storage reads.

    "incoming" lists the incoming order of each node whose order the
    file would not give back from "nodes" and "edges" alone.

    Args:
        storage: Graph to write; left unchanged.
        path: JSON file, replaced if present.

    Raises:
        OSError: If the file cannot be written.
        TypeError: If a property value is not JSON-serializable.
    """
    _json_file.write_storage(storage, path)


def load_cpg_graph(nodes: Path | str, edges: Path | str) -> CpgGraph:
    """Load a phpjoern CSV pair into a CpgGraph.

    Each file logs at most one warning to the logger "cpg2py": the
    node file for rows that repeat a node identifier, the edge file
    for rows that repeat an edge and for nodes created for a source
    or target without a node row.

    Args:
        nodes: The node file.
        edges: The edge file.

    Raises:
        FormatError: If a file is not UTF-8 text, has no header row,
            lacks the node identifier column or an edge column, holds
            a row of another number of cells than its header row, an
            empty node identifier, source or target cell, or a
            non-empty "key:int" cell that is no edge key.
        OSError: If a file cannot be read.
    """
    return CpgGraph(_phpjoern_csv.read_storage(nodes, edges))


def save_tsv(storage: Storage, nodes: Path | str, edges: Path | str) -> None:
    """Write a storage as the tab-separated node and edge files.

    load_cpg_graph reads the two files back with the same nodes, edges
    and edge keys; property values come back as text.

    Args:
        storage: Graph to write; left unchanged.
        nodes: Node file, replaced if present.
        edges: Edge file, replaced if present.

    Raises:
        ValueError: If a node identifier is empty or an identifier
            property differs from its part.
        TypeError: If a property value is not JSON-serializable.
        OSError: If a file cannot be written.
    """
    _phpjoern_csv.write_storage(storage, nodes, edges)


def load_storage(
    path: Path | str,
    graph_format: GraphFormat | str | None = None,
    *,
    schema: JoernSchema | None = None,
) -> Storage:
    """Read any graph file format into a new storage.

    Args:
        path: The graph file or folder.
        graph_format: Its graph file format, a GraphFormat or its
            value, or None to detect it.
        schema: The Joern schema of the reader; None takes the bundled
            schema. JSON and the phpjoern CSV pair do not use it.

    Returns:
        The storage.

    Raises:
        FormatError: If the format is not detected or the file breaks
            the layout of its format, whichever the format; it is a
            ValueError.
        ValueError: If graph_format names no GraphFormat.
        OSError: If the path cannot be read.
    """
    path = Path(path)
    given = graph_format
    fmt = detect_format(path) if given is None else GraphFormat(given)
    if fmt is GraphFormat.JSON:
        return _json_file.read_storage(path)
    if fmt is GraphFormat.PHPJOERN_CSV:
        return _phpjoern_csv.read_storage(path / "nodes.csv", path / "rels.csv")
    base = read_graph(path, fmt, schema_or_bundled(schema))
    return Storage(base)


def save_flatgraph(
    storage: Storage, path: Path | str, *, schema: JoernSchema | None = None
) -> dict[str, str]:
    """Write a storage to a flatgraph file that Joern 4 loads.

    Args:
        storage: Graph to write; left unchanged.
        path: Flatgraph file, replaced if present.
        schema: The Joern schema to check and write against; None takes
            the bundled schema.

    Returns:
        The map from each node identifier that changed to its new
        identifier.

    Raises:
        ValueError: For invalid integer text in a schema default.
        SchemaError: If the storage fails the schema check; nothing is
            written.
        OSError: If the file cannot be written.
    """
    resolved = schema_or_bundled(schema)
    resolved.check(storage)
    return FlatgraphWriter(storage, resolved).write(Path(path))
