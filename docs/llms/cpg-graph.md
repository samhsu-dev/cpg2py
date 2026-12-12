# CPG graph

> Loads a phpjoern CSV pair, queries its nodes, edges and traversals through `CpgGraph`, `CpgNode` and `CpgEdge`, and writes a storage back as such a CSV pair.

## Quick Start

```python
from cpg2py import load_cpg_graph, save_tsv

# nodes.csv and rels.csv hold the rows of the README.md Usage section.
graph = load_cpg_graph("nodes.csv", "rels.csv")
func = graph.first_node(lambda n: n.type == "AST_FUNC_DECL")
print(func.node_id, func.name, func.line_number)  # 2 main 3
print([c.name for c in graph.children(func)])  # ['x']
save_tsv(graph.storage, "out/nodes.csv", "out/rels.csv")
```

## API

Constructors and writer:

- **`load_cpg_graph(nodes: Path | str, edges: Path | str) -> CpgGraph`** — Loads the node and edge CSV files into a new graph. Logs at most one warning per file to the `cpg2py` logger: for the node file the number of rows that repeat a node identifier, for the edge file the number of rows that repeat an edge and the number of nodes created for a source or target without a node row, each with its first case. Raises `OSError` when a file cannot be read and `FormatError`, which is a `ValueError` and names the file and the line, when a file breaks the layout under Configuration.
- **`get_logger(name: str | None = None) -> logging.Logger`** — Returns the logger `cpg2py`, or its child logger `cpg2py.<name>`. The package attaches only a `logging.NullHandler` to it and sets no level.
- **`set_log_level(level: int) -> None`** — Sets the level of the logger `cpg2py` and leaves its handlers unchanged.
- **`CpgGraph(storage: Storage)`** — Wraps an existing `Storage`.
- **`save_tsv(storage: Storage, nodes: Path | str, edges: Path | str) -> None`** — Writes the storage as a node file and an edge file that `load_cpg_graph` reads back with the same nodes, edges and edge keys. Raises `ValueError` when a node identifier is empty or a node property `id:int` or an edge property `start`, `end`, `type` or `key:int` differs from the identifier part its column holds, `TypeError` when a property value is not JSON-serializable, both before either file is opened, and `OSError` when a file cannot be written.

`CpgGraph` lookup:

