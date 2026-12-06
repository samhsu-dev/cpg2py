# Storage

> Holds a directed multigraph with a property dictionary per node and per edge, and saves and loads it as JSON.

## Quick Start

```python
from cpg2py import Storage, storage_from_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.add_edge(("1", "2", "PARENT_OF"))
storage.set_edge_prop(("1", "2", "PARENT_OF"), "type", "PARENT_OF")
storage.save_json("graph.json")
print(storage_from_json("graph.json"))  # MultiDiGraph(nodes=2, edges=1)
```

## API

Constructors:

- **`Storage()`** — Creates an empty graph.
- **`storage_from_json(path: Path | str) -> Storage`** — Loads a graph from a JSON file. Raises `OSError`, `ValueError` or `KeyError` as `load_json` does.

Structure:

- **`add_node(nid: str) -> bool`** — Adds a node; `False` when it exists.
- **`add_edge(eid: tuple[str, str, str]) -> bool`** — Adds the edge `(from, to, type)`; `False` when it exists or an endpoint is missing.
- **`contains_node(nid: str) -> bool`** / **`contains_edge(eid: tuple[str, str, str]) -> bool`** — Tests membership.
- **`remove_node(nid: str) -> bool`** / **`remove_edge(eid: tuple[str, str, str]) -> bool`** — Removes the element; `False` when it is absent.
- **`get_nodes() -> Iterable[str]`** / **`get_edges() -> Iterable[tuple[str, str, str]]`** — Returns every node identifier / edge identifier in insertion order.
- **`out_edges(nid: str)`** / **`in_edges(nid: str)`** — Yields the outgoing / incoming edge identifiers of a node.
- **`successors(nid: str)`** / **`predecessors(nid: str)`** — Yields the targets of outgoing / sources of incoming edges.

Properties:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`** — Merges properties into the node; `False` when it is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`** — Returns the node's property dictionary; `None` when it is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`** — Sets one property; `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`** — Returns one property value; `None` when the node or key is absent.
- **`set_edge_props`**, **`get_edge_props`**, **`set_edge_prop`**, **`get_edge_prop`** — Same, keyed by an edge identifier.

Persistence:

- **`save_json(path: Path | str) -> None`** — Writes the graph as UTF-8 JSON. Raises `OSError` when the file cannot be written and `TypeError` when a property value is not JSON-serializable.
- **`load_json(path: Path | str) -> None`** — Replaces the graph with the file contents. Raises `OSError` when the file cannot be read, `ValueError` on invalid JSON or a missing `"nodes"` or `"edges"` key, and `KeyError` when an edge lacks `"from"`, `"to"` or `"type"`.

```python
storage.set_node_props("1", {"name": "main", "type": "AST_FUNC_DECL"})
print(storage.get_node_prop("1", "name"), list(storage.successors("1")))  # main ['2']
```

## Configuration

JSON file layout read and written by `save_json` and `load_json`:

```json
{"nodes": {"1": {"name": "main"}, "2": {}},
 "edges": [{"from": "1", "to": "2", "type": "PARENT_OF", "props": {"type": "PARENT_OF"}}]}
```

## Gotchas

- Every node identifier, edge identifier component and property key is converted to `str`.
- `get_nodes`, `get_edges`, `get_node_props` and `get_edge_props` return live objects; adding or removing nodes or edges while iterating raises `RuntimeError`, and changing a returned dictionary changes the storage.
- `remove_node` leaves its edges listed at their other endpoint; call `remove_edge` on each incident edge before `remove_node`.
- A self-loop edge appears twice in `out_edges` and `in_edges`.
- `load_json` raising `KeyError` leaves the storage partly loaded.
- `load_json` creates a node with no properties for an edge endpoint missing from `"nodes"`.
