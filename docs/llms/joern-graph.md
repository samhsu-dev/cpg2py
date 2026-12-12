# Joern graph

> Reads any Joern graph file format into a `Storage`, queries it through `JoernGraph`, `JoernNode` and `JoernEdge`, and saves it as a Joern 4 flatgraph file.

## Quick Start

```python
from cpg2py import load_joern_graph

graph = load_joern_graph("cpg.bin")  # the CPG of tests/data/tiny-src
greet = next(c for c in graph.calls() if c.name == "greet")
print(greet.code, [m.full_name for m in graph.callees(greet)])
run = next(m for m in graph.methods() if m.full_name == "run")
graph.add_call_edge(greet, run)
changed = graph.save("cpg.bin")
```

## API

Constructors and writer:

- **`load_storage(path: Path | str, graph_format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> Storage`** — Reads a graph file or folder into a new storage; detects the graph file format when `graph_format` is `None`. Raises `FormatError`, which is a `ValueError`, when no format matches or the file breaks the layout of its format, the JSON file on [Storage](storage.md) and the phpjoern CSV pair on [CPG graph](cpg-graph.md) included; `ValueError` for a format name no `GraphFormat` has; and `OSError` when the path cannot be read.
- **`load_joern_graph(path: Path | str, graph_format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> JoernGraph`** — Reads the file with `load_storage` and returns a `JoernGraph` that keeps `schema`. Raises what `load_storage` raises.
- **`JoernGraph(storage: Storage, *, schema: JoernSchema | None = None)`** — Wraps an existing `Storage`; the property `schema` gives the schema, `JoernSchema.bundled()` when none was passed.
- **`save_flatgraph(storage: Storage, path: Path | str, *, schema: JoernSchema | None = None) -> dict[str, str]`** — Writes the storage as a flatgraph file that Joern 4 loads, replacing `path`, and returns the map from each changed node identifier to its new one. Raises `SchemaError` before writing when a node or edge breaks the Joern schema, `ValueError` for invalid integer text in a schema default (including non-ASCII digits), and `OSError` when the file cannot be written.
- **`GraphFormat`** — Enum of graph file formats: `FLATGRAPH` (`"flatgraph"`), `OVERFLOWDB` (`"overflowdb"`), `NEO4J_CSV` (`"neo4jcsv"`), `GRAPHML` (`"graphml"`), `GRAPHSON` (`"graphson"`), `JSON` (`"json"`), `PHPJOERN_CSV` (`"phpjoern-csv"`).
- **`JoernSchema.bundled() -> JoernSchema`** — The schema of Joern 4.0.655, the default of `load_storage` and `save_flatgraph`.
- **`JoernSchema.from_json(path: Path | str) -> JoernSchema`** — Loads another Joern version's schema file. Raises `SchemaError` when the file is malformed.
- **`JoernSchema.property(label: str, name: str) -> PropertySpec | None`** — The `PropertySpec` of a property of a node label, with the fields `type` (a `PropertyType`: `INT`, `STRING`, `BOOL` or `REF`) and `quantity` (a `PropertyQuantity`: `ONE`, `OPTION` or `MULTI`), or `None` when the node label lacks the property.

`JoernGraph` methods (also `nodes`, `first_node`, `edges`, `successors`, `predecessors`, `descendants`, `ancestors` of `GraphQuerier`):

