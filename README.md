# Thung

Python bindings to [Ropey](https://crates.io/crates/ropey) built with PyO3, plus
an [Espresso](https://pypi.org/project/espressoTUI/) text-area widget backed by
the native rope.

Thung is Vietnamese for rope (dây thừng), a nod to Ropey, the Rust crate this
package binds to.

Ropey stores text as a tree of chunks, so inserting, removing, and slicing large
documents does not copy the whole document. The Python API exposes those
operations without allowing Rust panics to escape on ordinary invalid input.

## Installation

The native binding has no TUI dependency:

```bash
pip install thung
```

Install the Espresso widget extra when you want `thung.espresso`:

```bash
pip install "thung[espresso]"
```

Building from source requires Rust, Python 3.14 or newer, and Maturin:

```bash
uv sync --group dev --group lint --extra espresso
uv run maturin develop --extras espresso
```

## Native quick start

```python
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
```

## Native API

All indices are zero-based Unicode scalar values, the same unit used by Python
`str` indexing. Ranges are half-open (`start` included, `end` excluded). Negative
indices are rejected rather than interpreted from the end.

| Area | API | Notes |
|---|---|---|
| Construction | `Rope(text="")` | Build from a Python string. |
| Conversion | `str(rope)`, `to_string()` | Return the full text unchanged. |
| Debug | `repr(rope)` | Bounded metadata, never the document body. |
| Length | `len(rope)`, `len_chars()`, `len_bytes()`, `len_lines()`, `len_utf16_cu()` | `len()` counts scalars. |
| Fetch | `char(i)`, `byte(i)`, `line(i)` | One-past-end is not allowed. `line()` keeps its line ending. |
| Slices | `slice(start, end)`, `byte_slice(start, end)` | Empty ranges are valid. |
| Editing | `insert(i, text)`, `insert_char(i, text)`, `remove(start, end)`, `replace(start, end, text)`, `clear()` | In-place mutation. `insert` permits `i == len(rope)`. |
| Structure | `split_off(i)`, `append(other)` | Ropey-style split and move-append; `other` becomes empty. `append` raises `ValueError` for the rope itself. |
| Char/byte | `byte_to_char(i)`, `char_to_byte(i)` | Conversion indices permit one-past-end. |
| Char/line | `char_to_line(i)`, `line_to_char(i)` | `line_to_char(len_lines())` is allowed. |
| Byte/line | `byte_to_line(i)`, `line_to_byte(i)` | Ropey's one-past-end rules apply. |
| UTF-16 | `char_to_utf16_cu(i)`, `utf16_cu_to_char(i)` | Useful for editor and protocol integrations. |

`byte_to_char` follows Ropey: a byte inside a multi-byte UTF-8 sequence maps to
the character containing it. Likewise, `utf16_cu_to_char` maps the second code
unit of a surrogate pair to the containing character.

### Line endings

The native binding preserves text and line endings exactly. Ropey recognizes LF,
CRLF, lone CR, and the Unicode line separators VT, FF, NEL, LS, and PS. Lines
include their terminators, and a trailing line ending creates a final empty
line.

### Errors

- Out-of-bounds scalar, byte, line, UTF-16, or range indices raise `IndexError`.
- Reversed ranges, negative range endpoints, and byte ranges that split a UTF-8
  character raise `ValueError`.
- Wrong Python argument types raise `TypeError`.
- Native methods never reinterpret negative indices relative to the end.
- `replace` validates the whole range before mutating, so a failed call leaves
  the rope unchanged.

## Espresso widget

```python
from espresso import KeyMsg, Program, Model
from thung.espresso import RopeTextArea


class App(Model):
    def __init__(self) -> None:
        self.editor = RopeTextArea(
            placeholder='Start typing...',
            width=60,
            height=12,
            show_line_numbers=True,
            word_wrap=True,
        )
        self.editor.set_value('Hello, rope!\n')

    def update(self, msg):
        if isinstance(msg, KeyMsg) and msg.key == 'ctrl+q':
            from espresso import quit_app
            return self, quit_app
        self.editor, cmd = self.editor.update(msg)
        return self, cmd

    def view(self) -> str:
        return self.editor.view()


Program(App()).run()
```

`RopeTextArea` mirrors Espresso's built-in `TextArea` surface: `value`, `lines`,
`line_count`, `cursor`, `cursor_row`, `cursor_col`, `set_value`, `set_cursor`,
`clear`, `insert_text`, `toggle_line_numbers`, `focus`, `blur`, `update`, and
`view`. It adds a read-only `revision` counter that changes only after a real
document mutation, so parent models can track dirty state without copying
`value`.

`lines` returns a newly materialized list for compatibility; mutating that list
does not change the document. The widget stores the document as a rope and does
not keep a parallel list of lines.

`set_value` normalizes CRLF and CR to LF, applies `max_lines`, and places the
cursor at the end. `char_limit` counts Unicode scalar values, including
newlines. Cursor setters clamp to the document; native `Rope` methods stay
strict. Line counts and `max_lines` limits use the native Rope's line model, so
VT, FF, NEL, LS, and PS also break lines (see the differences below).

### Supported keys

| Key | Action |
|---|---|
| printable characters, `PasteMsg` | Insert text at the cursor |
| `enter` | Insert a newline |
| `tab` | Insert `tab_size` spaces |
| `backspace`, `delete` | Remove the preceding/following scalar |
| `left`, `right` | Move one scalar, crossing line boundaries |
| `up`, `down` | Move one logical or wrapped visual row |
| `home`, `ctrl+a` | Start of the logical line or visual segment |
| `end`, `ctrl+e` | End of the logical line or visual segment |
| `pageup`, `pagedown` | Move by `height` rows (or 10 when unset) |
| mouse wheel up/down | Scroll the viewport |

Input, paste, and wheel messages are ignored while the widget is blurred.
Editing and navigation operate on scalar offsets. Rendering uses terminal cell
widths, so wide CJK characters and emoji clusters are never sliced.

### Rendering

The widget supports placeholders, line numbers, horizontal scrolling, word
wrapping, and wheel scrolling. Wrapped layout is cached by document revision and
effective content width. Unwrapped rendering materializes only visible lines.
The cursor is rendered reverse-video on the complete grapheme cluster, or on a
blank cell at end-of-line. Placeholders render only when the document is empty.

### Differences from the built-in `TextArea`

- The document is a rope, not a mutable `lines` list.
- `lines` is read-only and returns a copy.
- Line counting follows the native Rope: LF, CRLF, CR, VT, FF, NEL, LS, and PS
  all end a line, while the built-in splits on LF only. `value` keeps the
  original separators, so `'\n'.join(lines)` equals `value` only for
  LF-only documents.
- `revision` is provided for dirty tracking.
- `PasteMsg` is handled directly, and CRLF/CR paste input is normalized.
- Wide and combining glyphs are clipped and wrapped by terminal cell width.
- Selection, clipboard commands, undo/redo, syntax highlighting, mouse cursor
  placement, and grapheme-cluster editing semantics are not implemented yet.

## Example

```bash
uv run python examples/espresso_editor.py
```

The example forwards keys, paste events, and mouse events to the widget, updates
its dimensions on `WindowSizeMsg`, and uses `revision` for its modified badge.

## Development

```bash
uv sync --group dev --group lint --extra espresso
uv run maturin develop --extras espresso
uv run pytest
uv run ruff format --check python tests examples
uv run ruff check python tests examples
uv run zuban check python tests examples
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
uv build
```

The test suite covers native boundary behavior, Unicode conversions, randomized
differential editing against a Python `str`, widget editing/navigation/limits,
paste handling, wrapping, Unicode cell widths, and cold/warm layout-cache
equivalence.
