"""Decoding errors in the OverflowDB reader.

The codecs (``_lzf``, ``_msgpack``, ``_mvstore``) and the record
decoders share this error.
"""

from __future__ import annotations


class DecodeError(Exception):
    """An error in bytes that break the layout a codec decodes.

    The message names the broken element. The OverflowDB reader knows
    the file and converts the error into a FormatError.
    """
