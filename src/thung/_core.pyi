class Rope:
    """A mutable Unicode rope backed by Ropey.

    All indices are zero-based Unicode scalar values (the same unit used by
    Python ``str`` indexing).  Ranges are half-open: ``start`` is included and
    ``end`` is excluded.  Negative indices are rejected; they are not
    reinterpreted relative to the end of the rope.
    """

    def __init__(self, text: str = '') -> None: ...
    def __len__(self) -> int:
        """Return the number of Unicode scalar values."""

    def to_string(self) -> str:
        """Return the complete text unchanged."""

    def len_chars(self) -> int:
        """Return the number of Unicode scalar values."""

    def len_bytes(self) -> int:
        """Return the number of UTF-8 bytes."""

    def len_lines(self) -> int:
        """Return the number of lines, including a final empty line after a trailing newline."""

    def len_utf16_cu(self) -> int:
        """Return the number of UTF-16 code units."""

    def char(self, index: int) -> str:
        """Return the one-character string at ``index`` (one-past-end is not allowed)."""

    def byte(self, index: int) -> int:
        """Return the UTF-8 byte at ``index`` (one-past-end is not allowed)."""

    def line(self, index: int) -> str:
        """Return line ``index`` including its line ending (one-past-end is not allowed)."""

    def slice(self, start: int, end: int) -> str:
        """Return the text in the half-open scalar range ``start..end``.

        Raises ``IndexError`` for out-of-bounds endpoints and ``ValueError``
        for reversed or negative ranges.
        """

    def byte_slice(self, start: int, end: int) -> str:
        """Return the text in the half-open UTF-8 byte range ``start..end``.

        Raises ``IndexError`` for out-of-bounds endpoints, ``ValueError`` for
        reversed or negative ranges, and ``ValueError`` when a boundary is not
        on a UTF-8 character boundary.
        """

    def insert(self, index: int, text: str) -> None:
        """Insert ``text`` at scalar ``index``; ``index == len(self)`` is allowed."""

    def insert_char(self, index: int, text: str) -> None:
        """Insert exactly one Unicode scalar at ``index``.

        Raises ``ValueError`` when ``text`` does not contain exactly one scalar.
        """

    def remove(self, start: int, end: int) -> None:
        """Remove the half-open scalar range ``start..end``.

        Raises ``IndexError`` for out-of-bounds endpoints and ``ValueError``
        for reversed or negative ranges.
        """

    def replace(self, start: int, end: int, text: str) -> None:
        """Replace the half-open scalar range ``start..end`` with ``text``.

        The range is validated before any mutation, so a failed call leaves the
        rope unchanged.  Raises ``IndexError`` for out-of-bounds endpoints and
        ``ValueError`` for reversed or negative ranges.
        """

    def clear(self) -> None:
        """Remove all text."""

    def split_off(self, index: int) -> Rope:
        """Split the rope at ``index`` and return the tail.

        The tail is removed from this rope, matching Ropey's ``split_off``.
        """

    def append(self, other: Rope) -> None:
        """Append ``other`` to this rope.

        Ropey consumes the other rope; after this call ``other`` is empty.
        Raises ``ValueError`` when ``other`` is this rope.
        """

    def byte_to_char(self, index: int) -> int:
        """Convert a UTF-8 byte index to a scalar index (one-past-end allowed).

        A byte inside a multi-byte character maps to the containing character.
        """

    def char_to_byte(self, index: int) -> int:
        """Convert a scalar index to a UTF-8 byte index (one-past-end allowed)."""

    def char_to_line(self, index: int) -> int:
        """Convert a scalar index to a line index (one-past-end allowed)."""

    def line_to_char(self, index: int) -> int:
        """Convert a line index to a scalar index (``len_lines()`` is allowed)."""

    def byte_to_line(self, index: int) -> int:
        """Convert a UTF-8 byte index to a line index (one-past-end allowed)."""

    def line_to_byte(self, index: int) -> int:
        """Convert a line index to a UTF-8 byte index (``len_lines()`` is allowed)."""

    def char_to_utf16_cu(self, index: int) -> int:
        """Convert a scalar index to a UTF-16 code-unit index (one-past-end allowed)."""

    def utf16_cu_to_char(self, index: int) -> int:
        """Convert a UTF-16 code-unit index to a scalar index (one-past-end allowed).

        A code unit inside a surrogate pair maps to the containing character.
        """