- **`node(node_id: str) -> JoernNode`** — Returns the node. Raises `NodeNotFoundError` when it is absent.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> JoernEdge`** — Returns the edge. Raises `EdgeNotFoundError` when it is absent and `ValueError` when `key` is not an edge key.
- **`nodes_by_label(label: str) -> Iterable[JoernNode]`** — Yields the nodes of the node label in storage order.
- **`calls() -> Iterable[JoernNode]`** — Yields the `CALL` nodes.
- **`methods() -> Iterable[JoernNode]`** — Yields the `METHOD` nodes.
- **`callees(call: JoernNode) -> Iterable[JoernNode]`** — Yields the target of each outgoing `CALL` edge of the call site, each node once: the `METHOD` nodes it may invoke.
- **`callers(method: JoernNode) -> Iterable[JoernNode]`** — Yields the source of each incoming `CALL` edge of the method, each node once: the `CALL` nodes that may invoke it.
- **`add_call_edge(call: JoernNode, method: JoernNode) -> JoernEdge`** — Adds the edge `(call, method, "CALL", 0)` and returns it; when `CALL` edges between them exist, adds nothing and returns the one with the smallest edge key. Raises `ValueError` when `call` or `method` is a node of another storage than `graph.storage`, when `call` is not labelled `CALL` or when `method` is not labelled `METHOD`.
- **`save(path: Path | str) -> dict[str, str]`** — Writes the storage with `save_flatgraph(self.storage, path, schema=self.schema)` and returns its map. Raises what `save_flatgraph` raises.

`JoernNode` accessors (each `None` when the property is absent): `label` (property `label`), `name` (`NAME`), `full_name` (`FULL_NAME`), `method_full_name` (`METHOD_FULL_NAME`), `signature` (`SIGNATURE`), `code` (`CODE`), `filename` (`FILENAME`), `line_number` (`LINE_NUMBER`, `int`); plus `node_id`, `properties`, `get_property(name)`, `first_property(*names)`, `set_property(name, value)`, `set_properties(properties)`.

`JoernEdge` accessors: `variable` (property `VARIABLE` of a `REACHING_DEF` edge, else `None`); plus `edge_id`, `source_id`, `target_id`, `edge_type`, `edge_key`, `properties`, `get_property(name)`, `first_property(*names)`, `set_property(name, value)`, `set_properties(properties)`.

```python
from cpg2py import SchemaError, load_storage, save_flatgraph

storage = load_storage("export/", graph_format="neo4jcsv")
try:
    changed = save_flatgraph(storage, "cpg.bin")
except SchemaError as error:
    print(error.problems)
```

## Configuration

| `path` | Detected format |
|--------|-----------------|
| file starting with `FLT GRPH` | `FLATGRAPH` |
| file starting with `H:2,` | `OVERFLOWDB` |
| folder with `nodes.csv` and `rels.csv` | `PHPJOERN_CSV` |
| folder with a `nodes_<label>_header.csv` file | `NEO4J_CSV` |
| XML file with a `<graphml` element in its first 4096 bytes | `GRAPHML` |
| JSON file whose top-level object starts with the key `"@value"` or `"@type"` | `GRAPHSON` |
| other JSON file | `JSON` (the layout `save_json` writes) |
| folder holding exactly one of `export.xml` and `export.json` | the format of that file |

## Gotchas

- `callees`, `callers` and the inherited traversals raise `ValueError` at the call, before iteration, for a node querier from a different `Storage` object.
- Use ASCII digits `0`–`9` in decimal text for integer fields in graph files. Other digits raise `FormatError`.
- A node read from a Joern graph file format has the identifier `str(kind << 32 | seq)` and its node label in the property `label`.
- `CpgGraph.children` and `flows_to` follow the edge types `PARENT_OF` and `FLOWS_TO`, which no Joern graph file format holds, so they find no node on a Joern storage; use `JoernGraph` there.
- `copy.deepcopy(graph)` and a pickle round trip of a `JoernGraph` give a `JoernGraph` over a copy of its storage with a copy of its Joern schema; a change of the copy leaves the original as it is.
- `save_flatgraph` gives each added node, and each node whose identifier is not a position of its node label, a new identifier; translate stored identifiers through the returned map.
- `save_flatgraph` checks node labels, property keys, value types and edge properties against the schema; `SchemaError.problems` lists at most 20 problems.
- An added node lacking a property that every node of its node label holds is written with the schema default; where the schema gives none, as for `node` and `tag` of `TAG_NODE_PAIR`, `save_flatgraph` raises `SchemaError`.
- `save_flatgraph` raises `SchemaError` for a storage whose nodes lack the `label` property, such as one read from a phpjoern CSV pair.
