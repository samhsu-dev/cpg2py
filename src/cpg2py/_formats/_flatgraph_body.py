"""The bytes of a flatgraph file under construction: FlatgraphBody."""

from __future__ import annotations

import json
import struct
from array import array
from typing import Any

from . import _zstd
from ._flatgraph_file import MAGIC, little_endian


class FlatgraphBody:
    """A collection of compressed arrays and a string pool.

    Both belong to one flatgraph file.
    """

    def __init__(self) -> None:
        """Initialize with the header and an empty string pool."""
        self._body = bytearray(MAGIC + bytes(8))
        self._pool: list[str] = []
        self._pool_index: dict[str, int] = {}

    def data(self, ftype: str, data: bytes) -> dict[str, Any]:
        """Append data as one compressed frame.

        Return its descriptor of array type ftype.
        """
        frame = _zstd.compress(data)
        desc = {
            "type": ftype,
            "startOffset": len(self._body),
            "compressedLength": len(frame),
            "decompressedLength": len(data),
        }
        self._body += frame
        return desc

    def array(self, ftype: str, values: array[Any]) -> dict[str, Any]:
        """Append values and return their descriptor."""
        return self.data(ftype, little_endian(values))

    def string(self, value: str) -> int:
        """Return the index of value in the string pool.

        Add value if the pool lacks it.
        """
        index = self._pool_index.get(value)
        if index is None:
            index = self._pool_index[value] = len(self._pool)
            self._pool.append(value)
        return index

    def string_pool(self) -> dict[str, Any]:
        """Append the string pool.

        Return its two manifest entries.
        """
        lengths = array("i", (len(s.encode("utf-8")) for s in self._pool))
        pool = "".join(self._pool).encode("utf-8")
        return {
            "stringPoolLength": self.array("int", lengths),
            "stringPoolBytes": self.data("byte", pool),
        }

    def finish(self, manifest: dict[str, Any]) -> bytes:
        """Return the assembled file.

        The arrays precede manifest. The header holds its offset.
        """
        body = self._body
        struct.pack_into("<q", body, len(MAGIC), len(body))
        return bytes(body + json.dumps(manifest).encode("utf-8"))
