API reference
=============

thung.Rope
----------

.. py:class:: Rope(text: str = '')
   :module: thung

   A mutable Unicode rope backed by Ropey.

   All indices are zero-based Unicode scalar values (the same unit used by
   Python ``str`` indexing). Ranges are half-open: ``start`` is included and
   ``end`` is excluded. Negative indices are rejected; they are not
   reinterpreted relative to the end of the rope.

   .. py:method:: Rope.__len__() -> int

      Return the number of Unicode scalar values.

   .. py:method:: Rope.__str__() -> str

      Return the complete text unchanged.

   .. py:method:: Rope.__repr__() -> str

      Bounded metadata, never the document body.

   .. py:method:: Rope.to_string() -> str

      Return the complete text unchanged.

   .. py:method:: Rope.len_chars() -> int

      Return the number of Unicode scalar values.

   .. py:method:: Rope.len_bytes() -> int

      Return the number of UTF-8 bytes.

   .. py:method:: Rope.len_lines() -> int

      Return the number of lines, including a final empty line after a
      trailing newline.

   .. py:method:: Rope.len_utf16_cu() -> int

      Return the number of UTF-16 code units.

   .. py:method:: Rope.char(index: int) -> str

      Return the one-character string at ``index`` (one-past-end is not
      allowed).

   .. py:method:: Rope.byte(index: int) -> int

      Return the UTF-8 byte at ``index`` (one-past-end is not allowed).

   .. py:method:: Rope.line(index: int) -> str

      Return line ``index`` including its line ending (one-past-end is not
      allowed).

   .. py:method:: Rope.slice(start: int, end: int) -> str

      Return the text in the half-open scalar range ``start..end``.

      :raises IndexError: Out-of-bounds endpoints.
      :raises ValueError: Reversed or negative ranges.

   .. py:method:: Rope.byte_slice(start: int, end: int) -> str

      Return the text in the half-open UTF-8 byte range ``start..end``.

      :raises IndexError: Out-of-bounds endpoints.
      :raises ValueError: Reversed or negative ranges, or a boundary that is
          not on a UTF-8 character boundary.

   .. py:method:: Rope.insert(index: int, text: str) -> None

      Insert ``text`` at scalar ``index``; ``index == len(self)`` is allowed.

   .. py:method:: Rope.insert_char(index: int, text: str) -> None

      Insert exactly one Unicode scalar at ``index``.

      :raises ValueError: When ``text`` does not contain exactly one scalar.

   .. py:method:: Rope.remove(start: int, end: int) -> None

      Remove the half-open scalar range ``start..end``.

      :raises IndexError: Out-of-bounds endpoints.
      :raises ValueError: Reversed or negative ranges.

   .. py:method:: Rope.replace(start: int, end: int, text: str) -> None

      Replace the half-open scalar range ``start..end`` with ``text``.

      The range is validated before any mutation, so a failed call leaves the
      rope unchanged.

      :raises IndexError: Out-of-bounds endpoints.
      :raises ValueError: Reversed or negative ranges.

   .. py:method:: Rope.clear() -> None

      Remove all text.

   .. py:method:: Rope.split_off(index: int) -> Rope

      Split the rope at ``index`` and return the tail.

      The tail is removed from this rope, matching Ropey's ``split_off``.

   .. py:method:: Rope.append(other: Rope) -> None

      Append ``other`` to this rope.

      Ropey consumes the other rope; after this call ``other`` is empty.

      :raises ValueError: When ``other`` is this rope.

   .. py:method:: Rope.byte_to_char(index: int) -> int

      Convert a UTF-8 byte index to a scalar index (one-past-end allowed).

      A byte inside a multi-byte character maps to the containing character.

   .. py:method:: Rope.char_to_byte(index: int) -> int

      Convert a scalar index to a UTF-8 byte index (one-past-end allowed).

   .. py:method:: Rope.char_to_line(index: int) -> int

      Convert a scalar index to a line index (one-past-end allowed).

   .. py:method:: Rope.line_to_char(index: int) -> int

      Convert a line index to a scalar index (``len_lines()`` is allowed).

   .. py:method:: Rope.byte_to_line(index: int) -> int

      Convert a UTF-8 byte index to a line index (one-past-end allowed).

   .. py:method:: Rope.line_to_byte(index: int) -> int

      Convert a line index to a UTF-8 byte index (``len_lines()`` is
      allowed).

   .. py:method:: Rope.char_to_utf16_cu(index: int) -> int

      Convert a scalar index to a UTF-16 code-unit index (one-past-end
      allowed).

   .. py:method:: Rope.utf16_cu_to_char(index: int) -> int

      Convert a UTF-16 code-unit index to a scalar index (one-past-end
      allowed).

      A code unit inside a surrogate pair maps to the containing character.

thung.espresso
--------------

.. automodule:: thung.espresso
   :members:
