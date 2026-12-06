# cpg2py Domain Model

Rationale: [concept.md](concept.md). Implementation mapping: [design-storage.md](design-storage.md), [design-querier.md](design-querier.md), [design-cpg.md](design-cpg.md).

## Entities

- **[Storage](glossary-graph.md#storage):** one graph; exists from creation until the caller drops it; holds zero or more nodes and edges.
- **Node:** one vertex of a storage, named by its [node identifier](glossary-graph.md#node-identifier); exists from its addition until its removal.
- **Edge:** one directed relation of a storage, named by its [edge identifier](glossary-graph.md#edge-identifier); exists from its addition until its removal or the removal of an endpoint.
- **[Property](glossary-graph.md#property):** one key-value pair of a node or an edge; exists while its node or edge exists.
- **[Node querier](glossary-graph.md#node-querier) and [edge querier](glossary-graph.md#edge-querier):** a view of one node or edge; created only for a node or edge the storage holds at that moment.
- **[Top file node](glossary-graph.md#top-file-node):** the file node of a CPG node; exists when the upward search reaches a node of type `File` or with the flag `TOPLEVEL_FILE`.

## Relations

| Relation | Direction | Cardinality | Meaning |
|----------|-----------|-------------|---------|
| source | edge → node | each edge has exactly 1 | the node the relation starts at |
| target | edge → node | each edge has exactly 1 | the node the relation ends at |
| edge type | edge → [edge type](glossary-graph.md#edge-type) | each edge has exactly 1 | the kind of relation |
| property | node or edge → property | 0..n per node or edge, one per key | data attached to the element |
| `PARENT_OF` | parent node → child node | 0..n children per node | abstract syntax tree containment |
| `FLOWS_TO` | node → node | 0..n per node | a value flows from the source node to the target node |
| top file node | node → node | 0..1 per node | the file the node belongs to |

## Invariants

- Every node identifier, every component of an edge identifier and every property key is a string.
- A storage holds at most one node per node identifier.
- A storage holds at most one edge per edge identifier; two edges between the same source and target differ in edge type.
- The source and the target of every edge are nodes of the storage.
- The outgoing edges of a node are edges of the storage whose source is that node; its incoming edges are edges of the storage whose target is that node.
- A node querier names a node that the storage held when the querier was created; an edge querier names an edge that the storage held when the querier was created.
- A node is its own top file node when its `type` property is `File` or its `flags` include `TOPLEVEL_FILE`.

## Cross-Structure Contracts

**Joern node CSV file → storage**

- The file is UTF-8, tab-separated, with a header row.
- Each row with an `id:int` or `id` column value becomes one node; `id:int` wins when both are present. A row with neither column is skipped.
- Every column of the row, the identifier column included, becomes a property of the node with the column header as key and the cell text as value.
- A second row with the same node identifier adds no node; its columns overwrite the properties of the same keys.

**Joern edge CSV file → storage**

- The file is UTF-8, tab-separated, with a header row.
- Each row becomes the edge identifier (source, target, edge type) from the columns `start`, `end` and `type`. A row with no cell under one of these headers takes that part from `start:str`, `end:str` or `type:str` instead.
- A source or target that no node row created becomes a node with no properties.
- Every column of the row becomes a property of the edge; a second row with the same edge identifier adds no edge and overwrites the properties of the same keys.

**Storage ↔ JSON file**

- The file is UTF-8 JSON with two top-level keys, `"nodes"` and `"edges"`.
- `"nodes"` maps each node identifier to an object of its properties.
- `"edges"` is an array of objects with keys `"from"`, `"to"`, `"type"` (the edge identifier) and an optional `"props"` object of edge properties.
- Property values are JSON-serializable.
- Example: `{"nodes": {"1": {"name": "a"}, "2": {}}, "edges": [{"from": "1", "to": "2", "type": "CONNECTS", "props": {}}]}`.
- Reading a file replaces the whole storage. An edge whose `"from"` or `"to"` names no entry of `"nodes"` creates that node with no properties.
