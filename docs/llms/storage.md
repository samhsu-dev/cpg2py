# Storage

> Holds a directed multigraph with a property dictionary per node and per edge, and saves and loads it as a JSON file.

## Quick Start

```python
from cpg2py import Storage, load_storage, save_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
first = storage.add_edge("1", "2", "PARENT_OF")  # ('1', '2', 'PARENT_OF', 0)
storage.set_edge_property(first, "type", "PARENT_OF")
print(storage.add_edge("1", "2", "PARENT_OF"))  # ('1', '2', 'PARENT_OF', 1)
save_json(storage, "graph.json")
print(load_storage("graph.json"))  # Storage(nodes=2, edges=2)
```

## API

An edge identifier `EdgeId` is the tuple `(source, target, edge type, edge key)`. The edge key tells parallel edges, the edges with the same source, target and edge type, apart. Every method with a parameter `edge_id` also accepts `(source, target, edge type)`, which names edge key `0`. Every method that returns edge identifiers returns 4-tuples. An edge key is a non-negative integer of any size; a `float` whose value is an integer, a text of one or more ASCII decimal digits and any other object with `__index__` are taken as that integer. A boolean, a negative number, a number with a fraction or any other value as an edge key raises `ValueError`, and so does an `edge_id` that is not a tuple of three or four items.

Constructors:

- **`Storage()`** — Creates an empty graph.
- **`load_storage`** — Reads a graph file into a new storage; signature and errors on [Joern graph](joern-graph.md), JSON file layout and its errors under Configuration.

Structure:

- **`add_node(node_id: str) -> bool`** — Adds a node; `False` when it exists.
- **`add_edge(source: str, target: str, edge_type: str, key: int | None = None) -> EdgeId`** — Without `key`, adds an edge under the smallest edge key that no edge with the same source, target and type holds. With `key`, adds the edge under that key, or changes nothing when that edge exists. Returns the edge identifier. Raises `ValueError` when `key` is not an edge key, tested first, and `NodeNotFoundError` when the source or the target is missing.
- **`contains_node(node_id: str) -> bool`** — Tests whether the storage holds the node.
- **`contains_edge(edge_id: EdgeId) -> bool`** — Tests whether the storage holds the edge.
- **`remove_node(node_id: str) -> bool`** — Removes the node and every edge of the node; `False` when the node is absent.
- **`remove_edge(edge_id: EdgeId) -> bool`** — Removes the edge and keeps the edge keys of its parallel edges; `False` when the edge is absent.
- **`nodes() -> Iterable[str]`** — Yields every node identifier: the loaded ones first, then the added ones.
- **`edges() -> Iterable[EdgeId]`** — Yields every edge identifier: the loaded ones first, then the added ones.
- **`out_edges(node_id: str) -> Iterable[EdgeId]`** — Yields the outgoing edge identifiers of a node.
- **`in_edges(node_id: str) -> Iterable[EdgeId]`** — Yields the incoming edge identifiers of a node.
- **`successors(node_id: str) -> Iterable[str]`** — Yields the target of each outgoing edge of a node.
- **`predecessors(node_id: str) -> Iterable[str]`** — Yields the source of each incoming edge of a node.
- **`node_count() -> int`** — Returns the number of nodes.
- **`edge_count() -> int`** — Returns the number of edges.

Node properties (each raises `NodeNotFoundError` when the node is absent):

- **`set_node_properties(node_id: str, properties: dict[str, Any]) -> None`** — Merges properties into the node.
- **`node_properties(node_id: str) -> dict[str, Any]`** — Returns a new dictionary of the node's properties.
- **`set_node_property(node_id: str, name: str, value: Any) -> None`** — Sets the property with property key `name`.
- **`node_property(node_id: str, name: str) -> Any | None`** — Returns the value of the property with property key `name`; `None` when the node lacks it.

Edge properties (each raises `EdgeNotFoundError` when the edge is absent):

