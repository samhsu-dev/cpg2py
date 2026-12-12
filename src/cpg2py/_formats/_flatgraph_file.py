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
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .._decimal import decimal_int
from .._exceptions import FormatError
from . import _zstd
from ._export import Malformed

MAGIC = b"FLT GRPH"
"""The first bytes of a flatgraph file."""
INCOMING = 0
"""The ``inout`` value of an incoming edge entry."""
OUTGOING = 1
"""The ``inout`` value of an outgoing edge entry."""
NO_STRING = -1
"""The string array value of a position that holds no string."""

_HEADER = len(MAGIC) + 8  # MAGIC and the int64 manifest offset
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
    if not (nid.isascii() and nid.isdigit()):
        return None
    # The decimal text of an int has no leading zero.
    if nid.startswith("0") and nid != "0":
        return None
    value = decimal_int(nid)
    if value >> _SEQ_BITS != kind:
        return None
    return value & _SEQ_MASK


def little_endian(values: array[Any]) -> bytes:
    """Return the bytes of the array in little-endian order."""
    if sys.byteorder == "big":  # pragma: no cover
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


@dataclass(frozen=True, eq=False)
class FlatgraphFile:
    """The manifest and arrays of one flatgraph file.

    Attributes:
        path: The path of the file, for error messages.
        raw: The bytes of the file.
        end: The offset of the manifest, where the arrays end.
        manifest: The JSON object of the manifest.
    """

    path: str
    raw: bytes
    end: int
    manifest: Mapping[str, Any]

    @classmethod
    def from_bytes(cls, name: str, raw: bytes) -> FlatgraphFile:
        """Decode the manifest of the file bytes raw read from the
        path name.

        Raises:
            FormatError: If the bytes lack the header or the manifest
                is no JSON object.
        """
        if len(raw) < _HEADER or not raw.startswith(MAGIC):
            raise FormatError(name, "no FLT GRPH header")
        (end,) = struct.unpack_from("<q", raw, len(MAGIC))
        if not _HEADER <= end < len(raw):
            raise FormatError(name, f"manifest offset {end} out of range")
        try:
            manifest = json.loads(raw[end:].decode("utf-8"))
        except ValueError as error:
            raise FormatError(name, f"manifest is no JSON: {error}") from error
        if not isinstance(manifest, dict):
            raise FormatError(name, "manifest is no JSON object")
        return cls(name, raw, end, manifest)

    def array(self, desc: Mapping[str, Any], what: str = "array") -> array[Any]:
        """Decode the array that the descriptor desc points to."""
        code, frame, size = self._frame(desc, what)
        try:
            data = _zstd.decompress(frame, size)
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

    def _frame(self, desc: Mapping[str, Any], what: str) -> tuple[str, bytes, int]:
        """Return the array type code, the compressed bytes and the
        decompressed length of the array that desc points to."""
        try:
            code = _CODES[desc["type"]]
            start = int(desc["startOffset"])
            length = int(desc["compressedLength"])
            size = int(desc["decompressedLength"])
        except (KeyError, TypeError, ValueError) as error:
            raise FormatError(self.path, f"{what}: bad descriptor {desc}") from error
        if start < _HEADER or start + length > self.end:
            raise FormatError(self.path, f"{what}: bytes out of range {desc}")
        return code, self.raw[start : start + length], size

    def strings(self) -> list[str]:
        """Decode the string pool."""
        with Malformed(self.path, "manifest string pool"):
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


def read_file(path: Path) -> FlatgraphFile:
    """Read the flatgraph file at path and decode its manifest.

    Raises:
        FormatError: If the file lacks the header or its manifest is no
            JSON object.
        OSError: If the file cannot be read.
    """
    return FlatgraphFile.from_bytes(str(path), path.read_bytes())
