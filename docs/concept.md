# cpg2py Concepts

## 1. Context

**Problem Statement**

A [code property graph (CPG)](glossary-graph.md#code-property-graph-cpg) exported by [Joern](https://joern.io/) holds abstract syntax tree, control flow and data flow relations between code elements in two CSV files. A developer needs to traverse these relations from Python without depending on one storage implementation. The interface stays extensible to new query patterns and keeps the node and edge types of each graph visible to the type checker.

**System Role**

cpg2py is the layer between a CPG on disk (Joern CSV export or JSON file) and the application code that queries it.

**Data Flow**

- **Inputs:** a node CSV file and an edge CSV file of a Joern export, or a JSON file that [storage](glossary-graph.md#storage) wrote; [node identifiers](glossary-graph.md#node-identifier), [edge identifiers](glossary-graph.md#edge-identifier), [node conditions](glossary-graph.md#node-condition) and [edge conditions](glossary-graph.md#edge-condition) from application code.
- **Outputs:** [node queriers](glossary-graph.md#node-querier), [edge queriers](glossary-graph.md#edge-querier) and iterables of them; JSON files of a storage.
- **Connections:** Joern CSV export or JSON file → storage → [graph querier](glossary-graph.md#graph-querier) → node queriers and edge queriers → application code.

**Scope Boundaries**

- **Owned:** loading a Joern CSV export and a JSON file into a storage; writing a storage to JSON; query interface definitions; traversal; filtering by node conditions and edge conditions; generic typing of graph queriers; the [CPG graph querier](glossary-graph.md#cpg-graph-querier) with its node and edge property accessors.
- **Not Owned:** producing the CPG from source code (Joern does this); analyses built on the queries, such as data flow analysis in application code.

## 2. Concepts

**Conceptual Diagram**

```text
Joern CSV export ──load──┐
JSON file ───────load────┤
                         ▼
                ┌───────────────────┐
                │ Storage           │
                │ (graph data)      │
                └─────────┬─────────┘
                          │ provides data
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
  - **Role:** holds the graph so that queriers never touch its internal structure.
  - **Scope:** includes nodes, edges, their [properties](glossary-graph.md#property) and JSON persistence; excludes query semantics and querier types.
  - **Relationships:** a graph querier, node querier and edge querier each hold one storage.
- **Name:** [Graph querier](glossary-graph.md#graph-querier)
  - **Role:** the primary query interface: it retrieves nodes and edges and traverses relations over any storage.
  - **Scope:** includes node and edge retrieval, filtering, successor and predecessor queries and breadth-first traversal with a depth limit, forward or reverse; excludes property access, which node queriers and edge queriers own.
  - **Relationships:** generic over one node querier type and one edge querier type, so every query result carries the concrete type; creates node queriers and edge queriers.
- **Name:** [Node querier](glossary-graph.md#node-querier)
  - **Role:** represents one node and gives access to its properties.
  - **Scope:** includes the node identifier, an existence check at creation, property reads that try several property names to cover schema variations, and property writes.
  - **Relationships:** created by a graph querier; its node identifier feeds traversal.
- **Name:** [Edge querier](glossary-graph.md#edge-querier)
  - **Role:** represents one edge and gives access to its properties.
  - **Scope:** includes the edge identifier with its source node identifier, target node identifier and [edge type](glossary-graph.md#edge-type), an existence check at creation, and property reads and writes.
  - **Relationships:** created by a graph querier; edge conditions receive it during traversal.
- **Name:** [Node condition](glossary-graph.md#node-condition) and [edge condition](glossary-graph.md#edge-condition)
  - **Role:** select which nodes a query yields and which edges a traversal follows.
  - **Scope:** a predicate over a node querier or an edge querier; the default accepts every node or edge.
  - **Relationships:** passed by application code to graph querier operations.
- **Name:** [Top file node](glossary-graph.md#top-file-node)
  - **Role:** names the file a code element belongs to.
  - **Scope:** found by the [CPG graph querier](glossary-graph.md#cpg-graph-querier); defined only for a CPG.
  - **Relationships:** reached from a node through [CPG edge types](glossary-graph.md#cpg-edge-type) followed from target to source.

## 3. Contracts & Flow

**Data Contracts**

- **With storage:** the graph querier asks for node and edge existence, outgoing and incoming edges, and property values. Storage returns node identifiers, edge identifiers and property dictionaries, and has no knowledge of querier types or query semantics.
- **With node queriers:** the graph querier creates a node querier from a node identifier. The node querier reads properties from storage and exposes its node identifier for traversal.
- **With edge queriers:** the graph querier creates an edge querier from an edge identifier. The edge querier reads properties from storage and exposes the identifier components to edge conditions.
- **With Joern:** the node CSV file and edge CSV file map to a storage under [model.md](model.md) Cross-Structure Contracts.

**Internal Processing Flow**

The graph querier receives a storage, then creates node queriers and edge queriers on request; a node querier or edge querier raises an error when its node or edge is missing. Traversals ask storage for incident edges, evaluate the edge condition on each edge querier and create node queriers for the other endpoints. Types, methods and traversal order: [design-querier.md](design-querier.md); the CPG graph querier and the CSV loader: [design-cpg.md](design-cpg.md); storage and JSON persistence: [design-storage.md](design-storage.md).

## 4. Scenarios

- **Typical:** a developer loads a CPG from a node CSV file and an edge CSV file and queries all nodes whose `type` property names a function declaration. The graph querier iterates the node identifiers of storage, creates node queriers, applies the node condition and yields the matches. The developer then follows `PARENT_OF` edges to walk the abstract syntax tree.
- **Boundary:** a query names a node identifier that storage does not hold. The node querier checks existence at creation and raises an error; the CPG graph querier propagates it to the application.
- **Interaction:** an application starts at a variable node and follows `FLOWS_TO` edges. The CPG graph querier filters outgoing edges by edge type and creates a node querier for each data flow target; the application repeats the query on each target to build a data flow path.
