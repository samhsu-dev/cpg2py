# CPG graph

> Loads a phpjoern CSV pair, queries its nodes, edges and traversals through `CpgGraph`, `CpgNode` and `CpgEdge`, and writes a storage back as such a CSV pair.

## Quick Start

```python
from pathlib import Path

from cpg2py import cpg_graph, save_tsv

graph = cpg_graph(Path("nodes.csv"), Path("rels.csv"))
func = graph.first_node(lambda n: n.type == "AST_FUNC_DECL")
print(func.id, func.name, func.line_num)  # 2 main 3
print([c.name for c in graph.children(func)])  # ['x']
save_tsv(graph.storage, "out/nodes.csv", "out/rels.csv")
```

## API

Constructors and writer:

- **`cpg_graph(node_csv: Path, edge_csv: Path, verbose: bool = False) -> CpgGraph`** — Loads the node and edge CSV files into a new graph. Raises `OSError` when a file cannot be read and `ValueError` when a `key:int` cell is not an integer.
- **`CpgGraph(target: Storage)`** — Wraps an existing `Storage`.
- **`save_tsv(storage: Storage, node_csv: Path | str, edge_csv: Path | str) -> None`** — Writes the storage as a node file and an edge file that `cpg_graph` reads back with the same nodes, edges and edge keys. Raises `ValueError` when a node property `id:int` or an edge property `start`, `end`, `type` or `key:int` differs from the identifier part its column holds, `TypeError` when a property value is not JSON-serializable, both before either file is opened, and `OSError` when a file cannot be written.

`CpgGraph` lookup:

- **`node(whose_id_is: str) -> CpgNode`** — Returns the node. Raises `NodeNotFoundError` when it is absent.
- **`edge(fid: str, tid: str, eid: str, key: int = 0) -> CpgEdge`** — Returns the edge from `fid` to `tid` of edge type `eid` with edge key `key`, which tells parallel edges apart. Raises `EdgeNotFoundError` when it is absent.
- **`nodes(who_satisifies: Callable[[CpgNode], bool] = ...) -> Iterable[CpgNode]`** — Yields every node the condition accepts.
- **`first_node(who_satisifies: Callable[[CpgNode], bool] = ...) -> CpgNode | None`** — Returns the first node the condition accepts, or `None`.
- **`edges(who_satisifies: Callable[[CpgEdge], bool] = ...) -> Iterable[CpgEdge]`** — Yields every edge the condition accepts.
- **`topfile_node(of_nid: str) -> CpgNode`** — Returns the file node that contains the node. Raises `TopFileNotFoundError` when none is reachable.

`CpgGraph` traversal (each yields `CpgNode` objects; the condition receives a `CpgEdge`):

- **`succ(of: CpgNode, who_satisifies=...)`** / **`prev(of: CpgNode, who_satisifies=...)`** — Targets of outgoing edges / sources of incoming edges the condition accepts.
- **`children(of: CpgNode, extra=...)`** / **`parent(of: CpgNode, extra=...)`** — Same, over `PARENT_OF` edges.
- **`flow_to(of: CpgNode, extra=...)`** / **`flow_from(of: CpgNode, extra=...)`** — Same, over `FLOWS_TO` edges.
- **`descendants(src: CpgNode, condition=...)`** / **`ancestors(src: CpgNode, condition=...)`** — Every node reachable over outgoing / incoming edges the condition accepts, nearest first, excluding `src`.

`CpgNode` accessors: `id`, `code`, `label`, `flags` (`list[str]`), `line_num`, `children_num`, `func_id`, `end_num` (`int | None`), `class_name`, `namespace`, `name`, `comment`, `type`; plus `node_id`, `properties`, `get_property(*names)`, `set_property(key, value)`, `set_properties(props)`.

`CpgEdge` accessors: `id` (the 4-tuple `(from, to, type, key)`), `start`, `end` (`int | None`), `type`, `var`; plus `edge_id`, `from_nid`, `to_nid`, `edge_type`, `edge_key`, `properties`, `get_property(*names)`, `set_property(key, value)`, `set_properties(props)`.

```python
var = graph.node("3")
print([p.id for p in graph.flow_to(var)], graph.topfile_node("3").name)  # ['2'] f.php
print([e.var for e in graph.edges(lambda e: e.type == "FLOWS_TO")])  # ['x']
```

## Configuration

| Input | Format |
|-------|--------|
| `node_csv` | UTF-8, tab-separated, header row; node identifier column `id:int` or `id`; every column becomes a node property |
| `edge_csv` | UTF-8, tab-separated, header row; columns `start`, `end`, `type`, or `start:str`, `end:str`, `type:str`; optional `key:int`, the edge key (empty or absent: `0`); every other column becomes an edge property |
| `verbose=True` | logs duplicate nodes, duplicate edges and created edge endpoints as warnings to the `cpg2py` logger |

`save_tsv` writes `id:int` first in the node file and `start`, `end`, `type` first in the edge file, followed by `key:int` when an edge has an edge key other than `0` or a property `key:int`. The other property keys follow in the order the nodes or edges first hold them. A `str` value is written as is, an `int`, `float` or `bool` value as its `str()` text, any other value as JSON text, and `None` or an absent property as an empty cell.

## Gotchas

- `CpgNode.flags` returns `[]` for a missing column and `['']` for an empty cell.
- `CpgNode.line_num` and the other `int` accessors return `None` for a value that is not all digits.
- `CpgEdge.start` and `CpgEdge.end` raise `ValueError` when the edge has no `start` or `end` property and its node identifier is not numeric.
- `CpgEdge.type` reads the `type` property; `CpgEdge.edge_type` reads the edge identifier.
- A second CSV row with an existing node identifier or edge overwrites the properties of the same keys.
- `topfile_node` caches its results per graph and node identifier; call `CpgGraph.topfile_node.cache_clear()` after changing the storage.
- The traversal methods return generators; wrap them in `list()` to iterate twice.
- After `save_tsv` and `cpg_graph`, every property value is a `str`; a property that a node or edge lacked becomes `""` when another node or edge of its file holds it; each node gains `id:int` and each edge `start`, `end` and `type`.
