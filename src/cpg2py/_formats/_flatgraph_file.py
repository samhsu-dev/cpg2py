"""Layout of a flatgraph file (Joern 4 ``cpg.bin``) and its arrays.

Layout: the 8 bytes ``FLT GRPH``, a little-endian int64 offset of the
UTF-8 JSON manifest that ends the file, and zstd-compressed
little-endian arrays that the manifest entries point to.
"""

from __future__ import annotations

import json
import struct
import sys
from array import array
from pathlib import Path
from typing import Any, Mapping

from .._exceptions import FormatError
from . import _zstd
from ._export import malformed

MAGIC = b"FLT GRPH"
INCOMING = 0
"""The ``inout`` value of an incoming edge entry."""
OUTGOING = 1
"""The ``inout`` value of an outgoing edge entry."""
NO_STRING = -1
"""The string array value of a position that holds no string."""

_HEADER = len(MAGIC) + 8
# A node ref holds seq in its low _SEQ_BITS bits and the kind above.
_SEQ_BITS = 32
_SEQ_MASK = (1 << _SEQ_BITS) - 1

# Array type name of the manifest -> array module type code.
_CODES = {
    "bool": "b",
    "byte": "b",
    "short": "h",
    "int": "i",
    "long": "q",
    "ref": "q",
    "string": "i",
    "float": "f",
    "double": "d",
}


def node_ref(kind: int, seq: int) -> int:
    """Return the node ref of the node at position seq of its kind."""
    return kind << _SEQ_BITS | seq


def seq_of(nid: str, kind: int) -> int | None:
    """Return seq when nid is the decimal str(node_ref(kind, seq))."""
    if not (nid.isascii() and nid.isdigit()) or str(int(nid)) != nid:
        return None
    value = int(nid)
    if value >> _SEQ_BITS != kind:
        return None
    return value & _SEQ_MASK


def little_endian(values: array[Any]) -> bytes:
    """Return the bytes of the array in little-endian order."""
    if sys.byteorder == "big":  # pragma: no cover
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


class FlatgraphFile:
    """The manifest and arrays of one flatgraph file."""

    def __init__(self, path: Path) -> None:
        self.path = str(path)
        self.raw = path.read_bytes()
        if len(self.raw) < _HEADER or not self.raw.startswith(MAGIC):
            raise FormatError(self.path, "no FLT GRPH header")
        (self.end,) = struct.unpack_from("<q", self.raw, len(MAGIC))
        if not _HEADER <= self.end < len(self.raw):
            raise FormatError(self.path, f"manifest offset {self.end} out of range")
        try:
            manifest = json.loads(self.raw[self.end :].decode("utf-8"))
        except ValueError as error:
            raise FormatError(self.path, f"manifest is no JSON: {error}") from error
        if not isinstance(manifest, dict):
            raise FormatError(self.path, "manifest is no JSON object")
        self.manifest: dict[str, Any] = manifest

    def array(self, desc: Mapping[str, Any], what: str = "array") -> array[Any]:
        """Decode the array that the descriptor desc points to."""
        try:
            code = _CODES[desc["type"]]
            start = int(desc["startOffset"])
            length = int(desc["compressedLength"])
            size = int(desc["decompressedLength"])
        except (KeyError, TypeError, ValueError) as error:
            raise FormatError(self.path, f"{what}: bad descriptor {desc}") from error
        if start < _HEADER or start + length > self.end:
            raise FormatError(self.path, f"{what}: bytes out of range {desc}")
        try:
            data = _zstd.decompress(self.raw[start : start + length], size)
        except FormatError as error:
            raise FormatError(self.path, f"{what}: {error.message}") from error
        values = array(code)
        if size % values.itemsize:
            raise FormatError(
                self.path, f"{what}: {size} bytes is no {desc['type']} array"
            )
        values.frombytes(data)
        if sys.byteorder == "big":  # pragma: no cover
            values.byteswap()
        return values

    def strings(self) -> list[str]:
        """Decode the string pool."""
        with malformed(self.path, "manifest string pool"):
            lengths = self.array(self.manifest["stringPoolLength"], "stringPoolLength")
            pool_bytes = self.array(self.manifest["stringPoolBytes"], "stringPoolBytes")
        data = bytes(pool_bytes)
        if sum(lengths) != len(data) or min(lengths, default=0) < 0:
            raise FormatError(self.path, "string pool lengths do not match its bytes")
        pool: list[str] = []
        at = 0
        try:
            for n in lengths:
                pool.append(data[at : at + n].decode("utf-8"))
                at += n
        except UnicodeDecodeError as error:
            raise FormatError(self.path, f"string pool: {error}") from error
        return pool
