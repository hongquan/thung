"""An Espresso multi-line editor backed by a native :class:`thung.Rope`."""

from collections.abc import Sequence
from dataclasses import dataclass

from espresso.core.keys import KeyMsg, PasteMsg
from espresso.core.mouse import MouseButton, MouseMsg
from espresso.core.tea import Cmd, Model, Msg
from espresso.crema import Style, iter_graphemes, string_width
from espresso.utils import char_index_to_col, col_to_char_index

from thung import Rope

REVERSE = '\033[7m'
RESET = '\033[0m'
# Every line break the native Rope recognizes, CRLF first so it counts once.
LINE_BREAKS = ('\r\n', '\n', '\r', '\v', '\f', '\x85', '\u2028', '\u2029')
SINGLE_LINE_BREAKS = frozenset('\n\r\v\f\x85\u2028\u2029')
GUTTER_SEPARATOR = ' │ '


@dataclass
class _VisualRow:
    """One displayed row, which may be a wrapped segment of a logical line."""

    logical_row: int
    seg_idx: int
    is_first_segment: bool
    is_last_segment: bool
    start_col: int
    end_col: int
    text: str


def normalize_newlines(text: str) -> str:
    """Normalize CRLF and CR line endings to LF.

    Other line breaks are left untouched: the native Rope already recognizes
    them as line boundaries.

    :param text: The raw text to normalize.
    :returns: The text with every CRLF and CR replaced by LF.
    """
    return text.replace('\r\n', '\n').replace('\r', '\n')


def strip_line_ending(line: str) -> str:
    """Remove one trailing line ending from a native Rope line.

    :param line: A line as returned by :meth:`thung.Rope.line`, including its ending.
    :returns: The line without its ending, or ``line`` unchanged when it has none.
    """
    for ending in LINE_BREAKS:
        if line.endswith(ending):
            return line[: -len(ending)]
    return line


def truncate_line_breaks(text: str, max_breaks: int) -> str:
    """Keep only the first ``max_breaks`` line breaks of ``text``.

    The text is cut before the first break that would exceed the limit, so
    the result always contains at most ``max_breaks`` line breaks.

    :param text: The text to limit.
    :param max_breaks: Maximum number of line breaks to keep; a negative limit keeps none.
    :returns: The prefix of ``text`` within the break limit.
    """
    if max_breaks < 0:
        return ''
    count = 0
    position = 0
    length = len(text)
    while position < length:
        is_crlf = text.startswith('\r\n', position)
        if is_crlf or text[position] in SINGLE_LINE_BREAKS:
            if count == max_breaks:
                return text[:position]
            count += 1
            position += 2 if is_crlf else 1
            continue
        position += 1
    return text


