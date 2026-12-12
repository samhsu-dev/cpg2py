# Glossary: Graph File Formats

Routing file: [glossary.md](glossary.md).

## Graph files

### Graph file format
- **Definition:** A layout in which a tool stores a whole graph on disk, as one file or as a folder of files, that cpg2py reads into a storage.
- **Example:** `cpg.bin` written by Joern 4 → graph file format `flatgraph`.
- **Source:** `src/cpg2py/_formats/__init__.py` `GraphFormat`

### Flatgraph file
- **Is a:** Graph file format
- **Definition:** The binary CPG file of Joern 4 and later: the bytes `FLT GRPH`, then zstd-compressed arrays of counts, neighbors and property values per node label, and a JSON manifest that lists them.
- **Example:** `joern-parse src/` with Joern 4.0.655 → `cpg.bin` starting with `FLT GRPH`.
- **Source:** `src/cpg2py/_formats/flatgraph.py` `read`; `src/cpg2py/_formats/_flatgraph_writer.py` `FlatgraphWriter`

### OverflowDB file
- **Is a:** Graph file format
- **Definition:** The binary CPG file of Joern before version 4: an H2 MVStore file whose maps hold one MessagePack record per node with its properties and adjacent edges.
- **Example:** `joern-parse src/` with Joern 2.0.448 → `cpg.bin` starting with `H:2,block:`.
- **Source:** `src/cpg2py/_formats/overflowdb/_reader.py` `read`

### neo4jcsv folder
- **Is a:** Graph file format
- **Definition:** The output folder of `joern-export --format neo4jcsv`: per node label and per edge type a header file, a comma-separated data file and a Cypher import script.
- **Example:** `nodes_CALL_header.csv`, `nodes_CALL_data.csv`, `edges_CALL_header.csv` → one neo4jcsv folder.
- **Source:** `src/cpg2py/_formats/neo4jcsv.py` `read`

### GraphML file
- **Is a:** Graph file format
- **Definition:** The XML file `export.xml` of `joern-export --format graphml`, with one `<node>` and one `<edge>` element per graph element and their properties as `<data>` children.
- **Example:** `joern-export --format graphml` on a `cpg.bin` → `export.xml` in the output folder, with a `<graphml>` element.
- **Source:** `src/cpg2py/_formats/graphml.py` `read`

### GraphSON file
- **Is a:** Graph file format
- **Definition:** The JSON file `export.json` of `joern-export --format graphson`, a TinkerPop GraphSON document with typed vertex and edge objects.
- **Example:** `joern-export --format graphson` on a `cpg.bin` → `export.json` in the output folder, holding `{"@type": "tinker:graph", "@value": {"vertices": [...], "edges": [...]}}`.
- **Source:** `src/cpg2py/_formats/graphson.py` `read`

### phpjoern CSV pair
- **Is a:** Graph file format
- **Definition:** The tab-separated node file `nodes.csv` and edge file `rels.csv` that phpjoern writes for a PHP program, with a non-empty node identifier for each node, source and target.
- **Example:** folder with `nodes.csv` and `rels.csv` → `load_cpg_graph("nodes.csv", "rels.csv")`; `save_tsv(storage, "nodes.csv", "rels.csv")` writes one.
- **Source:** `src/cpg2py/_loaders.py` `load_cpg_graph`; `src/cpg2py/_loaders.py` `save_tsv`

### JSON file
- **Is a:** Graph file format
- **Definition:** The UTF-8 JSON file in which cpg2py keeps a whole storage: every node with its properties, every edge with its edge key and properties, and the order of incoming edges where the edge list alone does not give it.
- **Example:** `save_json(storage, "graph.json")` on a storage of nodes `"1"` and `"2"` and one `CALL` edge → `{"nodes": {"1": {}, "2": {}}, "edges": [{"from": "1", "to": "2", "type": "CALL", "key": 0, "props": {}}]}`.
- **Source:** `src/cpg2py/_loaders.py` `save_json`; `src/cpg2py/_loaders.py` `load_storage`

### Format detection
- **Definition:** Naming the graph file format of a path from its folder contents or the first bytes of its file.
- **Example:** a file starting with `H:2,block:` → `overflowdb`.
- **Source:** `src/cpg2py/_formats/__init__.py` `detect_format`

## Property types

### Property type
- **Definition:** The kind of value that one Joern version allows for one node property.
- **Example:** property `LINE_NUMBER` of node label `CALL` in Joern 4.0.655 → `INT`.
- **Source:** `src/cpg2py/_formats/_schema_property.py` `PropertyType`

| Member | Definition | Reference | Literature | Tools |
|--------|------------|-----------|------------|-------|
| `INT` | An integer within the signed 32-bit range. | none | none | none |
| `STRING` | A text. | none | none | none |
| `BOOL` | A truth value. | none | none | none |
| `REF` | A reference to a node, held as its node identifier. | none | none | none |

## Property quantities

### Property quantity
- **Definition:** The number of values that one Joern version allows a node to hold for one property.
- **Example:** property `OVERLAYS` of node label `META_DATA` in Joern 4.0.655 → `MULTI`.
- **Source:** `src/cpg2py/_formats/_schema_property.py` `PropertyQuantity`

| Member | Definition | Reference | Literature | Tools |
|--------|------------|-----------|------------|-------|
| `ONE` | Exactly one value: the property is single-valued and required. | none | none | none |
| `OPTION` | At most one value: the property is single-valued and may be absent. | none | none | none |
| `MULTI` | Any number of values, held as a list: the property is multi-valued. | none | none | none |

## Joern

### Joern schema
- **Definition:** The node labels, properties with their property type and property quantity, edge types, edge properties and defaults that one Joern version accepts in a CPG.
- **Example:** schema of Joern 4.0.655 → 43 node labels, 34 edge types, edge property `VARIABLE` on `REACHING_DEF`.
- **Source:** `src/cpg2py/_formats/schema.py` `JoernSchema`; `src/cpg2py/_formats/_schema_property.py` `PropertySpec`

### Node kind
- **Definition:** The position of a node label in the node label list of a Joern schema, counted from `0`; a flatgraph file names each node label by it.
- **Example:** node label `CALL` in the schema of Joern 4.0.655 → node kind `7`.
- **Source:** `src/cpg2py/_formats/schema.py` `kind`

### Joern graph querier
- **Is a:** Graph querier
- **Definition:** A graph querier over a CPG read from a Joern graph file format, which selects nodes by node label, follows and adds `CALL` edges and saves the storage as a flatgraph file.
- **Example:** `load_joern_graph("cpg.bin").callees(call)` → the `METHOD` nodes the call site may invoke.
- **Source:** `src/cpg2py/_joern/graph.py` `JoernGraph`; `src/cpg2py/_joern/graph.py` `load_joern_graph`
