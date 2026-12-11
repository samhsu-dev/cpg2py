# Storage

> Holds a directed multigraph with a property dictionary per node and per edge, and saves and loads it as JSON.

## Quick Start

```python
from cpg2py import Storage, load_storage, save_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.add_edge(("1", "2", "PARENT_OF"))
storage.set_edge_prop(("1", "2", "PARENT_OF"), "type", "PARENT_OF")
print(storage.new_edge("1", "2", "PARENT_OF"))  # ('1', '2', 'PARENT_OF', 1)
save_json(storage, "graph.json")
print(load_storage("graph.json"))  # MultiDiGraph(nodes=2, edges=2)
```

## API

An edge identifier `EdgeId` is the tuple `(from, to, type, key)`. The edge key tells parallel edges with the same source, target and edge type apart. Every method that takes an edge identifier also accepts `(from, to, type)`, which names edge key `0`. Every method that returns edge identifiers returns 4-tuples.

Constructors:

- **`Storage()`** — Creates an empty graph.
- **`load_storage(path: Path | str, format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> Storage`** — Reads a graph file into a new storage; the other graph file formats are on [Joern graph](joern-graph.md). For a JSON file it raises `OSError` when the file cannot be read, `ValueError` on invalid JSON, a missing `"nodes"` or `"edges"` key or an edge identifier named twice, and `KeyError` when an edge lacks `"from"`, `"to"` or `"type"`.

Structure:

- **`add_node(nid: str) -> bool`** — Adds a node; `False` when it exists.
- **`add_edge(eid: EdgeId) -> bool`** — Adds the edge; `False` when it exists or an endpoint is missing.
- **`new_edge(src: str, dst: str, etype: str) -> EdgeId | None`** — Adds an edge under the smallest edge key that no edge with the same source, target and type holds; `None` when an endpoint is missing.
- **`contains_node(nid: str) -> bool`** / **`contains_edge(eid: EdgeId) -> bool`** — Tests membership.
- **`remove_node(nid: str) -> bool`** / **`remove_edge(eid: EdgeId) -> bool`** — Removes the element; `remove_node` also removes every edge of the node, and `remove_edge` keeps the edge keys of the parallel edges. Returns `False` when the element is absent.
- **`get_nodes() -> Iterable[str]`** / **`get_edges() -> Iterable[EdgeId]`** — Yields every node identifier / edge identifier: the loaded ones first, then the added ones.
- **`out_edges(nid: str)`** / **`in_edges(nid: str)`** — Yields the outgoing / incoming edge identifiers of a node.
- **`successors(nid: str)`** / **`predecessors(nid: str)`** — Yields the targets of outgoing / sources of incoming edges.
- **`node_count() -> int`** / **`edge_count() -> int`** — Returns the number of nodes / edges.

Properties:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`** — Merges properties into the node; `False` when it is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`** — Returns a copy of the node's property dictionary; `None` when it is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`** — Sets one property; `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`** — Returns one property value; `None` when the node or key is absent.
- **`set_edge_props`**, **`get_edge_props`**, **`set_edge_prop`**, **`get_edge_prop`** — Same, keyed by an edge identifier.

Persistence:

- **`save_json(storage: Storage, path: Path | str) -> None`** — Writes the storage as UTF-8 JSON that `load_storage` reads back. Raises `OSError` when the file cannot be written and `TypeError` when a property value is not JSON-serializable.

```python
storage.set_node_props("1", {"name": "main", "type": "AST_FUNC_DECL"})
print(storage.get_node_prop("1", "name"))  # main
print(list(storage.successors("1")))  # ['2', '2']
```

## Configuration

JSON file layout read and written by `save_json` and `load_storage`:

```json
{"nodes": {"1": {"name": "main"}, "2": {}},
 "edges": [{"from": "1", "to": "2", "type": "PARENT_OF", "key": 0, "props": {"type": "PARENT_OF"}}]}
```

`load_storage` keeps an edge's `"key"`; an edge without one gets the smallest edge key that no earlier edge with the same source, target and type holds.

`save_json` adds the top-level key `"incoming"` only when the incoming edges of some node are in an order that `"nodes"` and `"edges"` alone do not give back, such as after reading a flatgraph file. It maps each such node to `[edge type, source]` pairs in incoming order, for example `"incoming": {"2": [["CFG", "3"], ["AST", "1"]]}`; `load_storage` lists those edges first, then the other incoming edges of the node. A pair naming an unknown node raises `KeyError`, and a pair naming more edges than the file holds raises `ValueError`.

## Gotchas

- Every node identifier, edge identifier component and property key is converted to `str`, and the edge key to `int`.
- Adding or removing a node or edge while iterating `get_nodes` or `get_edges` raises `RuntimeError` on the next item.
- Changing a dictionary that `get_node_props` or `get_edge_props` returns leaves the storage unchanged; use the `set_*` methods.
- A self-loop edge appears once in `out_edges` and once in `in_edges`.
- `load_storage` creates a node with no properties for an edge endpoint missing from `"nodes"`.
