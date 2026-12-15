Native usage
============

All indices are zero-based Unicode scalar values, the same unit used by Python
``str`` indexing. Ranges are half-open (``start`` included, ``end`` excluded).
Negative indices are rejected rather than interpreted from the end.

Quick start
-----------

.. code-block:: python

   from thung import Rope

   rope = Rope('hello world')
   rope.insert(5, ',')
   rope.remove(0, 1)
   print(rope)            # ello, world
   print(len(rope))       # 11 Unicode scalar values
   print(rope.len_bytes())  # 11 UTF-8 bytes
   print(rope.line(0))    # 'ello, world'

   tail = rope.split_off(5)
   rope.append(tail)
   print(rope.slice(0, 5))  # 'ello,'

The full method reference is in the :doc:`API reference <api>`.

Line endings
------------

The native binding preserves text and line endings exactly. Ropey recognizes
LF, CRLF, lone CR, and the Unicode line separators VT, FF, NEL, LS, and PS.
Lines include their terminators, and a trailing line ending creates a final
empty line.

Errors
------

- Out-of-bounds scalar, byte, line, UTF-16, or range indices raise
  ``IndexError``.
- Reversed ranges, negative range endpoints, and byte ranges that split a
  UTF-8 character raise ``ValueError``.
- Wrong Python argument types raise ``TypeError``.
- Native methods never reinterpret negative indices relative to the end.
- ``replace`` validates the whole range before mutating, so a failed call
  leaves the rope unchanged.
