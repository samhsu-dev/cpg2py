# Graph File Format Design

[Format detection](glossary-formats.md#format-detection), the readers of every [graph file format](glossary-formats.md#graph-file-format), the [Joern schema](glossary-formats.md#joern-schema) and the flatgraph writer. File layouts and their mapping to a storage: [model.md](model.md) Cross-Structure Contracts. The storage they fill and read: [design-storage.md](design-storage.md); the `GraphBuilder` the readers fill: [design-storage-base-layer.md](design-storage-base-layer.md).

## Design Overview

- **Classes**: `GraphFormat`, `JoernSchema`, `PropertySpec`, `PropertyType`, `PropertyQuantity`, `FlatgraphWriter`
- **Relationships**: `detect_format` returns a `GraphFormat`; `read_graph` selects the reader module of a `GraphFormat`; every reader fills a `GraphBuilder` and returns its `GraphBase`; `JoernSchema` contains one `PropertySpec` per (node label, property); `FlatgraphWriter` reads a `Storage` and a `JoernSchema`; `load_storage`, `save_flatgraph` and `load_joern_graph` call these; `load_storage` and `save_json` read and write the [JSON file](glossary-formats.md#json-file).
- **Abstract**: none; each reader is a module function `read(path: Path, schema: JoernSchema) -> GraphBase`.
- **Exceptions**: `FormatError` extends `CpgError` and the built-in `ValueError`, raised by `detect_format` and by every reader, the JSON reader and the phpjoern CSV reader included, for a file that breaks the layout of its format; `SchemaError` extends `CpgError`, raised by `JoernSchema.check`, `JoernSchema.from_json` and `save_flatgraph`; `save_json` raises `TypeError`, and every function that opens a file raises `OSError`.
- **Dependency roles**: Data holders: `PropertySpec`, `GraphFormat`, `PropertyType`, `PropertyQuantity`. Schema: `JoernSchema`. Codecs: `cpg2py._formats._zstd`, and `_lzf`, `_msgpack`, `_mvstore` of the `cpg2py._formats.overflowdb` package. Readers: the `overflowdb` package, the `flatgraph`, `neo4jcsv`, `graphml`, `graphson` modules, and the JSON reader of `src/cpg2py/_json_file.py`. Writers: `FlatgraphWriter`, `save_json`. Orchestrators: `load_storage`, `save_flatgraph`. The phpjoern CSV reader and `save_tsv` are specified in [design-cpg.md](design-cpg.md).

Module layout: `src/cpg2py/_loaders.py` holds `load_storage`, `save_json`, `save_flatgraph` and the functions of [design-cpg.md](design-cpg.md) for the phpjoern CSV pair, over the reader and writer of the JSON file in `src/cpg2py/_json_file.py` and of the phpjoern CSV pair in `src/cpg2py/_phpjoern_csv.py`; `src/cpg2py/_csv_cells.py` holds the cell length limit that the phpjoern CSV reader and the neo4jcsv reader set while they read; `src/cpg2py/_json_values.py` holds the conversion of the `ValueError` of the `json` module into `TypeError`, which the writers of the JSON file and of the phpjoern CSV pair share; `src/cpg2py/_decimal.py` holds the shared ASCII decimal digit check for integer text in graph file formats and the conversion of unsigned ASCII decimal text of any length to `int`, which the accessors of `CpgNode` and `CpgEdge`, the flatgraph writer, the JSON reader and the edge key check share, and the text that stands for a value whose decimal text Python refuses to write, which the schema check and `EdgeNotFoundError` share; `src/cpg2py/_formats/` holds `__init__.py` (`GraphFormat`, `detect_format`, `read_graph`), `schema.py` with the bundled `schema-4.0.655.json`, `_schema_property.py` (`PropertyType`, `PropertyQuantity`, `PropertySpec` and the check of a property value against them) and `_schema_reading.py` (the conversion of what breaks a schema file into `SchemaError`), `_conversion.py` (the context manager that this conversion and the conversion into `FormatError` of `_export.py` share), `_zstd.py`, `flatgraph.py` (reader) with `_flatgraph_file.py` (the file layout and its arrays), `_flatgraph_writer.py` (`FlatgraphWriter`) and `_flatgraph_body.py` (the bytes of a file under construction), `overflowdb/`, `neo4jcsv.py`, `graphml.py` and `graphson.py`, and `_export.py`, which holds what these three readers and the OverflowDB reader share.

The package `src/cpg2py/_formats/overflowdb/` exports `read` from `_reader.py` and the file signature `MAGIC` from `_mvstore.py` for format detection. The MVStore reader in `_mvstore.py` uses the key and value decoders in `_mvstore_values.py` and the LZF decoder in `_lzf.py`. The OverflowDB reader uses `_msgpack.py` to decode node records and converts `DecodeError` from `_exceptions.py` into `FormatError`.

## Class / Type Specifications

### GraphFormat

- **Responsibility**: names one graph file format.
- **Members** (`str` enum, value in parentheses): `FLATGRAPH` (`"flatgraph"`), `OVERFLOWDB` (`"overflowdb"`), `NEO4J_CSV` (`"neo4jcsv"`), `GRAPHML` (`"graphml"`), `GRAPHSON` (`"graphson"`), `JSON` (`"json"`), `PHPJOERN_CSV` (`"phpjoern-csv"`).

### PropertyType and PropertyQuantity

- **`PropertyType`** (`str` enum): the [property type](glossary-formats.md#property-type) `INT`, `STRING`, `BOOL`, `REF`; the Python value type is `int` (not `bool`) within the signed 32-bit range, `str`, `bool` and a node identifier `str`.
- **`PropertyQuantity`** (`str` enum): the [property quantity](glossary-formats.md#property-quantity) `ONE` (single value, required), `OPTION` (single value, may be absent), `MULTI` (list value).

### PropertySpec

- **Responsibility**: the property type and property quantity of one property of one node label.
- **Fields**: `type: PropertyType`, `quantity: PropertyQuantity`; frozen.

### JoernSchema

- **Responsibility**: answers which node labels, properties, edge types and edge properties one Joern version accepts, and checks a storage against them.
- **State**: `version: str`; `node_labels: tuple[str, ...]` in [node kind](glossary-formats.md#node-kind) order; the `PropertySpec` per node label and property; `edge_types: tuple[str, ...]`; the edge property key per edge type; the default value per property. A schema is read-only: `version`, `node_labels` and `edge_types` refuse assignment, and every mapping the schema returns is a read-only view.
- **`bundled() -> JoernSchema`** (class method)
  - **Behavior:** loads the schema file shipped in the package, read with `importlib.resources`; the result is cached.
  - **Output:** the schema of Joern 4.0.655.
- **`from_json(path: Path | str) -> JoernSchema`** (class method)
  - **Behavior:** loads a schema file, named by a `Path` or by its text, written by the schema dump script in the layout `{"version": str, "nodes": {LABEL: {PROP: {"type", "quantity"}}}, "edges": {LABEL: {"property": name | null}}, "defaults": {PROP: value}}`.
  - **Errors:** `SchemaError` when the file is not JSON, a key is missing, the name of a property type or property quantity is unknown or a value has another type than the layout states; `OSError` when the file cannot be read.
- **`kind(label: str) -> int`**
  - **Output:** the node kind of `label`, its position in `node_labels`.
  - **Errors:** `SchemaError` for an unknown label.
- **`property(label: str, name: str) -> PropertySpec | None`**
  - **Output:** the spec, or `None` when the label lacks the property.
- **`edge_property(edge_type: str) -> str | None`**
  - **Output:** the edge property key of the edge type, or `None`.
- **`default(name: str) -> Any`**
  - **Output:** the default of the property, or `None` when Joern defines none.
- **`check(storage: Storage, limit: int = 20) -> None`**
  - **Behavior:** checks every node and edge under the Joern schema check rule of [model.md](model.md) Invariants, collecting at most `limit` problems: those of each node in storage order, the properties it holds before the properties it lacks, then those of each edge. That rule requires a string value of every edge property, since the only edge property of Joern 4.0.655, `VARIABLE`, is a string. A property of property quantity `ONE` without a schema default, which a node must hold, is one whose `default(name)` is `None`; in Joern 4.0.655 these are `node` and `tag` of `TAG_NODE_PAIR`.
  - **Input:** `storage`, left unchanged; `limit`, a positive `int` that is no `bool`.
  - **Errors:** `ValueError` for any other `limit`, raised before anything is checked, for an empty storage too; `SchemaError` whose `problems` list names each problem with its node identifier or edge identifier.

### FlatgraphWriter

- **Responsibility**: turns a storage that passed `JoernSchema.check` into the bytes of a [flatgraph file](glossary-formats.md#flatgraph-file).
- **State** (private): the storage, the schema, the position assignment and the string pool under construction.
- **`write(path: Path) -> dict[str, str]`**
  - **Behavior:**
    1. Assigns positions: groups nodes by the node kind of their `label`; a node whose identifier parses as `kind << 32 | seq` with that node kind keeps `seq`; the other nodes of the node kind take the positions after the largest kept one, in [storage order](glossary-graph.md#storage-order). The node count of a node kind is its largest position plus one; positions without a node are its deleted positions.
    2. Writes one property entry per (node label, property) that at least one node holds with at least one value, and per `PropertyQuantity.ONE` property with a schema default of each node label that has a node: a count array of node count + 1 entries (the last `0`), and a value array of exactly the counted values in position order. A string value goes through the string pool, a reference value becomes the 64-bit identifier of its target. A `PropertyQuantity.ONE` property a node lacks is written as the schema default; the Joern schema check leaves no node that lacks one without a schema default.
    3. Writes, per (node label, edge type, direction) that at least one edge uses, a count array and a neighbor array: the outgoing entry of each source lists its edges in storage order, except that the edges with the same source, target and edge type take their places in edge key order; the incoming entry of each target lists its edges of that edge type in the order of `Storage.in_edges`, with the same exception for edges with the same source, target and edge type. An edge type with an edge property writes its value array in the same order, with the schema default of the edge property (`"<empty>"` for `VARIABLE`) for an edge without the property, and the string index `-1` when the schema has no default.
    4. Writes the string pool, then the manifest with `version` `0`, the 8-byte offset of the manifest after `FLT GRPH`, into a temporary file in the target directory, and renames it onto `path`.
  - **Input:** `path`, the target file. The writer relies on the storage passing `JoernSchema.check` and does not check it again.
  - **Output:** the map from each node identifier that changed to its new identifier.
  - **Errors:** `ValueError` when a schema default read as an integer contains a non-ASCII digit or other invalid text. `OSError` when the file cannot be written. Both leave `path` unchanged.

## Function Specifications

- **`detect_format(path: Path) -> GraphFormat`** (`cpg2py._formats`) — Responsibility: names the graph file format of a path.
  - **Behavior:** for a folder: `PHPJOERN_CSV` when it holds `nodes.csv` and `rels.csv`; `NEO4J_CSV` when it holds a file named `nodes_<label>_header.csv`; otherwise the format of its only file named `export.xml` or `export.json`. For a file, by its first bytes: `FLT GRPH` → `FLATGRAPH`; `H:2,` → `OVERFLOWDB`; `<` after optional whitespace and a `<graphml` element within the first 4096 bytes → `GRAPHML`; `{` after optional whitespace → `GRAPHSON` when the first key of that top-level object, complete within the first 4096 bytes, is `"@value"` or `"@type"`, the two keys of a GraphSON document, otherwise `JSON`. Text inside the object, such as a property value `"tinker:graph"`, does not change the format; Joern writes the `"@value"` member first.
  - **Input:** `path`, a file or folder.
  - **Output:** the format.
  - **Errors:** `FormatError` when no rule matches; `OSError` when the path cannot be read.
- **`read_graph(path: Path, fmt: GraphFormat | str, schema: JoernSchema) -> GraphBase`** (`cpg2py._formats`) — Responsibility: runs the reader of a format.
  - **Behavior:** calls `read` of the module for `fmt`, a `GraphFormat` or its value; a folder given as `GRAPHML` is read from its file `export.xml`, and a folder given as `GRAPHSON` from its file `export.json`; for `JSON` and `PHPJOERN_CSV` it reports `FormatError`, since `load_storage` reads those with the JSON reader and the phpjoern CSV reader of its own module.
  - **Errors:** `FormatError` when the file breaks the layout of its format; `ValueError` for a format name that no `GraphFormat` has; `OSError` when it cannot be read.
- **Reader `read(path: Path, schema: JoernSchema) -> GraphBase`** (defined in `flatgraph`, `overflowdb._reader`, `neo4jcsv`, `graphml` and `graphson`) — Responsibility: maps one file of its format to a base layer under [model.md](model.md) Cross-Structure Contracts.
  - **Behavior:** decodes the file, adds every node with its `label` and properties to a `GraphBuilder`, then every edge from its outgoing side, and freezes the builder; the flatgraph reader records the order of each incoming entry, and the OverflowDB reader the order of the incoming edges of each edge type of a record, with `GraphBuilder.add_in_edges` before it freezes, and neither keeps the edge property values of the incoming side. A property value list follows `schema.property(label, name)`; a property the schema lacks follows the rule for a property the schema does not list in [model.md](model.md) "Shared rules for Joern graph file formats → storage". The neo4jcsv reader for an empty cell and the OverflowDB reader for a property the record lacks take the schema default when the property has property quantity `ONE`, and no value otherwise. The edge property of an edge type the schema lacks gets the key `PROPERTY`. An edge that holds more than one edge property breaks the layout of its format.
  - **Errors:** `FormatError` naming the file and the broken element.
- **`load_storage(path: Path | str, graph_format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> Storage`** (`cpg2py`) — Responsibility: reads any graph file format into a new storage.
  - **Behavior:** takes `graph_format`, or `detect_format(path)` when it is `None`. `JSON` goes through the JSON reader: it reads the file into a new `GraphBuilder` under [model.md](model.md) Cross-Structure Contracts "Storage ↔ JSON file"; an edge whose source or target has no node entry creates that node with no properties; an edge object with a `"key"` that is not `null` keeps that edge key, which the reader takes through the edge key check of [design-storage.md](design-storage.md), and an edge object without one gets its edge key from `GraphBuilder.freeze`; a JSON integer of more decimal digits than `sys.get_int_max_str_digits()`, an edge key or a property value, makes the reader parse the file a second time with the conversion of `src/cpg2py/_decimal.py` for every integer; the pairs of each `"incoming"` entry go to `GraphBuilder.add_in_edges`, one call per run of pairs of one edge type, so that the named edges come first in pair order. `PHPJOERN_CSV` reads `nodes.csv` and `rels.csv` of the folder with the phpjoern CSV reader `load_cpg_graph` uses ([design-cpg.md](design-cpg.md)). The other formats go through `read_graph` with `schema` or `JoernSchema.bundled()`, and the base layer becomes a new `Storage`.
  - **Input:** `path`, the graph file or folder; `graph_format`, a `GraphFormat` or its value; `schema`, the Joern schema of the reader, which the JSON reader and the phpjoern CSV reader do not use.
  - **Output:** the storage.
  - **Errors:** `FormatError` when no format is detected or the file breaks its layout; `OSError` when the path cannot be read; `ValueError` for an unknown format name. A JSON file breaks its layout, with `FormatError` naming the file and the broken element, when it is not UTF-8 text, is not JSON or nests deeper than `json.load` reads; when its top-level value is no object or lacks `"nodes"` or `"edges"`; when `"nodes"` is no object or the value of a node is no object; when `"edges"` is no array, an edge is no object, lacks `"from"`, `"to"` or `"type"`, holds one of the three as anything but a string or an integer, or holds a `"props"` that is no object; when the edge key check refuses a `"key"` (including any number with a fraction or an exponent) or two edge objects state the same edge identifier; and when `"incoming"` is no object, one of its values is no array of two-item arrays of strings or integers, or a pair names a node that no entry of `"nodes"` or `"edges"` names or has no edge left to name. A phpjoern CSV pair breaks its layout as `load_cpg_graph` lists ([design-cpg.md](design-cpg.md)).
- **`save_json(storage: Storage, path: Path | str) -> None`** (`cpg2py`) — Responsibility: writes a storage as a JSON file that `load_storage` reads back.
  - **Behavior:** writes the merged state as UTF-8 JSON with two-space indentation and non-ASCII characters unescaped, in the layout of [model.md](model.md) Cross-Structure Contracts; every edge object carries `"key"` and `"props"`. The top-level `"incoming"` key lists the `[edge type, source]` pairs of each node whose incoming order differs from the order the JSON reader gives from `"nodes"` and `"edges"` alone; the key is left out when no node differs.
  - **Input:** `storage`, the graph, left unchanged; `path`, the file to write, replaced if present.
  - **Output:** none.
  - **Errors:** `OSError` when the file cannot be written; `TypeError` when a property value is not JSON-serializable.
- **`save_flatgraph(storage: Storage, path: Path | str, *, schema: JoernSchema | None = None) -> dict[str, str]`** (`cpg2py`) — Responsibility: writes a storage to a flatgraph file that Joern 4 loads.
  - **Behavior:** runs `schema.check(storage)` with `schema` or `JoernSchema.bundled()`, then `FlatgraphWriter(storage, schema).write(path)`.
  - **Input:** `storage`, the graph, which `save_flatgraph` leaves unchanged; `path`, the file to write, replaced when it exists; `schema`, the Joern schema, passed by keyword, or `None` for `JoernSchema.bundled()`.
  - **Output:** the map of changed node identifiers.
  - **Errors:** `SchemaError` when the storage fails the schema check. The writer can raise `ValueError` for invalid integer text in a schema default or `OSError` when writing fails.
- **`_zstd.decompress(data: bytes, size: int) -> bytes`** and **`_zstd.compress(data: bytes) -> bytes`** (`cpg2py._formats._zstd`) — Responsibility: decompress and compress one zstd frame. Both call the standard library module `compression.zstd` on Python 3.14 and later, and the package `zstandard` on earlier Python versions.
  - **Errors:** `FormatError` when the data is not a zstd frame or decompresses to a size other than `size`.

## Exception / Error Types

- **`FormatError(path: str, message: str)`** — a path matches no graph file format, or a file breaks the layout of its format; it extends `CpgError` and `ValueError`; attributes `path`, the file or folder, and `message`, which names the broken element.
- **`SchemaError(problems: list[str])`** — one exception type with two uses: a storage breaks the Joern schema (it fails the Joern schema check, or `kind` is asked for a node label the schema lacks), or a schema file is malformed; attribute `problems`, one text per problem.
- `ValueError` — `load_storage` or `read_graph` is given a format name that no `GraphFormat` has.
- `TypeError` — `save_json` meets a property value that is not JSON-serializable.
- `OSError` — a file cannot be read or written.

## Caller Examples

```python
from cpg2py import FormatError, SchemaError, load_storage, save_flatgraph

storage = load_storage("out/cpg.bin")  # flatgraph or OverflowDB, detected
call, method = "30064784015", "107374182400"
storage.add_edge(call, method, "CALL")
try:
    renamed = save_flatgraph(storage, "out/cpg.bin")
    print(renamed)  # {} when every node keeps its identifier
except SchemaError as error:
    print(error.problems)

try:
    load_storage("notes.txt")
except FormatError as error:
    print(error.path)
```

## Open Gaps

- Which source and target node labels does Joern allow for each edge type? The schema dump holds no such list, so `JoernSchema.check` accepts every pair and Joern decides at load time.
- Does Joern load a file whose deleted positions hold no value for a `PropertyQuantity.ONE` property? The writer gives absent positions no count.
- Resource risk: `FlatgraphWriter` gives a node kind as many positions as the largest kept `seq` plus one, so one kept identifier `kind << 32 | seq` with a large `seq` makes it allocate and write every position before it; time, memory and file size grow linearly with that `seq`. Joern 4 reads a node count as a 32-bit integer, so a `seq` of 2³¹ or more also gives a file Joern cannot load. Should a kept `seq` be bounded, and by what rule?
- Performance risk: every reader holds the whole file in memory while it decodes, so peak memory grows with the file size, and no reader bounds the size of the file it accepts.
- How does the OverflowDB reader read a list element stored as value type 10 with a nil value (a null element)? The reader raises `FormatError` for value type 10, and neither OverflowDB sample holds one.
- Where do the incoming edges go of an OverflowDB record whose incoming lists name fewer edges than the node has? `GraphBuilder` places the unnamed ones after the named ones in edge index order; no sentence of [model.md](model.md) decides it, and neither OverflowDB sample holds such a record.
