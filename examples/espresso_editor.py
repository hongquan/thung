#!/usr/bin/env python3
"""Interactive editor demo using the Ropey-backed Espresso text area."""

from datetime import datetime

from espresso import Cmd, KeyMsg, Model, MouseMsg, Msg, PasteMsg, Program, WindowSizeMsg, quit_app
from espresso.beans import Help, KeyBinding, Stopwatch, StopwatchTickMsg
from espresso.crema import ROUNDED_BORDER, Align, Style, join_vertical, string_width

from thung.espresso import RopeTextArea

SAMPLE_CODE = """# Thung + Espresso
# A Ropey-backed editor: edits are O(log n) rope splices.

def brew(shots: int = 2) -> str:
    return f"{shots} shots of Arabica"

if __name__ == "__main__":
    print(brew())
"""


class EditorKeyMap:
    """Keybindings shown in the help bar."""

    def __init__(self) -> None:
        self.save = KeyBinding('ctrl+s', 'save')
        self.preview = KeyBinding('ctrl+p', 'preview')
        self.line_nums = KeyBinding('ctrl+l', 'line numbers')
        self.toggle_help = KeyBinding('ctrl+h', 'help')
        self.quit = KeyBinding('ctrl+q', 'quit')
        self.nav = KeyBinding('arrows', 'navigate')
        self.page = KeyBinding('pgup/pgdn', 'page')
        self.tab = KeyBinding('tab', 'indent')

    def short_help(self) -> list[KeyBinding]:
        """Return the keybindings shown in the short help bar.

        :returns: The short-help keybindings.
        """
        return [self.save, self.preview, self.line_nums, self.toggle_help, self.quit]

    def full_help(self) -> list[list[KeyBinding]]:
        """Return the keybindings laid out as rows of the full help panel.

        :returns: The help rows.
        """
        return [
            [self.save, self.preview, self.line_nums],
            [self.toggle_help, self.quit, self.nav, self.page, self.tab],
        ]


class EditorApp(Model):
    def __init__(self) -> None:
        self.filename = 'brew.py'
        self.status_message = 'Ready'
        self.is_modified = False
        self.preview_mode = False

        self.textarea = RopeTextArea(
            placeholder='Type your code here...',
            show_line_numbers=True,
            width=76,
            height=16,
        )
        self.textarea.set_value(SAMPLE_CODE)

        self.preview_source = SAMPLE_CODE

        self.keymap = EditorKeyMap()
        self.help = Help(self.keymap, width=78)
        self.stopwatch = Stopwatch(interval=0.5, auto_start=True)

        self.title_style = Style().bold(True).foreground('#FFFFFF').background('#7D56F4').padding(0, 1)
        self.file_style = Style().bold(True).foreground('#00D7D7')
        self.box_style = Style().border(ROUNDED_BORDER).border_foreground('#7D56F4')
        self.status_bar_style = Style().background('#222222').foreground('#CCCCCC')
        self.saved_style = Style().bold(True).foreground('#00E676')
        self.modified_style = Style().bold(True).foreground('#FFAA00')

    def init(self) -> Cmd | None:
        """Start the session stopwatch.

        :returns: The stopwatch's init command.
        """
        return self.stopwatch.init()

    def update(self, msg: Msg) -> tuple[EditorApp, Cmd | None]:
        """Handle window, key, and stopwatch messages for the demo.

        :param msg: The Espresso message to handle.
        :returns: This model and a command to run, or ``None``.
        """
        match msg:
            case WindowSizeMsg(width=w, height=h):
                editor_w = max(40, w - 4)
                editor_h = max(6, h - 8)
                self.textarea.width = editor_w
                self.textarea.height = editor_h
                self.help.width = editor_w + 2
                return self, None

            case KeyMsg(key='ctrl+q'):
                return self, quit_app

            case KeyMsg(key='ctrl+s'):
                self.is_modified = False
                saved_at = datetime.now()
                self.status_message = f'Saved at {saved_at:%H:%M:%S}'
                return self, None

            case KeyMsg(key='ctrl+p'):
                self.preview_mode = not self.preview_mode
                if self.preview_mode:
                    self.preview_source = self.textarea.value
                    self.status_message = 'Preview (Ctrl+P to edit)'
                else:
                    self.status_message = 'Edit mode'
                return self, None

            case KeyMsg(key='ctrl+l'):
                self.textarea.toggle_line_numbers()
                state = 'enabled' if self.textarea.show_line_numbers else 'disabled'
                self.status_message = f'Line numbers {state}'
                return self, None

            case KeyMsg(key='ctrl+h' | 'f1'):
                self.help.toggle()
                return self, None

            case StopwatchTickMsg():
                self.stopwatch, cmd = self.stopwatch.update(msg)
                return self, cmd

            case KeyMsg() | PasteMsg() | MouseMsg():
                if self.preview_mode:
                    return self, None
                revision_before = self.textarea.revision
                self.textarea, cmd = self.textarea.update(msg)
                if self.textarea.revision != revision_before:
                    self.is_modified = True
                    self.status_message = 'Editing...'
                return self, cmd

        return self, None

    def view(self) -> str:
        """Render the demo: header, editor box, status bar, and help.

        :returns: The rendered demo as an ANSI string.
        """
        mode_badge = ' [PREVIEW] ' if self.preview_mode else ' [EDIT] '
        header = self.title_style.render(f'☕ THUNG{mode_badge}') + f' {self.file_style.render(self.filename)}'

        if self.preview_mode:
            content_view = _render_preview(self.preview_source, self.textarea.width or 76, self.textarea.height or 16)
        else:
            content_view = self.textarea.view()

        box = self.box_style
        if self.textarea.width:
            box = box.width(self.textarea.width)
        if self.textarea.height:
            box = box.height(self.textarea.height + 2)
        editor_view = box.render(content_view)

        row, col = self.textarea.cursor
        cursor_info = f' Ln {row + 1}, Col {col + 1} ({self.textarea.line_count} lines) '
        mod_badge = (
            self.modified_style.render(' ● Modified ') if self.is_modified else self.saved_style.render(' ✔ Saved ')
        )
        session_str = f' Session: {self.stopwatch.view()} '
        left_status = f'{cursor_info}{mod_badge} {self.status_message} '
        bar_w = max(40, (self.textarea.width or 76) + 2)
        spacing = max(1, bar_w - string_width(left_status) - string_width(session_str))
        status_line = self.status_bar_style.render(left_status + ' ' * spacing + session_str)

        self.help.width = bar_w
        return join_vertical(Align.LEFT, header, editor_view, status_line, self.help.view())


def _render_preview(source: str, width: int, height: int) -> str:
    """Very small plain-text preview so the example has no extra dependencies."""
    lines = source.splitlines() or ['']
    output = [line for line in lines[:height]]
    while len(output) < height:
        output.append('')
    return '\n'.join(line[:width].ljust(width) for line in output)


if __name__ == '__main__':
    app = EditorApp()
    Program(app, alt_screen=True, mouse=True).run()
