"""The Joern schema: node labels, properties, edge types, defaults."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .._abc.storage import EdgeId, Storage
from .._decimal import shown
from .._exceptions import SchemaError
from ._schema_property import PropertyQuantity as PropertyQuantity
from ._schema_property import PropertySpec as PropertySpec
from ._schema_property import PropertyType as PropertyType
from ._schema_property import value_problem
from ._schema_reading import Reading, typed

_BUNDLED = "schema-4.0.655.json"  # the schema file the wheel ships
# The properties of a node label the schema lacks; never changed.
_NO_PROPERTIES: dict[str, PropertySpec] = {}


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
        self.__edges = dict(edges)
        self.__defaults = dict(defaults)
        # Per node label, the properties every node of it must hold.
        self.__required = {
            label: tuple(
                name
                for name, spec in props.items()
                if spec.quantity is PropertyQuantity.ONE
                and self.__defaults.get(name) is None
            )
            for label, props in self.__nodes.items()
        }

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
    def from_json(cls, path: Path | str) -> JoernSchema:
        """Load a schema file written by tools/dump_schema.sc.

        Args:
            path: The schema file, as a Path or as its text.

        Raises:
            SchemaError: If the file is not JSON, a key is missing, a
                type or quantity name is unknown, or a value has
                another type than the layout states.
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
        with Reading() as reading:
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
                edges[etype] = typed(entry["property"], (str, type(None)))
            reading.element = "schema"
            version = typed(data["version"], str)
            return cls(version, nodes, edges, typed(data["defaults"], dict))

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
        return self.__nodes.get(label, _NO_PROPERTIES).get(name)

    def properties(self, label: str) -> Mapping[str, PropertySpec]:
        """Return a read-only view of the specs of every property of
        label."""
        # The view is built here and not kept: a kept mappingproxy
        # would bar pickling and deep copy of the schema.
        return MappingProxyType(self.__nodes.get(label, _NO_PROPERTIES))

    def edge_property(self, edge_type: str) -> str | None:
        """Return the edge property key of edge_type, or None."""
        return self.__edges.get(edge_type)

    def default(self, name: str) -> Any:
        """Return the default of property name, or None."""
        return self.__defaults.get(name)

    def check(self, storage: Storage, limit: int = 20) -> None:
        """Check every node and edge of storage against the schema.

        Raises:
            ValueError: If limit is not a positive int, or is a bool;
                nothing is checked then.
            SchemaError: Whose problems name at most limit problems,
                each with its node identifier or edge identifier.
        """
        if type(limit) is not int or limit < 1:
            raise ValueError(f"limit must be a positive int, not {limit!r}")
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
        if not isinstance(label, str) or label not in self.__kinds:
            return [f"node '{nid}': unknown node label {shown(label)}"]
        problems = self.__held_problems(storage, nid, props)
        for name in self.__required[label]:
            if name not in props:
                problems.append(
                    f"node '{nid}': property '{name}' of {label} is absent"
                    " and has no schema default"
                )
        return problems

    def __held_problems(
        self, storage: Storage, nid: str, props: Mapping[str, Any]
    ) -> list[str]:
        label = props["label"]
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
            wrong = value_problem(storage, spec, value)
            if wrong is not None:
                problems.append(f"node '{nid}': property '{name}' {wrong}")
        return problems

    def __edge_problems(self, storage: Storage, eid: EdgeId) -> list[str]:
        # The text of eid is built only where a problem names it.
        etype = eid[2]
        if etype not in self.__edges:
            return [f"edge {shown(eid)}: unknown edge type '{etype}'"]
        expected = self.__edges[etype]
        allowed = f"'{expected}'" if expected is not None else "none"
        problems = []
        for name, value in storage.edge_properties(eid).items():
            if name != expected:
                problems.append(
                    f"edge {shown(eid)}: edge property '{name}' is not the"
                    f" edge property of {etype}, which is {allowed}"
                )
            elif not isinstance(value, str):
                problems.append(
                    f"edge {shown(eid)}: edge property '{name}' must be"
                    f" string, got {shown(value)}"
                )
        return problems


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
