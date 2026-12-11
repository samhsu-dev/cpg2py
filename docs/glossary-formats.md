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
- **Source:** `src/cpg2py/_formats/flatgraph.py` `read`; `src/cpg2py/_formats/flatgraph.py` `FlatgraphWriter`

### OverflowDB file
- **Is a:** Graph file format
- **Definition:** The binary CPG file of Joern before version 4: an H2 MVStore file whose maps hold one MessagePack record per node with its properties and adjacent edges.
- **Example:** `joern-parse src/` with Joern 2.0.448 → `cpg.bin` starting with `H:2,block:`.
- **Source:** `src/cpg2py/_formats/overflowdb.py` `read`

### neo4jcsv folder
- **Is a:** Graph file format
- **Definition:** The output folder of `joern-export --format neo4jcsv`: per node label and per edge type a header file, a comma-separated data file and a Cypher import script.
- **Example:** `nodes_CALL_header.csv`, `nodes_CALL_data.csv`, `edges_CALL_header.csv` → one neo4jcsv folder.
- **Source:** `src/cpg2py/_formats/neo4jcsv.py` `read`

### GraphML file
- **Is a:** Graph file format
- **Definition:** The XML file `export.xml` of `joern-export --format graphml`, with one `<node>` and one `<edge>` element per graph element and their properties as `<data>` children.
- **Source:** `src/cpg2py/_formats/graphml.py` `read`

### GraphSON file
- **Is a:** Graph file format
- **Definition:** The JSON file `export.json` of `joern-export --format graphson`, a TinkerPop GraphSON document with typed vertex and edge objects.
- **Source:** `src/cpg2py/_formats/graphson.py` `read`

### phpjoern CSV pair
- **Is a:** Graph file format
- **Definition:** The tab-separated node file `nodes.csv` and edge file `rels.csv` that phpjoern writes for a PHP program.
- **Example:** folder with `nodes.csv` and `rels.csv` → `cpg_graph(Path("nodes.csv"), Path("rels.csv"))`; `save_tsv(storage, "nodes.csv", "rels.csv")` writes one.
- **Source:** `src/cpg2py/_loaders.py` `cpg_graph`, `save_tsv`

### Format detection
- **Definition:** Naming the graph file format of a path from its folder contents or the first bytes of its file.
- **Example:** a file starting with `H:2,block:` → `overflowdb`.
- **Source:** `src/cpg2py/_formats/__init__.py` `detect_format`

## Joern

### Joern schema
- **Definition:** The node labels, properties with their type and quantity, edge types, edge properties and defaults that one Joern version accepts in a CPG.
- **Example:** schema of Joern 4.0.655 → 43 node labels, 34 edge types, edge property `VARIABLE` on `REACHING_DEF`.
- **Source:** `src/cpg2py/_formats/schema.py` `JoernSchema`

### Joern graph querier
- **Is a:** Graph querier
- **Definition:** A graph querier over a CPG read from a Joern graph file format, which selects nodes by node label, follows and adds `CALL` edges and saves the storage as a flatgraph file.
- **Example:** `joern_graph("cpg.bin").callees(call)` → the `METHOD` nodes the call site may invoke.
- **Source:** `src/cpg2py/_joern/graph.py` `JoernGraph`; `src/cpg2py/_loaders.py` `joern_graph`
