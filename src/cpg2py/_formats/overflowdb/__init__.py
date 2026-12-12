"""OverflowDB reader: the file signature and the read function."""

from __future__ import annotations

from ._mvstore import MAGIC
from ._reader import read

__all__ = ["MAGIC", "read"]
