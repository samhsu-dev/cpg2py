"""OverflowDB reader: the file signature and the read function."""

from __future__ import annotations

__all__ = ["MAGIC", "read"]

from ._mvstore import MAGIC
from ._reader import read
