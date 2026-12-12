# cpg2py Concepts

## 1. Context

**Problem Statement**

A [code property graph (CPG)](glossary-graph.md#code-property-graph-cpg) that [Joern](https://joern.io/) produces holds abstract syntax tree, control flow, call and data flow relations between code elements; Joern writes it in several [graph file formats](glossary-formats.md#graph-file-format), and its binary format changed between Joern versions. A developer needs to read any of these files from Python, traverse and change the graph without depending on one storage implementation, and write the changed graph back to a file that Joern loads and queries. The interface stays extensible to new query patterns and keeps the node and edge types of each graph visible to the type checker.

**System Role**

cpg2py is the layer between a CPG on disk and the application code that queries and changes it: it reads every graph file format below and writes the [flatgraph file](glossary-formats.md#flatgraph-file) format that Joern 4 loads, the [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) and the [JSON file](glossary-formats.md#json-file).

**Data Flow**

- **Inputs:** a graph file in one of the graph file formats ([flatgraph file](glossary-formats.md#flatgraph-file), [OverflowDB file](glossary-formats.md#overflowdb-file), [neo4jcsv folder](glossary-formats.md#neo4jcsv-folder), [GraphML file](glossary-formats.md#graphml-file), [GraphSON file](glossary-formats.md#graphson-file), [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) or [JSON file](glossary-formats.md#json-file)); [node identifiers](glossary-graph.md#node-identifier), [edge identifiers](glossary-graph.md#edge-identifier), [node conditions](glossary-graph.md#node-condition), [edge conditions](glossary-graph.md#edge-condition) and graph changes from application code.
- **Outputs:** [node queriers](glossary-graph.md#node-querier), [edge queriers](glossary-graph.md#edge-querier) and iterables of them; a flatgraph file, a phpjoern CSV pair or a JSON file of a [storage](glossary-graph.md#storage).
- **Connections:** graph file → [format detection](glossary-formats.md#format-detection) → reader → storage → [graph querier](glossary-graph.md#graph-querier) → node queriers and edge queriers → application code; storage → [Joern schema](glossary-formats.md#joern-schema) check → flatgraph writer → flatgraph file → Joern.

**Scope Boundaries**

- **Owned:** detecting the graph file format of a path; reading every graph file format above into a storage; changing a storage; checking a storage against a Joern schema and writing it to a flatgraph file that Joern 4 loads; writing a storage to a phpjoern CSV pair and to a JSON file; query interface definitions; traversal; filtering by node conditions and edge conditions; generic typing of graph queriers; the [CPG graph querier](glossary-graph.md#cpg-graph-querier) over a phpjoern CSV pair and the [Joern graph querier](glossary-formats.md#joern-graph-querier) over a Joern CPG.
- **Not Owned:** producing the CPG from source code and running Joern's own analyses (Joern does this); writing OverflowDB files, neo4jcsv folders, GraphML files and GraphSON files, which Joern does not load back; analyses built on the queries, such as data flow analysis in application code.

## 2. Concepts

**Conceptual Diagram**

```text
flatgraph file ────┐
OverflowDB file ───┤
neo4jcsv folder ───┤ format      ┌──────────────────────────┐ Joern schema check
GraphML file ──────┼─detection──►│ Storage                  ├──────────────────► flatgraph file ──► Joern
GraphSON file ─────┤ + reader    │ base layer + delta layer ├──────────────────► JSON file
phpjoern CSV pair ─┤             │                          ├──────────────────► phpjoern CSV pair
                   │             └────────────┬─────────────┘
JSON file ─────────┘                          │ provides data
                                    ┌─────────▼─────────┐
                                    │ Graph querier     │
                                    │ (query interface) │
                                    └─────────┬─────────┘
                                              │ creates
                                    ┌─────────┴─────────┐
                              ┌─────▼──────┐     ┌──────▼─────┐
                              │Node querier│     │Edge querier│
                              └────────────┘     └────────────┘
```

**Core Concepts**

- **Name:** [Storage](glossary-graph.md#storage)
  - **Role:** holds the graph so that queriers, readers and writers never touch its internal structure.
  - **Scope:** includes nodes, edges, their [properties](glossary-graph.md#property) and changes to them; excludes query semantics, querier types and every graph file format.
  - **Relationships:** a reader fills its [base layer](glossary-graph.md#base-layer); changes go to its [delta layer](glossary-graph.md#delta-layer); a graph querier, node querier and edge querier each hold one storage; the flatgraph writer reads it.
- **Name:** [Graph file format](glossary-formats.md#graph-file-format)
  - **Role:** names one layout of a CPG on disk and the reader for it.
  - **Scope:** the formats listed under Data Flow; format detection selects one from the path.
  - **Relationships:** each reader maps its format to a storage under [model.md](model.md) Cross-Structure Contracts; the flatgraph file, the phpjoern CSV pair and the JSON file also have a writer.
- **Name:** [Joern schema](glossary-formats.md#joern-schema)
  - **Role:** states which [node labels](glossary-graph.md#node-label), node properties, [property types](glossary-formats.md#property-type), [property quantities](glossary-formats.md#property-quantity), property defaults, edge types and edge properties a Joern version accepts.
  - **Scope:** one schema per Joern version; cpg2py ships the schema of the Joern version its write-back tests run against.
  - **Relationships:** readers use it to decide between a single value and a list value of a property; the flatgraph writer checks a storage against it before writing.
- **Name:** [Graph querier](glossary-graph.md#graph-querier)
  - **Role:** the primary query interface: it retrieves nodes and edges and traverses relations over any storage.
  - **Scope:** includes node and edge retrieval, filtering, successor and predecessor queries and breadth-first traversal with a depth limit, forward or reverse; excludes property access, which node queriers and edge queriers own.
  - **Relationships:** generic over one node querier type and one edge querier type, so every query result carries the concrete type; creates node queriers and edge queriers.
- **Name:** [Node querier](glossary-graph.md#node-querier)
  - **Role:** represents one node and gives access to its properties.
  - **Scope:** includes the node identifier, an existence check at creation, property reads that try several property keys to cover schema variations, and property writes.
  - **Relationships:** created by a graph querier; its node identifier feeds traversal.
- **Name:** [Edge querier](glossary-graph.md#edge-querier)
  - **Role:** represents one edge and gives access to its properties.
  - **Scope:** includes the edge identifier with the node identifiers of its [source](glossary-graph.md#source) and [target](glossary-graph.md#target), its [edge type](glossary-graph.md#edge-type) and [edge key](glossary-graph.md#edge-key), an existence check at creation, and property reads and writes.
  - **Relationships:** created by a graph querier; edge conditions receive it during traversal.
- **Name:** [Node condition](glossary-graph.md#node-condition)
  - **Role:** selects which nodes a query yields.
  - **Scope:** a predicate over a node querier; the default accepts every node.
  - **Relationships:** passed by application code to graph querier operations.
- **Name:** [Edge condition](glossary-graph.md#edge-condition)
  - **Role:** selects which edges a query yields and which edges a traversal follows.
  - **Scope:** a predicate over an edge querier; the default accepts every edge.
  - **Relationships:** passed by application code to graph querier operations.
- **Name:** [Joern graph querier](glossary-formats.md#joern-graph-querier)
  - **Role:** queries a Joern CPG by node label, follows its call edges and adds call edges that the flatgraph writer then writes back.
  - **Scope:** defined for a storage read from a Joern graph file format; uses the property keys of the Joern schema.
  - **Relationships:** a graph querier; its added call edges reach Joern through the flatgraph writer.
- **Name:** [Top file node](glossary-graph.md#top-file-node)
  - **Role:** names the file a code element belongs to.
  - **Scope:** found by the [CPG graph querier](glossary-graph.md#cpg-graph-querier); defined only for a phpjoern CSV pair.
  - **Relationships:** reached from a node through [CPG edge types](glossary-graph.md#cpg-edge-type) followed from target to source.

## 3. Contracts & Flow

**Data Contracts**

- **With storage:** the graph querier asks for node and edge existence, outgoing and incoming edges, and property values. Storage returns node identifiers, edge identifiers and property dictionaries, and has no knowledge of querier types, query semantics or graph file formats.
- **With node queriers:** the graph querier creates a node querier from a node identifier. The node querier reads properties from storage and exposes its node identifier for traversal.
- **With edge queriers:** the graph querier creates an edge querier from an edge identifier. The edge querier reads properties from storage and exposes the identifier components to edge conditions.
- **With Joern, reading:** each graph file format maps to a storage under [model.md](model.md) Cross-Structure Contracts; the node label of a Joern node becomes the `label` property and the label of a Joern edge becomes the edge type.
- **With Joern, writing:** a storage that passes the Joern schema check maps to a flatgraph file under [model.md](model.md) Cross-Structure Contracts; Joern 4 loads that file with `importCpg` and answers queries over the written nodes and edges.

**Internal Processing Flow**

Format detection reads the start of the file or the folder layout and selects a reader; the reader builds the base layer of a new storage. The graph querier receives the storage, then creates node queriers and edge queriers on request; a node querier or edge querier raises an error when its node or edge is missing. Traversals ask storage for incident edges, evaluate the edge condition on each edge querier and create a node querier for the source or target each accepted edge leads to.

Changes go to the delta layer, and every read merges both layers. The flatgraph writer checks the merged graph against the Joern schema and writes the flatgraph file only when the check passes.

Types, methods and traversal order: [design-querier.md](design-querier.md); the CPG graph querier and the CSV loader: [design-cpg.md](design-cpg.md); storage: [design-storage.md](design-storage.md); format detection, readers, writers, the JSON file and the schema: [design-formats.md](design-formats.md); the Joern graph querier: [design-joern.md](design-joern.md).

## 4. Scenarios

- **Typical:** a developer loads a CPG from a phpjoern CSV pair and queries all nodes whose `type` property names a function declaration. The graph querier iterates the node identifiers of storage, creates node queriers, applies the node condition and yields the matches. The developer then follows `PARENT_OF` edges to walk the abstract syntax tree.
- **Write-back:** a tool reads a Joern 4 `cpg.bin`, finds a call site that Joern left without a callee, and adds a `CALL` edge from the `CALL` node to a `METHOD` node through the Joern graph querier. The flatgraph writer checks the storage against the Joern schema and writes the file. Joern loads it, and `cpg.call.callee` on that call site returns the added method; the node identifiers of the other nodes stay the same.
- **Older Joern:** a `cpg.bin` from Joern 2 is an OverflowDB file. Format detection selects the OverflowDB reader; the storage holds the nodes, labels, properties and edges of the file under the node identifiers OverflowDB assigned.
- **Boundary:** a query names a node identifier that storage does not hold. The node querier checks existence at creation and raises an error; the graph querier propagates it to the application. A storage with a node whose label the Joern schema lacks fails the schema check, and the writer leaves the target file unchanged.
- **Interaction:** an application starts at a variable node and follows `FLOWS_TO` edges. The CPG graph querier filters outgoing edges by edge type and creates a node querier for each data flow target; the application repeats the query on each target to build a data flow path.
