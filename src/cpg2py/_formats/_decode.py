"""The error of the OverflowDB codecs (``_lzf``, ``_msgpack``,
``_mvstore``) and of the record decoders of the OverflowDB reader."""

from __future__ import annotations


class DecodeError(Exception):
    """Raised for bytes that break the layout a codec decodes. The
    message names the broken element; the OverflowDB reader, which
    knows the file, converts it into a FormatError."""
