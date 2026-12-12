"""The Joern schema: node labels, properties, edge types, defaults."""

from __future__ import annotations

import enum
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterator, Mapping

from .._abc.storage import EdgeId, Storage
from .._exceptions import SchemaError

_BUNDLED = "schema-4.0.655.json"


class PropertyType(str, enum.Enum):
    """The value type of a Joern node property."""

    INT = "int"
    STRING = "string"
    BOOL = "bool"
    REF = "ref"


class PropertyQuantity(str, enum.Enum):
    """How many values a Joern node property holds."""

    ONE = "one"
    OPTION = "option"
    MULTI = "multi"


@dataclass(frozen=True)
class PropertySpec:
    """The type and quantity of one property of one node label."""

    type: PropertyType
    quantity: PropertyQuantity


class _Reading:
    """Context manager that raises a missing key or a malformed entry
    that its block meets in a schema file as a SchemaError.

    Attributes:
        element: Set by the block to the element it reads, which the
            error names.
    """

    def __init__(self) -> None:
        self.element = "schema"

    def __enter__(self) -> _Reading:
        return self

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, KeyError):
            raise SchemaError([f"{self.element}: missing key {error}"]) from error
        if isinstance(error, (ValueError, TypeError, AttributeError)):
            raise SchemaError([f"{self.element}: malformed entry: {error}"]) from error


_NO_PROPERTIES: Mapping[str, PropertySpec] = MappingProxyType({})


class JoernSchema:
    """The node labels, properties, edge types, edge properties and
    property defaults of one Joern version."""

    def __init__(
        self,
        version: str,
        nodes: Mapping[str, Mapping[str, PropertySpec]],
        edges: Mapping[str, str | None],
        defaults: Mapping[str, Any],
    ) -> None:
        """Initialize from node labels in node kind order, with the
        PropertySpec of each of their properties, from edge types
        with their edge property key, and from property defaults."""
        self.__version = version
        self.__node_labels = tuple(nodes)
        self.__edge_types = tuple(edges)
        self.__kinds = {label: i for i, label in enumerate(nodes)}
        self.__nodes: dict[str, dict[str, PropertySpec]] = {
            label: dict(props) for label, props in nodes.items()
        }
        # Read-only views of __nodes, which properties hands out.
        self.__views = {
            label: MappingProxyType(props) for label, props in self.__nodes.items()
        }
        self.__edges = dict(edges)
        self.__defaults = dict(defaults)

    @property
    def version(self) -> str:
        """The Joern version of the schema."""
        return self.__version

    @property
    def node_labels(self) -> tuple[str, ...]:
        """The node labels in node kind order."""
        return self.__node_labels

    @property
    def edge_types(self) -> tuple[str, ...]:
        """The edge types."""
        return self.__edge_types

    @classmethod
    def bundled(cls) -> JoernSchema:
        """Return the schema of Joern 4.0.655 shipped in the package."""
        return _bundled()

    @classmethod
    def from_json(cls, path: Path) -> JoernSchema:
        """Load a schema file written by tools/dump_schema.sc.

        Raises:
            SchemaError: If the file is not JSON, a key is missing, or a
                type or quantity name is unknown.
            OSError: If the file cannot be read.
        """
        try:
            text = Path(path).read_text(encoding="utf-8")
            return cls._from_dict(json.loads(text))
        except json.JSONDecodeError as error:
            raise SchemaError([f"{path}: not JSON: {error}"]) from error
        except SchemaError as error:
            raise SchemaError([f"{path}: {p}" for p in error.problems]) from error

    @classmethod
    def _from_dict(cls, data: Any) -> JoernSchema:
        with _Reading() as reading:
            nodes: dict[str, dict[str, PropertySpec]] = {}
            for label, props in data["nodes"].items():
                reading.element = f"node label {label}"
                nodes[label] = {}
                for name, spec in props.items():
                    reading.element = f"property {label}.{name}"
                    nodes[label][name] = PropertySpec(
                        PropertyType(spec["type"]), PropertyQuantity(spec["quantity"])
                    )
            edges: dict[str, str | None] = {}
            for etype, entry in data["edges"].items():
                reading.element = f"edge type {etype}"
                edges[etype] = entry["property"]
            reading.element = "schema"
            return cls(str(data["version"]), nodes, edges, data["defaults"])

    def kind(self, label: str) -> int:
        """Return the node kind of label, its position in node_labels.

        Raises:
            SchemaError: If the schema lacks label.
        """
        kind = self.__kinds.get(label)
        if kind is None:
            raise SchemaError([f"unknown node label '{label}'"])
        return kind

    def property(self, label: str, name: str) -> PropertySpec | None:
        """Return the spec of property name of label, or None."""
        return self.__nodes.get(label, {}).get(name)

    def properties(self, label: str) -> Mapping[str, PropertySpec]:
        """Return a read-only view of the specs of every property of
        label."""
        return self.__views.get(label, _NO_PROPERTIES)

    def edge_property(self, edge_type: str) -> str | None:
        """Return the edge property key of edge_type, or None."""
        return self.__edges.get(edge_type)

    def default(self, name: str) -> Any:
        """Return the default of property name, or None."""
        return self.__defaults.get(name)

    def check(self, storage: Storage, limit: int = 20) -> None:
        """Check every node and edge of storage against the schema.

        Raises:
            SchemaError: Whose problems name at most limit problems,
                each with its node identifier or edge identifier.
        """
        problems: list[str] = []
        for found in self.__problems(storage):
            problems.extend(found)
            if len(problems) >= limit:
                raise SchemaError(problems[:limit])
        if problems:
            raise SchemaError(problems)

    def __problems(self, storage: Storage) -> Iterator[list[str]]:
        """Yield the problems of each node, then of each edge."""
        for nid in storage.nodes():
            yield self.__node_problems(storage, nid)
        for eid in storage.edges():
            yield self.__edge_problems(storage, eid)

    def __node_problems(self, storage: Storage, nid: str) -> list[str]:
        props = storage.node_properties(nid)
        label = props.get("label")
        if label is None:
            return [f"node '{nid}': no label property"]
        if label not in self.__kinds:
            return [f"node '{nid}': unknown node label '{label}'"]
        problems = []
        for name, value in props.items():
            if name == "label":
                continue
            spec = self.property(label, name)
            if spec is None:
                problems.append(
                    f"node '{nid}': property '{name}' is not a property of {label}"
                )
                continue
            wrong = _value_problem(storage, spec, value)
            if wrong is not None:
                problems.append(f"node '{nid}': property '{name}' {wrong}")
        return problems

    def __edge_problems(self, storage: Storage, eid: EdgeId) -> list[str]:
        etype = eid[2]
        if etype not in self.__edges:
            return [f"edge {eid}: unknown edge type '{etype}'"]
        expected = self.__edges[etype]
        allowed = f"'{expected}'" if expected is not None else "none"
        problems = []
        for name, value in storage.edge_properties(eid).items():
            if name != expected:
                problems.append(
                    f"edge {eid}: edge property '{name}' is not the edge"
                    f" property of {etype}, which is {allowed}"
                )
            elif not isinstance(value, str):
                problems.append(
                    f"edge {eid}: edge property '{name}' must be string, got {value!r}"
                )
        return problems


