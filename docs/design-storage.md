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
- **Errors**: a method with no Errors entry raises no exception of its own; an absent node or edge is reported by the return value.

Structure methods:

- **`add_node(nid: str) -> bool`**
  - **Behavior:** adds a node with no properties.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was added, `False` when it exists.
- **`contains_node(nid: str) -> bool`**
  - **Behavior:** tests whether the node exists.
  - **Input:** `nid`, the node identifier.
  - **Output:** whether the node exists.
- **`add_edge(eid: tuple[str, str, str]) -> bool`**
  - **Behavior:** adds the edge `(from, to, type)` with no properties and appends its identifier to the incidence list of its source and of its target.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was added; `False` when the edge exists or its source or target is not a node.
- **`contains_edge(eid: tuple[str, str, str]) -> bool`**
  - **Behavior:** tests whether the edge exists.
  - **Input:** `eid`, the edge identifier.
  - **Output:** whether the edge exists.
- **`out_edges(nid: str) -> Iterable[tuple[str, str, str]]`**
  - **Behavior:** lazily selects, from the incidence list of the node, the edge identifiers whose source is `nid`.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers in insertion order; nothing for an unknown node.
- **`in_edges(nid: str) -> Iterable[tuple[str, str, str]]`**
  - **Behavior:** lazily selects, from the incidence list of the node, the edge identifiers whose target is `nid`.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers in insertion order; nothing for an unknown node.
- **`successors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the target of each edge `out_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the target node identifiers.
- **`predecessors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the source of each edge `in_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the source node identifiers.
- **`get_nodes() -> Iterable[str]`**
  - **Behavior:** returns a live view of the node identifiers.
  - **Input:** none.
  - **Output:** the node identifiers in insertion order.
  - **Errors:** `RuntimeError` when a node is added or removed while the view is iterated.
- **`get_edges() -> Iterable[tuple[str, str, str]]`**
  - **Behavior:** returns a live view of the edge identifiers.
  - **Input:** none.
  - **Output:** the edge identifiers in insertion order.
  - **Errors:** `RuntimeError` when an edge is added or removed while the view is iterated.
- **`remove_node(nid: str) -> bool`**
  - **Behavior:** removes the node, its property dictionary and every edge in its incidence list, from the edge map and from the incidence list of the edge's other endpoint.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was removed, `False` when it is absent.
- **`remove_edge(eid: tuple[str, str, str]) -> bool`**
  - **Behavior:** removes the edge from the edge map and from the incidence lists of its source and target.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was removed, `False` when it is absent.

Property methods:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`**
  - **Behavior:** merges `props` into the node's dictionary, overwriting equal keys.
  - **Input:** `node`, the node identifier; `props`, the properties to merge.
  - **Output:** `True` when merged, `False` when the node is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`**
  - **Behavior:** returns the stored dictionary itself, so a change to it changes the storage.
  - **Input:** `node`, the node identifier.
  - **Output:** the dictionary, or `None` when the node is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`**
  - **Behavior:** sets one property.
  - **Input:** `node`, the node identifier; `key`, the property key; `value`, the property value.
  - **Output:** `True` when set, `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`**
  - **Behavior:** reads one property.
  - **Input:** `node`, the node identifier; `key`, the property key.
  - **Output:** the value, or `None` when the node or key is absent.
- **`set_edge_props`, `get_edge_props`, `set_edge_prop`, `get_edge_prop`**
  - **Behavior:** the same four operations on an edge.
  - **Input:** `eid: tuple[str, str, str]` in place of `node`; the other parameters as above.
  - **Output:** as above, with "edge" in place of "node".

Persistence methods:

- **`save_json(path: Path | str) -> None`**
  - **Behavior:** writes the storage as UTF-8 JSON with two-space indentation and non-ASCII characters unescaped, in the layout of [model.md](model.md) Cross-Structure Contracts; every edge object carries `"props"`.
  - **Input:** `path`, the file to write.
  - **Output:** none.
  - **Errors:** `OSError` when the file cannot be written; `TypeError` when a property value is not JSON-serializable.
- **`load_json(path: Path | str) -> None`**
  - **Behavior:** replaces the whole storage with the file's contents in the same layout; an edge whose endpoint has no node entry creates that node with no properties.
  - **Input:** `path`, the file to read.
  - **Output:** none.
  - **Errors:** `OSError` when the file cannot be read; `json.JSONDecodeError` (a `ValueError`) on invalid JSON; `ValueError` when `"nodes"` or `"edges"` is missing (the storage stays unchanged); `KeyError` when an edge object lacks `"from"`, `"to"` or `"type"`.
- **`repr(storage)`**
  - **Behavior:** formats the node count and the edge count.
  - **Input:** none.
  - **Output:** `MultiDiGraph(nodes=<node count>, edges=<edge count>)`.

## Function Specifications

- **`storage_from_json(path: Path | str) -> Storage`** (`cpg2py`) — Responsibility: creates a `Storage` from a JSON file.
  - **Behavior:** creates an empty `Storage`, calls `load_json(path)` on it and returns it.
  - **Input:** `path`, the file to read.
  - **Output:** the populated `Storage`.
  - **Errors:** what `load_json` raises.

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

- Should a self-loop edge appear once in `out_edges` and `in_edges`? `add_edge` appends it twice to the incidence list of its node, so each method yields it twice.
- Should `load_json` leave the storage unchanged when it raises `KeyError`? It clears the storage before it reads the edges, so a malformed edge object leaves the nodes and the edges read before it.