- **`node(node_id: str) -> CpgNode`** — Returns the node. Raises `NodeNotFoundError` when it is absent.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> CpgEdge`** — Returns the edge from `source` to `target` of edge type `edge_type` with edge key `key`, which tells parallel edges apart. Raises `EdgeNotFoundError` when it is absent and `ValueError` when `key` is not an edge key.
- **`nodes(where: Callable[[CpgNode], bool] = ...) -> Iterable[CpgNode]`** — Yields every node the condition accepts.
- **`first_node(where: Callable[[CpgNode], bool] = ...) -> CpgNode | None`** — Returns the first node the condition accepts, or `None`.
- **`edges(where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgEdge]`** — Yields every edge the condition accepts.
- **`top_file_node(node: CpgNode) -> CpgNode`** — Returns the file node that contains the node, searched in the storage at each call. Raises `ValueError` when `node` is a node of another storage than `graph.storage`, `NodeNotFoundError` when `node` is not in the storage and `TopFileNotFoundError` when no file node is reachable.

`CpgGraph` traversal:

- **`successors(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the target of each outgoing edge the condition accepts.
- **`predecessors(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the source of each incoming edge the condition accepts.
- **`children(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the successors over `PARENT_OF` edges.
- **`parents(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the predecessors over `PARENT_OF` edges.
- **`flows_to(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the successors over `FLOWS_TO` edges.
- **`flows_from(node: CpgNode, where: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgNode]`** — Yields the predecessors over `FLOWS_TO` edges.
- **`descendants(node: CpgNode, where: Callable[[CpgEdge], bool] = ..., max_depth: int | None = None) -> Iterable[CpgNode]`** — Yields every node reachable over outgoing edges the condition accepts, nearest first, excluding `node`; `max_depth=k` keeps the nodes at most `k` edges away. Raises `ValueError` when `max_depth` is neither `None` nor an `int` of at least 0; a `bool` and a `float` are refused.
- **`ancestors(node: CpgNode, where: Callable[[CpgEdge], bool] = ..., max_depth: int | None = None) -> Iterable[CpgNode]`** — Yields the same over incoming edges. Raises `ValueError` when `max_depth` is neither `None` nor an `int` of at least 0; a `bool` and a `float` are refused.

`CpgNode` accessors: `code`, `label`, `flags` (`list[str]`), `line_number`, `child_index`, `func_id`, `end_line_number` (`int | None`), `class_name`, `namespace`, `name`, `comment`, `type`; plus `node_id`, `properties`, `get_property(name)`, `first_property(*names)`, `set_property(name, value)`, `set_properties(properties)`.

`CpgEdge` accessors: `start`, `end` (`int | None`), `type`, `variable` (property `var`); plus `edge_id` (the 4-tuple `(source, target, edge type, edge key)`), `source_id`, `target_id`, `edge_type`, `edge_key`, `properties`, `get_property(name)`, `first_property(*names)`, `set_property(name, value)`, `set_properties(properties)`.

```python
var = graph.node("3")
print(
    [p.node_id for p in graph.flows_to(var)], graph.top_file_node(var).name
)  # ['2'] f.php
print([e.variable for e in graph.edges(lambda e: e.type == "FLOWS_TO")])  # ['x']
```

## Configuration

| Input | Format |
|-------|--------|
| node file | UTF-8, tab-separated, header row; node identifier column `id:int`, or `id` if `id:int` is absent; every column becomes a node property |
| edge file | UTF-8, tab-separated, header row; columns `start`, `end`, `type`, or `start:str`, `end:str`, `type:str` (each plain name takes precedence over its `:str` form); optional `key:int`, the edge key (empty or absent: `0`); every other column becomes an edge property |

Every row holds as many cells as the header row, and a line without any character is no row. A file breaks the layout when it is not UTF-8 text, has no header row, lacks the node identifier column or one of the three edge columns in both forms, holds a row with fewer or more cells than its header row, has an empty cell in the selected node identifier, source or target column, or holds a non-empty `key:int` cell that contains a character outside `0`–`9`.

`save_tsv` writes `id:int` first in the node file and `start`, `end`, `type` first in the edge file, followed by `key:int` when an edge has an edge key other than `0` or a property `key:int`. The other property keys follow in the order the nodes or edges first hold them. A `str` value is written as is, an `int`, `float` or `bool` value as its `str()` text, any other value as JSON text, and `None` or an absent property as an empty cell.

## Gotchas

- All `CpgGraph` traversals raise `ValueError` at the call, before iteration, for a node querier from a different `Storage` object.
- `CpgNode.flags` returns `[]` for a missing column and `['']` for an empty cell.
- `CpgNode.line_number` and the other integer accessors require one or more ASCII decimal digits. They return `None` for `"٣"`, `"²"`, `"-1"` or `""`.
- `CpgEdge.start` and `CpgEdge.end` try the property text, then the source or target node identifier. They return `None` if neither consists of one or more ASCII decimal digits.
- `CpgEdge.type` reads the `type` property; `CpgEdge.edge_type` reads the edge identifier, and `children`, `parents`, `flows_to`, `flows_from` and `top_file_node` follow edges by `edge_type` alone.
- A second CSV row with an existing node identifier or edge overwrites the properties of the same keys.
- `copy.deepcopy(graph)` and a pickle round trip of a `CpgGraph` give a `CpgGraph` over a copy of its storage; a change of the copy leaves the original as it is.
- A program that configures no `logging` handler shows no warning of `load_cpg_graph`; call `logging.basicConfig()` to print them to standard error.
- The traversal methods return generators; wrap them in `list()` to iterate twice, and before adding or removing a node or an edge: a change of the storage while a traversal generator is not exhausted leaves its further items undefined, and a later step may raise.
- An exception a `where` condition raises propagates unchanged out of the iteration step that called it.
- After `save_tsv` and `load_cpg_graph`, every property value is a `str`; a property that a node or edge lacked becomes `""` when another node or edge of its file holds it; each node gains `id:int` and each edge `start`, `end` and `type`.
