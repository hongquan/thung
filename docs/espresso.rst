Espresso widget
===============

The ``thung.espresso`` extra provides :class:`thung.espresso.RopeTextArea`, a
multi-line editor that mirrors Espresso's built-in ``TextArea`` surface while
storing the document as a native :class:`~thung.Rope`.

.. code-block:: python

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

``RopeTextArea`` exposes ``value``, ``lines``, ``line_count``, ``cursor``,
``cursor_row``, ``cursor_col``, ``set_value``, ``set_cursor``, ``clear``,
``insert_text``, ``toggle_line_numbers``, ``focus``, ``blur``, ``update``, and
``view``. It adds a read-only ``revision`` counter that changes only after a
real document mutation, so parent models can track dirty state without copying
``value``.

``lines`` returns a newly materialized list for compatibility; mutating that
list does not change the document. The widget stores the document as a rope
and does not keep a parallel list of lines.

``set_value`` normalizes CRLF and CR to LF, applies ``max_lines``, and places
the cursor at the end. ``char_limit`` counts Unicode scalar values, including
newlines. Cursor setters clamp to the document; native :class:`~thung.Rope`
methods stay strict. Line counts and ``max_lines`` limits use the native
Rope's line model, so VT, FF, NEL, LS, and PS also break lines (see the
differences below).

Keys
----

See the :doc:`keyboard guide <keys>`.

Rendering
---------

The widget supports placeholders, line numbers, horizontal scrolling, word
wrapping, and wheel scrolling. Wrapped layout is cached by document revision
and effective content width. Unwrapped rendering materializes only visible
lines. The cursor is rendered reverse-video on the complete grapheme cluster,
or on a blank cell at end-of-line. Placeholders render only when the document
is empty.

Differences from the built-in ``TextArea``
------------------------------------------

- The document is a rope, not a mutable ``lines`` list.
- ``lines`` is read-only and returns a copy.
- Line counting follows the native Rope: LF, CRLF, CR, VT, FF, NEL, LS, and PS
  all end a line, while the built-in splits on LF only. ``value`` keeps the
  original separators, so ``'\n'.join(lines)`` equals ``value`` only for
  LF-only documents.
- ``revision`` is provided for dirty tracking.
- ``PasteMsg`` is handled directly, and CRLF/CR paste input is normalized.
- Wide and combining glyphs are clipped and wrapped by terminal cell width.
- Selection, clipboard commands, undo/redo, syntax highlighting, mouse cursor
  placement, and grapheme-cluster editing semantics are not implemented yet.

Example
-------

The repository ships an example editor:

.. code-block:: bash

   uv run python examples/espresso_editor.py

It forwards keys, paste events, and mouse events to the widget, updates its
dimensions on ``WindowSizeMsg``, and uses ``revision`` for its modified badge.