_INT_MIN, _INT_MAX = -(2**31), 2**31 - 1


def _type_ok(storage: Storage, ptype: PropertyType, value: Any) -> bool:
    if ptype is PropertyType.INT:
        return (
            isinstance(value, int)
            and not isinstance(value, bool)
            and _INT_MIN <= value <= _INT_MAX
        )
    if ptype is PropertyType.BOOL:
        return isinstance(value, bool)
    if ptype is PropertyType.STRING:
        return isinstance(value, str)
    return isinstance(value, str) and storage.contains_node(value)


def _value_problem(storage: Storage, spec: PropertySpec, value: Any) -> str | None:
    """Return why value breaks spec, or None."""
    expected = spec.type.value
    if spec.type is PropertyType.REF:
        expected = "node identifier of the storage"
    elif spec.type is PropertyType.INT:
        expected = "int of 32 bits"
    if spec.quantity is PropertyQuantity.MULTI:
        if not isinstance(value, list):
            return f"must be a list of {expected}, got {value!r}"
        for item in value:
            if not _type_ok(storage, spec.type, item):
                return f"must hold {expected} values, got {item!r}"
        return None
    if not _type_ok(storage, spec.type, value):
        return f"must be {expected}, got {value!r}"
    return None


_cache: dict[str, JoernSchema] = {}


def _bundled() -> JoernSchema:
    """Load the bundled schema once."""
    schema = _cache.get(_BUNDLED)
    if schema is None:
        if sys.version_info >= (3, 9):
            from importlib.resources import files

            text = files(__package__).joinpath(_BUNDLED).read_text(encoding="utf-8")
        else:  # pragma: no cover
            from importlib.resources import read_text

            text = read_text(__package__, _BUNDLED, encoding="utf-8")
        schema = _cache[_BUNDLED] = JoernSchema._from_dict(json.loads(text))
    return schema


def schema_or_bundled(schema: JoernSchema | None) -> JoernSchema:
    """Return schema, or the bundled schema when it is None."""
    return _bundled() if schema is None else schema
