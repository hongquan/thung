"""Python bindings to the Ropey text rope.

The native :class:`Rope` type stores Unicode text as a tree of chunks.  Editing
and navigation methods use zero-based Unicode scalar-value indices, matching
Python string indices, and half-open ranges.  Methods raise ``IndexError`` for
out-of-bounds indices and ``ValueError`` for invalid ranges instead of allowing
Rust panics to escape into Python.
"""

from thung._core import Rope

__all__ = ['Rope']
