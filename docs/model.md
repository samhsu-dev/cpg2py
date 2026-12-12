# cpg2py Domain Model

Rationale: [concept.md](concept.md). Implementation mapping: [design-storage.md](design-storage.md), [design-formats.md](design-formats.md), [design-querier.md](design-querier.md), [design-cpg.md](design-cpg.md), [design-joern.md](design-joern.md).

## Entities

- **[Storage](glossary-graph.md#storage):** one graph; exists from creation until the caller drops it; holds zero or more nodes and edges in a [base layer](glossary-graph.md#base-layer) and a [delta layer](glossary-graph.md#delta-layer).
- **Node:** one vertex of a storage, named by its [node identifier](glossary-graph.md#node-identifier); exists from its addition until its removal.
- **Edge:** one directed relation of a storage, named by its [edge identifier](glossary-graph.md#edge-identifier); exists from its addition until its removal or the removal of its source or its target.
- **[Property](glossary-graph.md#property):** one key-value pair of a node or an edge; exists while its node or edge exists.
- **[Node querier](glossary-graph.md#node-querier) and [edge querier](glossary-graph.md#edge-querier):** a view of one node or edge; created only for a node or edge the storage holds at that moment.
- **[Top file node](glossary-graph.md#top-file-node):** the file node of a CPG node; exists when the upward search reaches a node of type `File` or with the flag `TOPLEVEL_FILE`.
- **Graph file:** one CPG on disk in one [graph file format](glossary-formats.md#graph-file-format); a reader turns it into a new storage, and a writer turns a storage into a [flatgraph file](glossary-formats.md#flatgraph-file), a [JSON file](glossary-formats.md#json-file) or a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair).
- **[Joern schema](glossary-formats.md#joern-schema):** the node labels, properties, [property types](glossary-formats.md#property-type), [property quantities](glossary-formats.md#property-quantity), property defaults, edge types and edge properties of one Joern version; fixed for the life of the process.

## Relations

| Relation | Direction | Cardinality | Meaning |
|----------|-----------|-------------|---------|
| source | edge → [source](glossary-graph.md#source) | each edge has exactly 1 | the node the relation starts at |
| target | edge → [target](glossary-graph.md#target) | each edge has exactly 1 | the node the relation ends at |
| edge type | edge → [edge type](glossary-graph.md#edge-type) | each edge has exactly 1 | the kind of relation |
| edge key | edge → [edge key](glossary-graph.md#edge-key) | each edge has exactly 1 | the position of the edge among its [parallel edges](glossary-graph.md#parallel-edge) |
| property | node or edge → property | 0..n per node or edge, one per key | data attached to the element |
| node label | node → [node label](glossary-graph.md#node-label) | 0..1 per node; exactly 1 for a node read from a Joern graph file format | the category of code element that Joern gives the node, stored as the property `label` |
| `PARENT_OF` | parent node → child node | 0..n children per node | abstract syntax tree containment |
| `FLOWS_TO` | node → node | 0..n per node | a value flows from the source to the target |
| `CALL` | `CALL` node → `METHOD` node | 0..n per call site | the call site may invoke the method (Joern call graph) |
| top file node | node → node | 0..1 per node | the file the node belongs to |

## Invariants

- Every node identifier, every source, target and edge type of an edge identifier, and every property key is a string; every edge key is a non-negative integer, with no upper bound.
- An edge key is given as a non-negative integer, a string of one or more ASCII decimal digits `0`–`9` of any length, or another object whose `__index__` gives a non-negative integer. Booleans and floating-point numbers are refused regardless of value. An edge identifier is given as a tuple of three or four items. A refused edge key or edge identifier is an error and changes nothing.
- A storage holds at most one node per node identifier.
- A storage holds at most one edge per edge identifier. A reader of a graph file format that states no edge keys gives the edges with the same source, target and edge type the edge keys `0`, `1`, … without a gap, ordered as the graph file lists them. A reader of a format that states edge keys, the JSON file and the phpjoern edge CSV file, keeps each stated edge key as stated. An edge identifier given without an edge key names edge key `0`.
- An edge added without an edge key holds the smallest edge key that no edge with the same source, target and edge type held when it was added, so such an addition always adds an edge. An edge added under an edge key holds that key; when the storage already holds an edge with that edge identifier, the storage stays unchanged and the addition names the held edge.
- Removing an edge leaves the edge keys of the other edges unchanged.
- The source and the target of every edge are nodes of the storage; adding an edge whose source or target is not a node fails and leaves the storage unchanged.
- A storage is unchanged by the addition of a node that it holds and by the removal of a node or an edge that it does not hold; the result of each addition and removal tells whether the storage changed.
- Reading or writing a property of a node or an edge that the storage does not hold fails. Reading a property key that the node or edge lacks gives no value.
- The outgoing edges of a node are edges of the storage whose source is that node; its incoming edges are edges of the storage whose target is that node. A self-loop is one outgoing edge and one incoming edge of its node.
- A read through the storage interface returns the merged state: the base layer with every change of the delta layer applied in the order the changes were made.
- A node querier names a node that the storage held when the querier was created; an edge querier names an edge that the storage held when the querier was created. A graph querier accepts a node querier only if both refer to the same storage.
- A node is its own top file node when its `type` property is `File` or its `flags` include `TOPLEVEL_FILE`.
- A storage passes the Joern schema check when every node has a `label` property that names a schema node label, every other property key of a node is a property of that node label in the schema with a value of its property type (a list of such values for a property of property quantity `MULTI`) and every value of property type `INT` within the signed 32-bit range, every node holds each property of property quantity `ONE` of its node label for which the schema gives no default, every edge type is a schema edge type, and every edge property key is the property key the schema gives that edge type with a string value.

## Cross-Structure Contracts

**Shared rules for Joern graph file formats → storage**

- A Joern node becomes one node; its node label becomes the property `label`; each Joern node property becomes a property under the key the Joern schema gives it: an uppercase key for a value property, and the lowercase keys `evidence`, `keyValuePairs`, `node` and `tag` for the reference properties.
- A Joern edge becomes one edge whose edge type is the label of the Joern edge. The single Joern edge property becomes the edge property under the property key the Joern schema gives it (`VARIABLE` for `REACHING_DEF`), whatever key the file uses for it.
- A property of property quantity `MULTI` becomes a list in file order, also when it holds one value or none; every other property becomes a single value, and a property the node lacks is absent from its property dictionary. A property the schema does not list becomes a list when a node of the file holds more than one value for it, and a single value otherwise.
- Decimal text read as an integer uses only ASCII digits `0`–`9`. A property of property type `INT` becomes an integer, one of `BOOL` a boolean and one of `STRING` a string; a property of property type `REF` becomes the node identifier of the node it refers to.

**Flatgraph file ↔ storage** (Joern 4 and later, `cpg.bin`)

- The file starts with the 8 bytes `FLT GRPH`, followed by a little-endian 64-bit offset of a UTF-8 JSON manifest that ends the file. The manifest lists the node labels in the order of their [node kinds](glossary-formats.md#node-kind) with their node count and deleted positions, and one entry per (node label, property key) and per (node label, edge type, direction) that the file holds. Each entry points to zstd-compressed little-endian arrays: a count array with one count per node position, and a value array or neighbor array that concatenates the values of the nodes in position order.
- A node at position `seq` of node kind `kind` has as its node identifier the decimal text of `kind << 32 | seq`; a position listed as deleted yields no node.
- A string value is an index into the string pool of the file; `-1` and the entries past the counted values carry no value.
- Every edge is read from its outgoing entry; the edge key of each edge follows the order of the neighbor array. The incoming entry repeats the edges and gives their order at the target: the incoming edges of a node are its edges of each incoming entry in neighbor array order, entry after entry in manifest order, and the edges with the same source, target and edge type take their places in edge key order. The edge property value of an edge comes from its outgoing entry. Joern writes the same value into the incoming entry; a file whose incoming entry holds another value reads with the value of the outgoing entry, and writing it back puts that value into both entries.
- Writing produces a file of the same layout that Joern 4 loads with `importCpg`. A node whose identifier parses as `kind << 32 | seq` with `kind` equal to the node kind of its node label keeps its identifier; every other node gets the next free position of its node kind, and the writer returns the map from each old node identifier to its new one. Positions without a node are listed as deleted. Each edge is written to the outgoing entry of its source and the incoming entry of its target; the incoming entry of a node lists its incoming edges of that edge type in storage order, and the edges with the same source, target and edge type take their places in edge key order. A property of property quantity `ONE` that the node lacks is written as the schema default.
- Reading a written file yields the storage that was written, under the returned node identifier map, with the schema defaults added, and with three differences the file layout forces, since it holds no edge keys, holds the incoming edges of a node in one entry per edge type, and a count of `0` cannot tell an empty list from a missing property:
  - The incoming edges of each node come back grouped by edge type in schema order, each group in its storage order, with the edges of the same source, target and edge type in edge key order.
  - The edges with the same source, target and edge type keep their edge keys when those keys are `0` to `n - 1`; otherwise they are renumbered `0` to `n - 1` in edge key order.
  - A property of property quantity `MULTI` that a node lacks reads back as `[]` when another node of its node label holds a value for it, and an empty list reads back as absent when no node of its node label holds a value for it.

**OverflowDB file → storage** (Joern 2 and earlier, `cpg.bin`)

- The file is an H2 MVStore file whose map `nodes` holds one MessagePack record per node: node identifier, label, properties, then the outgoing and incoming edges grouped by edge type, each edge with its adjacent node identifier and edge properties. String labels and property keys are indices into the map `stringToIntMappings`.
- A node has as its node identifier the decimal text of its OverflowDB identifier.
- A property of property quantity `ONE` that the record lacks takes the schema default, since OverflowDB stores no value equal to the default.
- Every edge is read from the outgoing edges of its source; the edge key follows their order.
- The incoming edges of a node follow the incoming edges of its record, edge type after edge type in record order, and the edges with the same source, target and edge type take their places in edge key order.

**neo4jcsv folder → storage** (`joern-export --format neo4jcsv`)

- The folder holds one header file and one data file per node label and per edge type, and at least one node header file `nodes_<label>_header.csv`; a folder without one is an error. A node header names `:ID`, `:LABEL` and the property columns as `NAME:type`, where `type` is `int`, `boolean`, `string` or a list type `string[]`; an edge header names `:START_ID`, `:END_ID`, `:TYPE` and the edge property column.
- A list cell separates its values with `;`. An empty node property cell means the property is absent, except for a property of property quantity `ONE`, which takes the schema default. An empty edge property cell of a `string` column is the empty string, since Joern writes the edge property of every edge of its edge type.
- A node identifier is the `:ID` cell; it equals the flatgraph node identifier of the same node.

**GraphML file → storage** (`joern-export --format graphml`)

- The file is one GraphML document whose `<key>` elements declare `labelV`, `labelE`, `node__<LABEL>__<PROP>` with an `attr.type` of `string`, `int` or `boolean`, and the edge property key.
- An empty `<data>` element is the empty string.
- Joern omits the properties of property quantity `MULTI` from this format; a storage read from it lacks them.

**GraphSON file → storage** (`joern-export --format graphson`)

- The file is one GraphSON 3 document `{"@type": "tinker:graph", "@value": {"vertices": [...], "edges": [...]}}`. A vertex has `id`, `label` and `properties`, where each property holds a `g:List` of typed values; an edge has `id`, `label`, `outV`, `inV` and `properties`.
- Typed values `g:Int32` and `g:Int64` become integers; untyped JSON values keep their JSON type.

**phpjoern node CSV file → storage**

- The file is UTF-8, tab-separated, with a header row that names the column `id:int` or `id`. A file without a header row, or whose header row names neither column, is an error.
- Every row holds as many cells as the header row; a row with fewer or more cells is an error. A line without any character is no row.
- Each row takes its node identifier from `id:int`, or from `id` when the header row lacks `id:int`. An empty cell in the selected column is an error.
- Every column of the row, the identifier column included, becomes a property of the node with the column header as key and the cell text as value.
- A second row with the same node identifier adds no node; its columns overwrite the properties of the same keys.

**phpjoern edge CSV file → storage**

- The file is UTF-8, tab-separated, with a header row that names a source column `start` or `start:str`, a target column `end` or `end:str` and an edge type column `type` or `type:str`. A file without a header row, or whose header row lacks one of the three, is an error.
- Every row holds as many cells as the header row; a row with fewer or more cells is an error. A line without any character is no row.
- Each row names the source, target and edge type under `start`, `end` and `type`. When the header row lacks a plain column, its `:str` form supplies that part. An empty source or target cell in the selected columns is an error.
- A source or target that no node row created becomes a node with no properties.
- A row with a non-empty cell under `key:int` takes that integer as its edge key; every other row takes edge key `0`. The cell holds ASCII decimal digits only, of any count; any other non-empty `key:int` cell is an error.
- Every column of the row except `key:int` becomes a property of the edge; a second row with the same source, target, edge type and edge key adds no edge and overwrites the properties of the same keys.

**Storage → phpjoern CSV pair**

- Both files are UTF-8 and tab-separated, with a header row; a cell that holds a tab, a newline or a double quote is enclosed in double quotes, with each double quote doubled, so that the reader above reads the original text back.
- The node file has one row per node, in the order the storage lists its nodes. Its first column is `id:int` and holds the node identifier; the other columns are the remaining node property keys, in the order the nodes first hold them.
- The edge file has one row per edge, in the order the storage lists its edges. Its first columns are `start`, `end` and `type` and hold the source, target and edge type; the column `key:int` follows and holds the edge key only when some edge has an edge key other than `0` or a property `key:int`; the other columns are the remaining edge property keys, in the order the edges first hold them.
- A string value is written as is; an integer, a floating-point number or a boolean as its text; any other value as its JSON text; an absent property or a null value as an empty cell.
- An empty node identifier is an error before either file is opened. A node property `id:int`, or an edge property `start`, `end`, `type` or `key:int`, whose value is not null and whose text differs from the identifier part its column holds is an error, and so is a value that is not JSON-serializable; both are reported before either file is opened.
- Reading the pair back gives the same nodes, edges and edge keys. Every property value comes back as text, an absent property of a node or edge comes back as an empty string when another node or edge of its file holds that key, and each node gains the property `id:int` and each edge the properties `start`, `end` and `type`.

**Storage ↔ [JSON file](glossary-formats.md#json-file)**

- The file is UTF-8 JSON with the two top-level keys `"nodes"` and `"edges"` and the optional top-level key `"incoming"`.
- `"nodes"` maps each node identifier to an object of its properties.
- `"edges"` is an array of objects with keys `"from"`, `"to"`, `"type"`, each a string or a JSON integer that is read as its decimal text, an optional `"key"` (the edge key) and an optional `"props"` object of edge properties. A `"key"` is a non-negative JSON integer of any size or a string of one or more ASCII decimal digits. Any other non-null value, including a number with a fraction or an exponent, is an error. An edge object without `"key"`, or with `"key": null`, states no edge key.
- Reading keeps every stated edge key. The edge objects that state no edge key take their edge keys in `"edges"` order: each takes the smallest edge key that no edge object of the file with the same source, target and edge type states and that no earlier edge object took.
- `"incoming"` maps a node identifier to an array of `[edge type, source node identifier]` pairs, one per incoming edge it names, in the order of the incoming edges of that node; each pair is an array of two items, each a string or a JSON integer that is read as its decimal text.
- Property values are JSON-serializable.
- Example: `{"nodes": {"1": {"name": "a"}, "2": {}}, "edges": [{"from": "1", "to": "2", "type": "CONNECTS", "key": 0, "props": {}}]}`.
- Reading a file gives a new storage; an invalid file raises an error and gives no storage. A file is invalid when it is not UTF-8 text, is not JSON, nests its values deeper than the JSON decoder of Python reads, or holds a value of another JSON type than this layout states at that place: `null` in place of an object, an array in place of an object, a boolean in place of a string. An edge whose `"from"` or `"to"` names no entry of `"nodes"` creates that node with no properties.
- Reading gives the incoming edges of a node in this order: first the edges its `"incoming"` pairs name, in pair order, where the k-th pair of one source and edge type names the k-th such edge in `"edges"` order; then its other incoming edges ordered by the position of their source in `"nodes"`, edges of one source in `"edges"` order. A pair that names a node no entry of `"nodes"` or `"edges"` names is an error, and so is a pair without an edge left to name.
- Writing lists in `"incoming"` the incoming edges of each node whose incoming order differs from the order reading gives without its pairs, and leaves the key out when no node differs. Reading a written file gives each node its incoming order back, with the edges of the same source, target and edge type in `"edges"` order.
