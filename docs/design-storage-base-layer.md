# Base Layer Design

The [base layer](glossary-graph.md#base-layer) of a [storage](glossary-graph.md#storage) and the builder that creates it. The `Storage` that reads it: [design-storage.md](design-storage.md). Readers that fill the builder: [design-formats.md](design-formats.md).

## Design Overview

- **Classes**: `GraphBase`, `GraphBuilder`
- **Relationships**: `GraphBuilder` creates a `GraphBase`; `Storage` contains one `GraphBase`; every reader of [design-formats.md](design-formats.md) fills a `GraphBuilder`.
- **Abstract**: none
- **Exceptions**: `GraphBuilder.add_edge` and `GraphBuilder.add_in_edges` raise `KeyError`; `GraphBuilder.freeze` raises `ValueError`.
- **Dependency roles**: Data holders: `GraphBase`. Builder: `GraphBuilder`.

Module layout: `src/cpg2py/_abc/base.py` holds `GraphBuilder` and gives `GraphBase` under its name; `src/cpg2py/_abc/_graph_base.py` holds `GraphBase`; `src/cpg2py/_abc/_recorded.py` holds what a `GraphBuilder` recorded; `src/cpg2py/_abc/_freeze.py` creates the `GraphBase` from it; `src/cpg2py/_abc/_incoming_order.py` holds the order in which the incoming slices take the edges.

## Class / Type Specifications

### GraphBase

- **Responsibility**: holds one immutable graph in compressed sparse row form, so that a reader of a large graph file keeps one array entry per node and per edge instead of one dictionary per element.
- **State** (read-only after creation):
  - `ids: list[str]`, the node identifiers in node index order; `index: dict[str, int]`, the inverse map.
  - `node_keys: list[tuple[str, ...]]`, for each node index the property keys it holds, one shared tuple per distinct key set; `node_cols: dict[str, dict[int, Any]]`, for each property key the values by node index.
  - outgoing edges by source: `out_off: array('q')` of length node count + 1, and per edge index `out_dst: array('q')` (target node index), `out_typ` (index into `types: list[str]`; an `array('H')`, or an `array('q')` when the graph holds more than 65536 edge types) and `out_key` (edge key; an `array('I')`, or a `list[int]` when an edge key is 2³² or more, so that an edge key has no upper bound). The outgoing edges of node `i` are the edge indices `out_off[i]` to `out_off[i+1] - 1`; the source of an edge index is the node whose slice holds it.
  - incoming edges by target: `in_off: array('q')` and `in_edge: array('q')`, the edge indices whose target is each node, in the order `GraphBuilder.freeze` gives them; one entry per edge, so a supplied incoming order costs the base layer no extra array.
  - `edge_keys: list[tuple[str, ...]]` and `edge_cols: dict[str, dict[int, Any]]`, the edge properties by edge index in the layout of the node properties.
- **Methods**: none beyond field access; `Storage` reads the fields. Field access is the interface because the base layer is a data holder that only `Storage` and `GraphBuilder` use.

### GraphBuilder

- **Responsibility**: collects nodes and edges in file order and creates a `GraphBase`.
- **State** (private): the node identifiers and index map; the property values per key; the source, target, edge type and properties of each edge in addition order, and the edge key of each edge `add_edge` was given one; the supplied incoming orders, per edge type: the source node index, target node index and position of each edge `add_in_edges` names, where the position counts named edges in call and source order.
- **`add_node(nid: str, props: Mapping[str, Any]) -> int`**
  - **Behavior:** adds the node with node identifier `nid` and properties `props`, or merges `props` into the properties of the node with that identifier, overwriting equal keys.
  - **Input:** `nid`, the node identifier; `props`, the node properties.
  - **Output:** the node index.
- **`add_edge(src: str, dst: str, etype: str, props: Mapping[str, Any], key: int | None = None) -> None`**
  - **Behavior:** records the edge from `src` to `dst` with edge type `etype`, edge properties `props` and an optional edge key; `freeze` assigns its edge key when `key` is `None`.
  - **Input:** `src` and `dst`, the source and target node identifiers; `etype`, the edge type; `props`, the edge properties; `key`, the edge key, a non-negative `int` that the caller has checked, or `None`.
  - **Output:** none.
  - **Errors:** `KeyError` when `src` or `dst` names no added node.
- **`add_in_edges(dst: str, etype: str, srcs: Iterable[str]) -> None`**
  - **Behavior:** records that the next incoming edges of `dst` in the base layer are edges of edge type `etype` from the sources `srcs`, in that order.
  - **Input:** `dst`, the target node identifier; `etype`, the edge type; `srcs`, the source node identifiers in incoming order.
  - **Output:** none.
  - **Errors:** `KeyError` when `dst` or a source names no added node.
- **`freeze() -> GraphBase`**
  - **Behavior:** orders the edges by source node index with a stable counting sort, so that edges of one source keep their addition order; keeps every recorded edge key; visits the edges of each source in addition order and gives an edge without a recorded key the smallest edge key that no recorded key of an edge with the same source, target and edge type and no earlier edge without a recorded key holds, so that without recorded keys each edge key is the count of the earlier edges with the same source, target and edge type; matches each edge that `add_in_edges` named to an edge, one edge type at a time, where the k-th naming of a source, target and edge type takes the k-th such edge in edge index order; builds the incoming arrays with a second stable counting sort by target over the matched edges in call order and source order followed by the other edges in edge index order, so that each node lists first the incoming edges its `add_in_edges` calls named and then its other incoming edges in edge index order; shares one key tuple among nodes, and among edges, with the same property key set.
  - **Input:** none.
  - **Output:** the `GraphBase`. The builder is not used afterwards.
  - **Errors:** `ValueError` when two edges with the same source, target and edge type have the same recorded key, or when `add_in_edges` names more edges from a source of an edge type than the node has.

## Exception / Error Types

- `KeyError` — `GraphBuilder.add_edge` or `add_in_edges` names a node it does not hold.
- `ValueError` — `GraphBuilder.freeze` meets two edges of the same source, target and edge type with the same recorded edge key, or an `add_in_edges` source with no edge left to name.

## Caller Examples

```python
from cpg2py import Storage
from cpg2py._abc.base import GraphBuilder

builder = GraphBuilder()
builder.add_node("1", {"name": "main"})
builder.add_node("2", {})
builder.add_edge("1", "2", "CALL", {})
builder.add_edge("1", "2", "CALL", {"VARIABLE": "x"})
storage = Storage(builder.freeze())
print(list(storage.edges()))  # [('1', '2', 'CALL', 0), ('1', '2', 'CALL', 1)]
print(storage.node_property("1", "name"))  # main
```
