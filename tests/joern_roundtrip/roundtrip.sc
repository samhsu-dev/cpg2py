// Load each flatgraph file of a job list with importCpg and write the
// results of the round-trip queries, one file per query.
//
// Each line of the job file is "<tag>\t<cpg.bin path>\t<call name>".
// For job <tag>, query <q> writes <out>/<tag>.<q>.txt with one value per
// line; a backslash is written as "\\" and a line break as "\n". An empty
// call name skips the callee query.

import java.nio.file.{Files, Paths}
import scala.jdk.CollectionConverters._

def escape(value: String): String =
  value.replace("\\", "\\\\").replace("\n", "\\n")

@main def main(jobs: String, out: String) = {
  Files.readAllLines(Paths.get(jobs)).asScala.filter(_.nonEmpty).foreach { line =>
    val Array(tag, file, callName) = line.split("\t", -1)
    def write(query: String, values: Iterable[Any]): Unit =
      Files.write(
        Paths.get(out, s"$tag.$query.txt"),
        values.map(v => escape(v.toString)).mkString("\n").getBytes("UTF-8")
      )
    importCpg(file, tag)
    write("methods", cpg.method.name.l)
    write("calls", cpg.call.name.l.sorted)
    write("nodes", List(cpg.graph.allNodes.size))
    write("edges", List(cpg.graph.allNodes.map(_.outE.size).sum))
    write(
      "reaching_def",
      List(cpg.graph.allNodes.flatMap(_.outE).count(_.label == "REACHING_DEF"))
    )
    write("ids", cpg.all.id.l.sorted)
    if (callName.nonEmpty) write("callee", cpg.call.nameExact(callName).callee.name.l.sorted)
    val flows = cpg.call.nameExact("echo").argument.reachableByFlows(cpg.method.parameter).l
    write("flows", flows.map(_.elements.map(_.id).mkString(",")).sorted)
    close
  }
}
