# Storage Design

Rules the [storage](glossary-graph.md#storage) obeys and the JSON file layout: [model.md](model.md). Queriers over a storage: [design-querier.md](design-querier.md).

## Design Overview

- **Classes**: `Storage`
- **Relationships**: `AbcGraphQuerier`, `AbcNodeQuerier` and `AbcEdgeQuerier` each hold one `Storage`; `storage_from_json` creates a `Storage`.
- **Abstract**: none
- **Exceptions**: `Storage.load_json` and `storage_from_json` raise `OSError`, `ValueError` and `KeyError`; `Storage.save_json` raises `OSError` and `TypeError`.
- **Dependency roles**: Data holder: `Storage`. Helper: `storage_from_json`.

## Class Specifications

### Storage

- **Responsibility**: holds one directed multigraph with a property dictionary per node and per edge, and reads and writes it as JSON.
- **State** (private):
  - node map: node identifier → property dictionary.
  - edge map: edge identifier `(from, to, type)` → property dictionary.
  - incidence map: node identifier → list of the edge identifiers whose source or target is that node, in insertion order.
- **Input conversion**: every method converts a node identifier, each component of an edge identifier and each property key with `str()` before use.
- **`repr(storage)`** returns `MultiDiGraph(nodes=<node count>, edges=<edge count>)`.

Structure methods:

- **`add_node(nid: str) -> bool`** — adds a node with no properties; returns `False` when the node exists.
- **`contains_node(nid: str) -> bool`** — returns whether the node exists.
- **`add_edge(eid: tuple[str, str, str]) -> bool`** — adds the edge `(from, to, type)` with no properties; returns `False` when the edge exists or its source or target is not a node.
- **`contains_edge(eid: tuple[str, str, str]) -> bool`** — returns whether the edge exists.
- **`out_edges(nid: str) -> Iterable[tuple[str, str, str]]`** — yields the incident edge identifiers whose source is `nid`; nothing for an unknown node.
- **`in_edges(nid: str) -> Iterable[tuple[str, str, str]]`** — yields the incident edge identifiers whose target is `nid`; nothing for an unknown node.
- **`successors(nid: str) -> Iterable[str]`** — yields the target of each edge `out_edges` yields.
- **`predecessors(nid: str) -> Iterable[str]`** — yields the source of each edge `in_edges` yields.
- **`get_nodes() -> Iterable[str]`** — returns a live view of the node identifiers in insertion order; adding or removing a node while iterating it raises `RuntimeError`.
- **`get_edges() -> Iterable[tuple[str, str, str]]`** — returns a live view of the edge identifiers in insertion order, with the same restriction.
- **`remove_node(nid: str) -> bool`** — removes the node, its property dictionary and every edge in its incidence list from the edge map; returns `False` when the node is absent.
- **`remove_edge(eid: tuple[str, str, str]) -> bool`** — removes the edge from the edge map and from the incidence lists of its source and target; returns `False` when the edge is absent.

Property methods:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`** — merges `props` into the node's dictionary, overwriting equal keys; returns `False` when the node is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`** — returns the stored dictionary itself, so changes to it change the storage; `None` when the node is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`** — sets one property; returns `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`** — returns the value, or `None` when the node or key is absent.
- **`set_edge_props`**, **`get_edge_props`**, **`set_edge_prop`**, **`get_edge_prop`** — the same four operations on an edge, keyed by `eid: tuple[str, str, str]`.

Persistence methods:

- **`save_json(path: Path | str) -> None`** — writes the storage as UTF-8 JSON with two-space indentation and non-ASCII characters unescaped, in the layout of [model.md](model.md) Cross-Structure Contracts; every edge object carries `"props"`. Raises `OSError` when the file cannot be written and `TypeError` when a property value is not JSON-serializable.
- **`load_json(path: Path | str) -> None`** — replaces the whole storage with the file's contents in the same layout; an edge whose endpoint has no node entry creates that node with no properties. Raises `OSError` when the file cannot be read, `json.JSONDecodeError` (a `ValueError`) on invalid JSON, `ValueError` when `"nodes"` or `"edges"` is missing (the storage stays unchanged), and `KeyError` when an edge object lacks `"from"`, `"to"` or `"type"`.

## Function Specifications

- **`storage_from_json(path: Path | str) -> Storage`** (`cpg2py`) — creates an empty `Storage`, calls `load_json(path)` on it and returns it. Raises what `load_json` raises.

## Exception / Error Types

- `OSError` — a JSON file cannot be read or written.
- `ValueError` — the JSON text is invalid, or lacks the top-level `"nodes"` or `"edges"` key.
- `KeyError` — an edge object lacks `"from"`, `"to"` or `"type"`.
- `TypeError` — `save_json` meets a property value that is not JSON-serializable.

## Caller Examples

```python
from cpg2py import CpgGraph, Storage, storage_from_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.set_node_prop("1", "name", "main")
storage.add_edge(("1", "2", "PARENT_OF"))
storage.set_edge_prop(("1", "2", "PARENT_OF"), "type", "PARENT_OF")
storage.save_json("graph.json")

graph = CpgGraph(storage_from_json("graph.json"))
print([n.id for n in graph.children(graph.node("1"))])  # ['2']
```

## Open Gaps

- `Storage.remove_node` leaves the removed edges in the incidence list of their other endpoint, against the [model.md](model.md) invariant that every listed incident edge exists. `in_edges`, `out_edges`, `successors` and `predecessors` of that endpoint still yield them, and `CpgGraph.succ` and `CpgGraph.prev` raise `EdgeNotFoundError` on them.
- Should a self-loop edge appear once in `out_edges` and `in_edges`? `add_edge` appends it twice to the incidence list of its node, so each method yields it twice.
- Should `load_json` leave the storage unchanged when it raises `KeyError`? It clears the storage before it reads the edges, so a malformed edge object leaves the nodes and the edges read before it.
