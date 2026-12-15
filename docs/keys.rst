Keyboard guide
==============

Keys handled by :class:`thung.espresso.RopeTextArea`:

.. list-table::
   :header-rows: 1

   * - Key
     - Action
   * - Printable characters, :class:`~espresso.core.keys.PasteMsg`
     - Insert text at the cursor
   * - :kbd:`enter`
     - Insert a newline
   * - :kbd:`tab`
     - Insert ``tab_size`` spaces
   * - :kbd:`backspace`, :kbd:`delete`
     - Remove the preceding/following scalar
   * - :kbd:`left`, :kbd:`right`
     - Move one scalar, crossing line boundaries
   * - :kbd:`up`, :kbd:`down`
     - Move one logical or wrapped visual row
   * - :kbd:`home`, :kbd:`ctrl+a`
     - Start of the logical line or visual segment
   * - :kbd:`end`, :kbd:`ctrl+e`
     - End of the logical line or visual segment
   * - :kbd:`pageup`, :kbd:`pagedown`
     - Move by ``height`` rows (or 10 when unset)
   * - Mouse wheel up/down
     - Scroll the viewport

Input, paste, and wheel messages are ignored while the widget is blurred.
Editing and navigation operate on scalar offsets. Rendering uses terminal cell
widths, so wide CJK characters and emoji clusters are never sliced.
