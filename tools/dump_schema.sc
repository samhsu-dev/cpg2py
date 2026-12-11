// Write the Joern schema of the running Joern version as the JSON file
// that cpg2py.JoernSchema.from_json reads.
//
// joern --script tools/dump_schema.sc \
//   --param out=src/cpg2py/_formats/schema-<version>.json
//
// Node labels and edge types are listed in Joern node kind and edge
// kind order. Property types and quantities come from the flatgraph
// schema; defaults come from PropertyDefaults, whose accessor names
// are the property names in camel case.

import flatgraph.FormalQtyType
import io.shiftleft.codepropertygraph.generated.{GraphSchema, PropertyDefaults}
import java.lang.reflect.Modifier

@main def main(out: String): Unit = {
  val schema = GraphSchema

  def typeName(t: FormalQtyType.FormalType): String = t match {
    case FormalQtyType.BoolType | _: FormalQtyType.BoolTypeWithDefault => "bool"
    case FormalQtyType.IntType | _: FormalQtyType.IntTypeWithDefault => "int"
    case FormalQtyType.StringType | _: FormalQtyType.StringTypeWithDefault =>
      "string"
    case FormalQtyType.RefType => "ref"
    case other => throw new IllegalStateException(s"unsupported type $other")
  }

  def quantityName(q: FormalQtyType.FormalQuantity): Option[String] =
    q match {
      case FormalQtyType.QtyOne => Some("one")
      case FormalQtyType.QtyOption => Some("option")
      case FormalQtyType.QtyMulti => Some("multi")
      case _ => None
    }

  val nodes = ujson.Obj()
  for (kind <- schema.nodeKinds) {
    val props = ujson.Obj()
    for (pkind <- schema.propertyKinds) {
      quantityName(schema.getNodePropertyFormalQuantity(kind, pkind))
        .foreach { qty =>
          val ftype = schema.getNodePropertyFormalType(kind, pkind)
          props(schema.getPropertyLabel(kind, pkind)) =
            ujson.Obj("type" -> typeName(ftype), "quantity" -> qty)
        }
    }
    nodes(schema.getNodeLabel(kind)) = props
  }

  val edges = ujson.Obj()
  for (ekind <- schema.edgeKinds) {
    val label = schema.getEdgeLabel(0, ekind)
    val prop: ujson.Value =
      schema.getEdgePropertyName(label).map(ujson.Str(_)).getOrElse(ujson.Null)
    edges(label) = ujson.Obj("property" -> prop)
  }

  val defaults = ujson.Obj()
  val holder = PropertyDefaults
  holder.getClass.getDeclaredMethods
    .filter(m => Modifier.isPublic(m.getModifiers) && m.getParameterCount == 0)
    .sortBy(_.getName)
    .foreach { m =>
      val name = m.getName.replaceAll("([a-z0-9])([A-Z])", "$1_$2").toUpperCase
      defaults(name) = m.invoke(holder) match {
        case b: java.lang.Boolean => ujson.Bool(b)
        case i: java.lang.Integer => ujson.Num(i.toDouble)
        case s: String => ujson.Str(s)
        case other => throw new IllegalStateException(s"unsupported default $other")
      }
    }

  val result = ujson.Obj(
    "version" -> io.joern.joerncli.JoernParse.getClass.getPackage
      .getImplementationVersion,
    "nodes" -> nodes,
    "edges" -> edges,
    "defaults" -> defaults
  )
  os.write.over(os.Path(out, os.pwd), ujson.write(result, indent = 1) + "\n")
}
