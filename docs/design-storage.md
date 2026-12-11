# Storage Design

Rules the [storage](glossary-graph.md#storage) obeys: [model.md](model.md). `GraphBase` and `GraphBuilder`: [design-storage-base-layer.md](design-storage-base-layer.md). The functions that read a file into a storage and write a storage to a file: [design-formats.md](design-formats.md). Queriers over a storage: [design-querier.md](design-querier.md).

## Design Overview

- **Classes**: `Storage`
- **Relationships**: `Storage` contains one `GraphBase` (its [base layer](glossary-graph.md#base-layer)) and its own [delta layer](glossary-graph.md#delta-layer); `AbcGraphQuerier`, `AbcNodeQuerier` and `AbcEdgeQuerier` each hold one `Storage`; `load_storage` creates a `Storage`.
- **Abstract**: none
- **Exceptions**: `Storage.get_nodes` and `Storage.get_edges` raise `RuntimeError`.
- **Dependency roles**: Facade over both layers: `Storage`.

Module layout: `src/cpg2py/_abc/storage.py` holds `Storage` and `EdgeId`.

The type alias `EdgeId = tuple[str, str, str, int]` names an [edge identifier](glossary-graph.md#edge-identifier) (source, target, [edge type](glossary-graph.md#edge-type), [edge key](glossary-graph.md#edge-key)). Every `Storage` method that takes an edge identifier also accepts the 3-tuple `(source, target, edge type)`, which names edge key `0`; every method that returns edge identifiers returns 4-tuples.

## Class Specifications

### Storage

- **Responsibility**: holds one directed multigraph with a property dictionary per node and per edge as a base layer plus a delta layer, and merges both on every read.
- **Construction**: `Storage(base: GraphBase | None = None)`; without `base` the base layer is empty.
- **State** (private):
  - the `GraphBase`.
  - delta of nodes: the set of removed base node indices; for each base node index changed by a property write, its complete property dictionary; for each added node identifier, its property dictionary and its lists of added outgoing and incoming edge identifiers, in addition order.
  - delta of edges: the set of removed base edge indices; for each base edge index changed by a property write, its complete property dictionary; for each added edge identifier, its property dictionary in addition order; for each node identifier with an added edge, the added outgoing and incoming edge identifiers.
  - a change counter that every structure change increments.
- **Input conversion**: every method converts a node identifier, the source, target and edge type of an edge identifier, and each property key with `str()`, and the edge key with `int()`, before use.
- **Errors**: a method with no Errors entry raises no exception of its own; an absent node or edge is reported by the return value.
- **Node lookup**: a node identifier names a base node when `index` holds it and its index is not removed, and an added node when the delta holds it; never both.
- **Edge lookup**: an edge identifier names a base edge when its source is a base node and the outgoing slice of that node holds an edge index with the same target, edge type and edge key that is not removed; it names an added edge when the delta holds it.

Structure methods:

- **`add_node(nid: str) -> bool`**
  - **Behavior:** adds a node with no properties to the delta layer.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was added, `False` when it exists.
- **`contains_node(nid: str) -> bool`**
  - **Behavior:** tests whether the node exists.
  - **Input:** `nid`, the node identifier.
  - **Output:** whether the node exists.
- **`add_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** adds the edge with no properties to the delta layer and appends it to the added outgoing edges of its source and the added incoming edges of its target.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was added; `False` when the edge exists or its source or target is not a node.
- **`new_edge(src: str, dst: str, etype: str) -> EdgeId | None`**
  - **Behavior:** adds an edge as `add_edge` does, under the smallest edge key not held by an edge with the same source, target and edge type.
  - **Input:** the source and target node identifiers and the edge type.
  - **Output:** the edge identifier of the new edge, or `None` when the source or target is not a node.
- **`contains_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** tests whether the edge exists.
  - **Input:** `eid`, the edge identifier.
  - **Output:** whether the edge exists.
- **`out_edges(nid: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose source is `nid`: for a base node, the edges of its outgoing slice that are not removed, then its added outgoing edges.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`in_edges(nid: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose target is `nid`: for a base node, the edges of its incoming slice that are not removed, in slice order, then its added incoming edges in addition order.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`successors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the target of each edge `out_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the target node identifiers.
- **`predecessors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the source of each edge `in_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the source node identifiers.
- **`get_nodes() -> Iterable[str]`**
  - **Behavior:** lazily yields the base nodes that are not removed in node index order, then the added nodes in addition order.
  - **Input:** none.
  - **Output:** the node identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`get_edges() -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the base edges that are not removed in edge index order, then the added edges in addition order.
  - **Input:** none.
  - **Output:** the edge identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`remove_node(nid: str) -> bool`**
  - **Behavior:** removes the node, its property dictionary and every edge whose source or target it is.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was removed, `False` when it is absent.
- **`remove_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** removes the edge; the edge keys of the other edges stay unchanged.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was removed, `False` when it is absent.
- **`node_count() -> int`** and **`edge_count() -> int`**
  - **Behavior:** count the nodes and the edges of the merged state without iterating them.
  - **Input:** none.
  - **Output:** the count.

Property methods:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`**
  - **Behavior:** merges `props` into the node's dictionary, overwriting equal keys; for a base node the first write copies its base properties into the delta layer.
  - **Input:** `node`, the node identifier; `props`, the properties to merge.
  - **Output:** `True` when merged, `False` when the node is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`**
  - **Behavior:** returns a new dictionary of the node's properties; changing it leaves the storage unchanged.
  - **Input:** `node`, the node identifier.
  - **Output:** the dictionary, or `None` when the node is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`**
  - **Behavior:** sets one property, as `set_node_props` does for one key.
  - **Input:** `node`, the node identifier; `key`, the property key; `value`, the property value.
  - **Output:** `True` when set, `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`**
  - **Behavior:** reads one property without building the dictionary.
  - **Input:** `node`, the node identifier; `key`, the property key.
  - **Output:** the value, or `None` when the node or key is absent.
- **`set_edge_props`, `get_edge_props`, `set_edge_prop`, `get_edge_prop`**
  - **Behavior:** the same four operations on an edge.
  - **Input:** `eid: EdgeId | tuple[str, str, str]` in place of `node`; the other parameters as above.
  - **Output:** as above, with "edge" in place of "node".

Text form:

- **`repr(storage)`**
  - **Behavior:** formats the node count and the edge count.
  - **Input:** none.
  - **Output:** `MultiDiGraph(nodes=<node count>, edges=<edge count>)`.

## Exception / Error Types

- `RuntimeError` — the storage changed while `get_nodes` or `get_edges` was iterated.

## Caller Examples

```python
from cpg2py import CpgGraph, Storage, load_storage, save_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.set_node_prop("1", "name", "main")
storage.add_edge(("1", "2", "PARENT_OF"))
storage.set_edge_prop(("1", "2", "PARENT_OF"), "type", "PARENT_OF")
second = storage.new_edge("1", "2", "PARENT_OF")  # ('1', '2', 'PARENT_OF', 1)
save_json(storage, "graph.json")

graph = CpgGraph(load_storage("graph.json"))
print([n.id for n in graph.children(graph.node("1"))])  # ['2']
```

## Open Gaps

- Performance risk: `contains_edge`, `get_edge_props` and `remove_edge` on a base edge scan the outgoing slice of the source; a node with many outgoing edges makes each call linear in that count.