class RopeTextArea(Model):
    """Multi-line text editor backed by a Ropey rope.

    The constructor and public surface mirror Espresso's built-in ``TextArea``,
    but the document is a :class:`thung.Rope` rather than a list of strings.
    Cursor positions supplied to ``set_cursor``/``cursor`` are clamped, while
    the native :class:`Rope` API remains strict about indices and ranges.
    """

    def __init__(
        self,
        placeholder: str = '',
        width: int | None = None,
        height: int | None = None,
        show_line_numbers: bool = True,
        tab_size: int = 4,
        char_limit: int | None = None,
        max_lines: int | None = None,
        word_wrap: bool = False,
        style: Style | None = None,
        line_number_style: Style | None = None,
        cursor_line_number_style: Style | None = None,
        placeholder_style: Style | None = None,
    ) -> None:
        """Configure the editor.

        :param placeholder: Text shown while the document is empty.
        :param width: Fixed widget width in cells, or ``None`` to auto-size.
        :param height: Fixed widget height in rows, or ``None`` to auto-size.
        :param show_line_numbers: Whether to render the line-number gutter.
        :param tab_size: Number of spaces inserted by the tab key.
        :param char_limit: Maximum document size in Unicode scalar values, including newlines.
        :param max_lines: Maximum number of lines, counted with native Rope line breaks.
        :param word_wrap: Whether long logical lines wrap into visual rows.
        :param style: Style for the document text.
        :param line_number_style: Style for the line-number gutter.
        :param cursor_line_number_style: Style for the active line number.
        :param placeholder_style: Style for the placeholder text.
        """
        self.rope = Rope()
        self._cursor_idx = 0
        self._preferred_col: int | None = None
        self._word_wrap = False
        self._revision = 0
        self._layout_key: tuple[int, int, bool] | None = None
        self._layout_cache: list[_VisualRow] | None = None
        self._last_layout_signature: tuple[object, ...] | None = None

        self.row_offset = 0
        self.col_offset = 0

        self.placeholder = placeholder
        self.width = width
        self.height = height
        self.show_line_numbers = show_line_numbers
        self.tab_size = tab_size
        self.char_limit = char_limit
        self.max_lines = max_lines
        self.word_wrap = word_wrap
        self.focused = True

        self.style = style or Style().foreground('#FAFAFA')
        self.line_number_style = line_number_style or Style().foreground('#555555')
        self.cursor_line_number_style = cursor_line_number_style or Style().bold(True).foreground('#7D56F4')
        self.placeholder_style = placeholder_style or Style().foreground('#666666')

    # ------------------------------------------------------------------
    # Public state
    # ------------------------------------------------------------------

    def init(self) -> Cmd | None:
        """Initialize component lifecycle (no-op for the text area)."""
        return None

    def focus(self) -> None:
        """Enable keyboard focus and show the cursor."""
        self.focused = True

    def blur(self) -> None:
        """Remove focus and hide the cursor."""
        self.focused = False

    @property
    def revision(self) -> int:
        """Return a counter that changes after actual document mutations.

        :returns: The document revision.
        """
        return self._revision

    @property
    def value(self) -> str:
        """Get the full text content as a single string.

        :returns: The complete document text.
        """
        return self.rope.to_string()

    @value.setter
    def value(self, val: str) -> None:
        """Set the document text; see :meth:`set_value`.

        :param val: The new document text.
        """
        self.set_value(val)

    def set_value(self, val: str) -> None:
        """Set the text content and position the cursor at the end.

        CRLF and CR are normalized to LF.  When ``max_lines`` is set, text
        after the limit is discarded at a native Rope line boundary.

        :param val: The new document text.
        """
        normalized = normalize_newlines(val)
        if self.max_lines is not None:
            normalized = truncate_line_breaks(normalized, self.max_lines - 1)

        if self.rope.to_string() != normalized:
            self._revision += 1
            self._layout_cache = None
        self.rope = Rope(normalized)
        self._cursor_idx = self.rope.len_chars()
        self._preferred_col = None
        self.row_offset = 0
        self.col_offset = 0
        self._adjust_scroll()

    @property
    def lines(self) -> list[str]:
        """Return a newly materialized list of lines without their endings.

        Lines follow the native Rope's line model, so VT, FF, NEL, LS, and PS
        also end a line, unlike the built-in ``TextArea`` which splits on LF
        only.  Mutating the returned list does not mutate the rope.

        :returns: The document lines.
        """
        return [self._line_text(row) for row in range(self.rope.len_lines())]

    @property
    def line_count(self) -> int:
        """Return the number of lines.

        :returns: The line count, including a final empty line after a trailing break.
        """
        return self.rope.len_lines()

    @property
    def word_wrap(self) -> bool:
        """Whether long logical lines wrap into multiple visual rows."""
        return self._word_wrap

    @word_wrap.setter
    def word_wrap(self, value: bool) -> None:
        """Enable or disable wrapping.

        The sticky column depends on the wrapping mode, so it is reset.

        :param value: The new wrapping mode.
        """
        if self._word_wrap != value:
            self._word_wrap = value
            self._preferred_col = None

    @property
    def cursor(self) -> tuple[int, int]:
        """Return the cursor position as ``(row, column)``.

        :returns: The logical cursor position.
        """
        return self._cursor_row, self._cursor_col

    @cursor.setter
    def cursor(self, pos: tuple[int, int]) -> None:
        """Set the cursor position, clamped to the document bounds.

        :param pos: The ``(row, column)`` to move to.
        """
        self.set_cursor(pos[0], pos[1])

    @property
    def cursor_row(self) -> int:
        """Return the logical cursor row.

        :returns: The cursor row.
        """
        return self._cursor_row

    @cursor_row.setter
    def cursor_row(self, row: int) -> None:
        """Move the cursor to ``row``, clamped to the document bounds.

        :param row: The logical row to move to.
        """
        self.set_cursor(row, self._cursor_col)

    @property
    def cursor_col(self) -> int:
        """Return the logical cursor column in Unicode scalar values.

        :returns: The cursor column.
        """
        return self._cursor_col

    @cursor_col.setter
    def cursor_col(self, col: int) -> None:
        """Move the cursor to ``col`` in its current row, clamped to the line length.

        :param col: The column to move to.
        """
        self.set_cursor(self._cursor_row, col)

    def set_cursor(self, row: int, col: int) -> None:
        """Set the cursor position, clamping to the document bounds.

        :param row: The logical row to move to.
        :param col: The column within the row to move to.
        """
        row = max(0, min(row, self.rope.len_lines() - 1))
        col = max(0, min(col, len(self._line_text(row))))
        self._cursor_idx = self.rope.line_to_char(row) + col
        self._preferred_col = None
        self._adjust_scroll()

    def toggle_line_numbers(self) -> None:
        """Toggle line numbering display."""
        self.show_line_numbers = not self.show_line_numbers
        self._adjust_scroll()

    def clear(self) -> None:
        """Clear all content and reset the cursor and scroll offsets."""
        if self.rope.len_chars() != 0:
            self._revision += 1
            self._layout_cache = None
        self.rope = Rope()
        self._cursor_idx = 0
        self._preferred_col = None
        self.row_offset = 0
        self.col_offset = 0

    def insert_text(self, text: str) -> None:
        """Insert text at the cursor, honoring ``char_limit`` and ``max_lines``.

        Newlines are normalized to LF.  Limits truncate the inserted text at
        Unicode scalar boundaries and preserve the existing suffix.

        :param text: The text to insert at the cursor.
        """
        if not text:
            return

        normalized = normalize_newlines(text)
        if self.char_limit is not None:
            allowed = self.char_limit - self.rope.len_chars()
            if allowed <= 0:
                return
            if len(normalized) > allowed:
                normalized = normalized[:allowed]

        if not normalized:
            return

        if self.max_lines is not None:
            available = self.max_lines - self.rope.len_lines()
            normalized = truncate_line_breaks(normalized, max(0, available))

        if not normalized:
            return

        self.rope.insert(self._cursor_idx, normalized)
        self._cursor_idx += len(normalized)
        self._preferred_col = None
        self._revision += 1
        self._layout_cache = None
        self._adjust_scroll()

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(self, msg: Msg) -> tuple[RopeTextArea, Cmd | None]:
        """Process keyboard, paste, and mouse-wheel messages.

        :param msg: The Espresso message to handle.
        :returns: This model and a command to run, or ``None``.
        """
        if not self.focused:
            return self, None

        content_w = self._content_width()

        match msg:
            case PasteMsg(text=text):
                self.insert_text(text)
                return self, None

            case KeyMsg(key='up'):
                self._move_vertical(-1, content_w)
                return self, None

            case KeyMsg(key='down'):
                self._move_vertical(1, content_w)
                return self, None

            case KeyMsg(key='pageup'):
                self._move_vertical(-(self.height if self.height is not None else 10), content_w)
                return self, None

            case KeyMsg(key='pagedown'):
                self._move_vertical(self.height if self.height is not None else 10, content_w)
                return self, None

            case KeyMsg(key='left'):
                if self._cursor_idx > 0:
                    self._cursor_idx -= 1
                self._preferred_col = None
                self._adjust_scroll()
                return self, None

            case KeyMsg(key='right'):
                if self._cursor_idx < self.rope.len_chars():
                    self._cursor_idx += 1
                self._preferred_col = None
                self._adjust_scroll()
                return self, None

            case KeyMsg(key='home' | 'ctrl+a'):
                self._move_home(content_w)
                return self, None

            case KeyMsg(key='end' | 'ctrl+e'):
                self._move_end(content_w)
                return self, None

            case KeyMsg(key='enter'):
                self.insert_text('\n')
                return self, None

            case KeyMsg(key='backspace'):
                if self._cursor_idx > 0:
                    self.rope.remove(self._cursor_idx - 1, self._cursor_idx)
                    self._cursor_idx -= 1
                    self._preferred_col = None
                    self._revision += 1
                    self._layout_cache = None
                    self._adjust_scroll()
                return self, None

            case KeyMsg(key='delete'):
                if self._cursor_idx < self.rope.len_chars():
                    self.rope.remove(self._cursor_idx, self._cursor_idx + 1)
                    self._preferred_col = None
                    self._revision += 1
                    self._layout_cache = None
                    self._adjust_scroll()
                return self, None

            case KeyMsg(key='tab'):
                self.insert_text(' ' * self.tab_size)
                return self, None

            case MouseMsg(button=MouseButton.WHEEL_UP):
                if self.row_offset > 0:
                    self.row_offset -= 1
                return self, None

            case MouseMsg(button=MouseButton.WHEEL_DOWN):
                max_offset = self._max_row_offset(content_w)
                if self.row_offset < max_offset:
                    self.row_offset += 1
                return self, None

            case KeyMsg(key=k) if k.char is not None and not (k.ctrl or k.alt):
                self.insert_text(k.char)
                return self, None

        return self, None

    # ------------------------------------------------------------------
    # Cursor movement helpers
    # ------------------------------------------------------------------

    @property
    def _cursor_row(self) -> int:
        return self.rope.char_to_line(self._cursor_idx)

    @property
    def _cursor_col(self) -> int:
        row = self._cursor_row
        return self._cursor_idx - self.rope.line_to_char(row)

    def _line_text(self, row: int) -> str:
        return strip_line_ending(self.rope.line(row))

    def _line_start(self, row: int) -> int:
        return self.rope.line_to_char(row)

    def _move_vertical(self, delta: int, content_w: int | None) -> None:
        if self.word_wrap and content_w is not None:
            rows = self._visual_rows(content_w)
            v_row, v_col, _ = self._find_cursor_visual(rows)
            preferred = self._preferred_col if self._preferred_col is not None else v_col
            target_idx = max(0, min(v_row + delta, len(rows) - 1))
            target = rows[target_idx]
            segment_len = target.end_col - target.start_col
            col = min(segment_len, preferred)
            self._cursor_idx = self._line_start(target.logical_row) + target.start_col + col
            self._preferred_col = preferred
        else:
            row = self._cursor_row
            col = self._cursor_col
            preferred = self._preferred_col if self._preferred_col is not None else col
            target_row = max(0, min(row + delta, self.rope.len_lines() - 1))
            target_len = len(self._line_text(target_row))
            self._cursor_idx = self._line_start(target_row) + min(preferred, target_len)
            self._preferred_col = preferred

        self._adjust_scroll()

    def _move_home(self, content_w: int | None) -> None:
        if self.word_wrap and content_w is not None:
            rows = self._visual_rows(content_w)
            v_row, _, _ = self._find_cursor_visual(rows)
            v = rows[v_row]
            self._cursor_idx = self._line_start(v.logical_row) + v.start_col
        else:
            self._cursor_idx = self._line_start(self._cursor_row)
        self._preferred_col = None
        self._adjust_scroll()

    def _move_end(self, content_w: int | None) -> None:
        if self.word_wrap and content_w is not None:
            rows = self._visual_rows(content_w)
            v_row, _, _ = self._find_cursor_visual(rows)
            v = rows[v_row]
            end_col = v.end_col if v.is_last_segment else max(v.start_col, v.end_col - 1)
            self._cursor_idx = self._line_start(v.logical_row) + end_col
        else:
            row = self._cursor_row
            self._cursor_idx = self._line_start(row) + len(self._line_text(row))
        self._preferred_col = None
        self._adjust_scroll()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _gutter_width(self) -> int:
        return max(2, len(str(self.rope.len_lines()))) if self.show_line_numbers else 0

    def _gutter_total_width(self) -> int:
        return self._gutter_width() + len(GUTTER_SEPARATOR) if self.show_line_numbers else 0

    def _content_width(self) -> int | None:
        if self.width is None:
            return None
        return max(1, self.width - self._gutter_total_width())

    def _max_row_offset(self, content_w: int | None) -> int:
        if self.height is None:
            return 0
        if self.word_wrap and content_w is not None:
            total = len(self._visual_rows(content_w))
        else:
            total = self.rope.len_lines()
        return max(0, total - self.height)

    def _visual_segments(self, line: str, max_w: int) -> list[tuple[int, int, str]]:
        if not line:
            return [(0, 0, '')]
        if string_width(line) <= max_w:
            return [(0, len(line), line)]

        clusters = list(iter_graphemes(line))
        segments: list[tuple[int, int, str]] = []
        cluster_idx = 0
        char_pos = 0
        n = len(clusters)

        while cluster_idx < n:
            start_char = char_pos
            width = 0
            consumed_chars = 0
            probe = cluster_idx
            while probe < n:
                cluster, cluster_w = clusters[probe]
                if width + cluster_w > max_w and consumed_chars > 0:
                    break
                width += cluster_w
                consumed_chars += len(cluster)
                probe += 1

            if probe >= n:
                segments.append((start_char, len(line), line[start_char:]))
                break

            chunk = line[start_char : start_char + consumed_chars]
            last_space = chunk.rfind(' ')
            if last_space > 0:
                break_len = last_space + 1
            else:
                break_len = max(1, consumed_chars)

            # Expand the break to a grapheme boundary.
            consumed = 0
            while cluster_idx < n and consumed < break_len:
                consumed += len(clusters[cluster_idx][0])
                cluster_idx += 1
            end_char = start_char + consumed
            segments.append((start_char, end_char, line[start_char:end_char]))
            char_pos = end_char

        return segments or [(0, 0, '')]

    def _visual_rows(self, content_w: int) -> list[_VisualRow]:
        key = (self._revision, content_w, self.word_wrap)
        if self._layout_cache is not None and self._layout_key == key:
            return self._layout_cache

        rows: list[_VisualRow] = []
        for logical_row in range(self.rope.len_lines()):
            line = self._line_text(logical_row)
            segments = self._visual_segments(line, content_w)
            last_idx = len(segments) - 1
            for seg_idx, (start_col, end_col, text) in enumerate(segments):
                rows.append(
                    _VisualRow(
                        logical_row=logical_row,
                        seg_idx=seg_idx,
                        is_first_segment=seg_idx == 0,
                        is_last_segment=seg_idx == last_idx,
                        start_col=start_col,
                        end_col=end_col,
                        text=text,
                    )
                )

        self._layout_key = key
        self._layout_cache = rows
        return rows

    def _find_cursor_visual(self, rows: Sequence[_VisualRow]) -> tuple[int, int, int]:
        row = self._cursor_row
        col = self._cursor_col

        for v_idx, v in enumerate(rows):
            if v.logical_row != row:
                continue
            if v.start_col <= col < v.end_col:
                return v_idx, col - v.start_col, v.start_col
            if col == v.end_col and v.is_last_segment:
                return v_idx, v.end_col - v.start_col, v.start_col

        for v_idx in range(len(rows) - 1, -1, -1):
            v = rows[v_idx]
            if v.logical_row == row:
                return v_idx, max(0, col - v.start_col), v.start_col

        return 0, 0, 0

    def _adjust_scroll(self) -> None:
        self._cursor_idx = max(0, min(self._cursor_idx, self.rope.len_chars()))
        content_w = self._content_width()

        if self.word_wrap and content_w is not None:
            self.col_offset = 0
            rows = self._visual_rows(content_w)
            v_row, _, _ = self._find_cursor_visual(rows)
            if self.height is not None:
                if v_row < self.row_offset:
                    self.row_offset = v_row
                elif v_row >= self.row_offset + self.height:
                    self.row_offset = v_row - self.height + 1
                self.row_offset = max(0, min(self.row_offset, max(0, len(rows) - self.height)))
            else:
                self.row_offset = 0
            return

        row = self._cursor_row
        if self.height is not None:
            if row < self.row_offset:
                self.row_offset = row
            elif row >= self.row_offset + self.height:
                self.row_offset = row - self.height + 1
            self.row_offset = max(0, min(self.row_offset, max(0, self.rope.len_lines() - self.height)))
        else:
            self.row_offset = 0

        if content_w is None:
            self.col_offset = 0
            return

        line = self._line_text(row)
        col = self._cursor_col
        if string_width(line) <= content_w:
            self.col_offset = 0
            return

        start_cell = char_index_to_col(line, self.col_offset)
        cursor_cell = char_index_to_col(line, col)

        if cursor_cell < start_cell:
            self.col_offset = col
        elif cursor_cell >= start_cell + content_w:
            target_cell = max(0, cursor_cell - content_w + 1)
            self.col_offset = col_to_char_index(line, target_cell, clamp=True, snap='start')
        self.col_offset = max(0, min(self.col_offset, len(line)))

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def view(self) -> str:
        """Render the visible text, gutter, and cursor.

        :returns: The rendered widget as an ANSI string.
        """
        if self.width is not None and self.width <= 0:
            return ''
        if self.height is not None and self.height <= 0:
            return ''

        signature = (
            self.width,
            self.height,
            self.show_line_numbers,
            self.word_wrap,
            self._revision,
        )
        if signature != self._last_layout_signature:
            self._last_layout_signature = signature
            self._adjust_scroll()

        if self.rope.len_chars() == 0 and self.placeholder:
            return self._render_placeholder()

        content_w = self._content_width()
        if self.word_wrap and content_w is not None:
            return self._render_wrapped(content_w)
        return self._render_unwrapped(content_w)

    def _render_placeholder(self) -> str:
        gutter_w = self._gutter_width()
        gutter_total_w = self._gutter_total_width()
        placeholder_lines = self.placeholder.splitlines() or ['']
        output: list[str] = []

        for i, placeholder_line in enumerate(placeholder_lines):
            if self.height is not None and i >= self.height:
                break

            prefix = ''
            if self.show_line_numbers:
                num_str = f'{i + 1:>{gutter_w}}{GUTTER_SEPARATOR}'
                style = self.cursor_line_number_style if self.focused and i == 0 else self.line_number_style
                prefix = style.render(num_str)

            if self.focused and i == 0:
                cursor_char = placeholder_line[0] if placeholder_line else ' '
                rest = placeholder_line[1:] if len(placeholder_line) > 1 else ''
                text = f'{REVERSE}{cursor_char}{RESET}{self.placeholder_style.render(rest)}'
            else:
                text = self.placeholder_style.render(placeholder_line)

            line_str = prefix + text
            output.append(self._pad_line(line_str))

        return self._pad_height(output, gutter_total_w)

    def _render_unwrapped(self, content_w: int | None) -> str:
        total_lines = self.rope.len_lines()
        gutter_w = self._gutter_width()
        gutter_total_w = self._gutter_total_width()

        if self.height is not None:
            end_row = min(total_lines, self.row_offset + self.height)
            rows = range(self.row_offset, end_row)
        else:
            rows = range(total_lines)

        cursor_row = self._cursor_row if self.focused else -1
        cursor_col = self._cursor_col if self.focused else None
        output: list[str] = []

        for row in rows:
            line = self._line_text(row)
            if content_w is None:
                clip_w = string_width(line) + 1
                start_char = 0
            else:
                clip_w = content_w
                start_char = self.col_offset

            cursor = cursor_col if row == cursor_row else None
            text = self._render_content(line, start_char, clip_w, cursor)
            prefix = ''
            if self.show_line_numbers:
                num_str = f'{row + 1:>{gutter_w}}{GUTTER_SEPARATOR}'
                style = self.cursor_line_number_style if row == cursor_row else self.line_number_style
                prefix = style.render(num_str)
            output.append(self._pad_line(prefix + text))

        return self._pad_height(output, gutter_total_w)

    def _render_wrapped(self, content_w: int) -> str:
        gutter_w = self._gutter_width()
        gutter_total_w = self._gutter_total_width()
        rows = self._visual_rows(content_w)
        cursor_v_row, _, _ = self._find_cursor_visual(rows)
        cursor_row = self._cursor_row

        if self.height is not None:
            end_idx = min(len(rows), self.row_offset + self.height)
            visible = list(enumerate(rows[self.row_offset : end_idx], start=self.row_offset))
        else:
            visible = list(enumerate(rows))

        output: list[str] = []
        for actual_v_idx, v in visible:
            prefix = ''
            if self.show_line_numbers:
                if v.is_first_segment:
                    num_str = f'{v.logical_row + 1:>{gutter_w}}{GUTTER_SEPARATOR}'
                    style = self.cursor_line_number_style if v.logical_row == cursor_row else self.line_number_style
                else:
                    num_str = f'{" " * gutter_w}{GUTTER_SEPARATOR}'
                    style = self.line_number_style
                prefix = style.render(num_str)

            cursor = None
            if self.focused and actual_v_idx == cursor_v_row:
                cursor = self._cursor_col - v.start_col
            text = self._render_content(v.text, 0, content_w, cursor)
            output.append(self._pad_line(prefix + text))

        return self._pad_height(output, gutter_total_w)

    def _render_content(self, line: str, start_char: int, content_w: int, cursor_col: int | None) -> str:
        """Render a line slice by terminal cells, optionally inverting one cluster."""
        clusters: list[tuple[str, int, int, int, int, int]] = []
        char_pos = 0
        cell_pos = 0
        for cluster, cluster_w in iter_graphemes(line):
            start = char_pos
            end = start + len(cluster)
            clusters.append((cluster, start, end, cell_pos, cell_pos + cluster_w, cluster_w))
            char_pos = end
            cell_pos += cluster_w

        start_cell = char_index_to_col(line, start_char)
        limit_cell = start_cell + content_w
        parts: list[str] = []
        plain: list[str] = []
        used_cells = 0
        cursor_rendered = False

        for cluster, cluster_start, cluster_end, cell_start, cell_end, cluster_w in clusters:
            if cell_end <= start_cell:
                continue
            if used_cells > 0 and cell_start >= limit_cell:
                break
            if used_cells > 0 and used_cells + cluster_w > content_w:
                break

            is_cursor = cursor_col is not None and cluster_start <= cursor_col < cluster_end
            if is_cursor:
                if plain:
                    parts.append(self.style.render(''.join(plain)))
                    plain = []
                parts.append(f'{REVERSE}{cluster}{RESET}')
                cursor_rendered = True
            else:
                plain.append(cluster)
            used_cells += cluster_w

        if cursor_col is not None and not cursor_rendered and cursor_col >= len(line):
            cursor_cell = char_index_to_col(line, cursor_col)
            if start_cell <= cursor_cell < limit_cell:
                if plain:
                    parts.append(self.style.render(''.join(plain)))
                    plain = []
                parts.append(f'{REVERSE} {RESET}')

        if plain:
            parts.append(self.style.render(''.join(plain)))
        return ''.join(parts)

    def _pad_line(self, line_str: str) -> str:
        if self.width is not None:
            diff = self.width - string_width(line_str)
            if diff > 0:
                return line_str + ' ' * diff
        return line_str

    def _pad_height(self, output: list[str], gutter_total_w: int) -> str:
        if self.height is not None:
            pad_w = self.width if self.width is not None else gutter_total_w
            while len(output) < self.height:
                output.append(' ' * pad_w)
        return '\n'.join(output)