- **`set_edge_properties(edge_id: EdgeId, properties: dict[str, Any]) -> None`** — Merges properties into the edge.
- **`edge_properties(edge_id: EdgeId) -> dict[str, Any]`** — Returns a new dictionary of the edge's properties.
- **`set_edge_property(edge_id: EdgeId, name: str, value: Any) -> None`** — Sets the property with property key `name`.
- **`edge_property(edge_id: EdgeId, name: str) -> Any | None`** — Returns the value of the property with property key `name`; `None` when the edge lacks it.

Persistence:

- **`save_json(storage: Storage, path: Path | str) -> None`** — Writes the storage as UTF-8 JSON that `load_storage` reads back. Raises `OSError` when the file cannot be written and `TypeError` when a property value is not JSON-serializable.

```python
storage.set_node_properties("1", {"name": "main", "type": "AST_FUNC_DECL"})
print(storage.node_property("1", "name"))  # main
print(list(storage.successors("1")))  # ['2', '2']
```

## Configuration

JSON file layout read and written by `save_json` and `load_storage`:

```json
{"nodes": {"1": {"name": "main"}, "2": {}},
 "edges": [{"from": "1", "to": "2", "type": "PARENT_OF", "key": 0, "props": {"type": "PARENT_OF"}}]}
```

`load_storage` keeps an edge's `"key"` as the file states it, whatever its size; an edge without one, or with `"key": null`, gets the smallest edge key that no `"key"` of the file with the same source, target and type states and that no earlier such edge took. A JSON file that breaks this layout raises `FormatError`, which is a `ValueError` and names the file and the broken element: text that is not UTF-8 or not JSON, a missing `"nodes"` or `"edges"` key, a value of another JSON type than the layout shows (`null` or an array in place of an object, anything but a string or an integer as `"from"`, `"to"` or `"type"`), an edge without `"from"`, `"to"` or `"type"`, a `"key"` that is not an edge key, or an edge identifier named twice.

`save_json` adds the top-level key `"incoming"` only when the incoming edges of some node are in an order that `"nodes"` and `"edges"` alone do not give back, such as after reading a flatgraph file. It maps each such node to `[edge type, source]` pairs in incoming order, for example `"incoming": {"2": [["CFG", "3"], ["AST", "1"]]}`; `load_storage` lists those edges first, then the other incoming edges of the node. An `"incoming"` value of another shape, a pair naming an unknown node and a pair naming more edges than the file holds raise `FormatError`.

## Gotchas

- Every node identifier, edge identifier component and property key is converted to `str`; an edge key given as a text of one or more ASCII decimal digits, as a `float` of integer value or as any other object with `__index__` becomes that `int`.
- Adding or removing a node or edge while iterating `nodes` or `edges` raises `RuntimeError` on the next item.
- Adding, replacing or removing a key of a dictionary that `node_properties` or `edge_properties` returns leaves the storage unchanged; use the `set_*` methods.
- Property values are never copied: a value read from the storage is the object the storage holds, and a value passed to a `set_*` method is held as that object. Changing a list or dictionary value in place changes the storage; copy it first to keep the storage unchanged.
- `copy.deepcopy(storage)` and `pickle.loads(pickle.dumps(storage))` give a storage of its own with the same nodes, edges and properties in the same order; a later change of either leaves the other as it is. A property value that `pickle` refuses raises what `pickle` raises.
- Every name of `Storage` that starts with one underscore belongs to the class, state and methods alike; a subclass of `Storage` must not assign or define one. These names are the state attributes `_base`, `_type_index`, `_node_delta`, `_edge_delta`, `_added_nodes`, `_removed_nodes`, `_added_edges`, `_removed_edges`, `_added_out`, `_added_in` and `_changes`, and the methods `_base_node`, `_base_edge`, `_base_edge_id`, `_base_source`, `_check`, `_nodes`, `_edges`, `_out_edges`, `_in_edges`, `_free_key`, `_remove_added_edge` and `_remove_base_node`.
- A self-loop edge appears once in `out_edges` and once in `in_edges`.
- `load_storage` creates a node with no properties for a source or target missing from `"nodes"`.
