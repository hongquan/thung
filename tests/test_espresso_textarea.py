"""Tests for the Espresso RopeTextArea widget."""

from typing import Any

from espresso.core.keys import KeyMsg, PasteMsg
from espresso.core.mouse import MouseAction, MouseButton, MouseMsg
from espresso.crema import string_width, strip_ansi
from pytest_mock import MockerFixture

from thung import Rope
from thung.espresso import RopeTextArea


def wheel(button: MouseButton) -> MouseMsg:
    return MouseMsg(x=0, y=0, button=button, action=MouseAction.PRESS)


def plain_lines(widget: RopeTextArea) -> list[str]:
    return strip_ansi(widget.view()).split('\n')


def test_initial_state_and_compatibility_surface() -> None:
    ta = RopeTextArea()
    assert ta.value == ''
    assert ta.lines == ['']
    assert ta.line_count == 1
    assert ta.cursor == (0, 0)
    assert ta.cursor_row == 0
    assert ta.cursor_col == 0
    assert ta.revision == 0
    assert ta.init() is None


def test_typing_and_multiline_input() -> None:
    ta = RopeTextArea()
    for ch in 'foo':
        ta.update(KeyMsg(ch))
    ta.update(KeyMsg('enter'))
    for ch in 'bar':
        ta.update(KeyMsg(ch))
    assert ta.value == 'foo\nbar'
    assert ta.lines == ['foo', 'bar']
    assert ta.cursor == (1, 3)
    assert ta.revision == 7


def test_arrow_navigation_across_lines() -> None:
    ta = RopeTextArea()
    ta.set_value('first\nsecond')
    assert ta.cursor == (1, 6)
    ta.update(KeyMsg('up'))
    assert ta.cursor == (0, 5)
    for _ in range(5):
        ta.update(KeyMsg('left'))
    assert ta.cursor == (0, 0)
    ta.update(KeyMsg('left'))
    assert ta.cursor == (0, 0)
    ta.update(KeyMsg('down'))
    assert ta.cursor == (1, 0)
    ta.update(KeyMsg('left'))
    assert ta.cursor == (0, 5)
    ta.update(KeyMsg('right'))
    assert ta.cursor == (1, 0)


def test_home_and_end() -> None:
    ta = RopeTextArea()
    ta.set_value('hello world')
    ta.update(KeyMsg('home'))
    assert ta.cursor == (0, 0)
    ta.update(KeyMsg('end'))
    assert ta.cursor == (0, 11)
    ta.update(KeyMsg('ctrl+a'))
    assert ta.cursor == (0, 0)
    ta.update(KeyMsg('ctrl+e'))
    assert ta.cursor == (0, 11)


def test_page_movement() -> None:
    ta = RopeTextArea(height=3)
    ta.set_value('\n'.join(f'line {i}' for i in range(12)))
    assert ta.cursor == (11, 7)
    ta.update(KeyMsg('pageup'))
    assert ta.cursor == (8, 6)
    ta.update(KeyMsg('pagedown'))
    assert ta.cursor == (11, 7)
    ta.update(KeyMsg('pagedown'))
    assert ta.cursor == (11, 7)


def test_backspace_and_delete_within_and_across_lines() -> None:
    ta = RopeTextArea()
    ta.set_value('ab\ncd')
    ta.update(KeyMsg('backspace'))
    assert ta.value == 'ab\nc'
    assert ta.cursor == (1, 1)
    ta.update(KeyMsg('backspace'))
    assert ta.value == 'ab\n'
    assert ta.cursor == (1, 0)
    ta.update(KeyMsg('backspace'))
    assert ta.value == 'ab'
    assert ta.cursor == (0, 2)

    ta.set_value('ab\ncd')
    ta.set_cursor(0, 1)
    ta.update(KeyMsg('delete'))
    assert ta.value == 'a\ncd'
    ta.set_cursor(0, 1)
    ta.update(KeyMsg('delete'))
    assert ta.value == 'acd'
    assert ta.cursor == (0, 1)


def test_tab_inserts_spaces() -> None:
    ta = RopeTextArea(tab_size=3)
    ta.update(KeyMsg('tab'))
    assert ta.value == '   '
    assert ta.cursor == (0, 3)


def test_clear_resets_text_cursor_and_offsets() -> None:
    ta = RopeTextArea(height=2)
    ta.set_value('alpha\nbeta\ngamma')
    old_revision = ta.revision
    ta.clear()
    assert ta.value == ''
    assert ta.lines == ['']
    assert ta.cursor == (0, 0)
    assert ta.row_offset == 0
    assert ta.col_offset == 0
    assert ta.revision == old_revision + 1
    ta.clear()
    assert ta.revision == old_revision + 1


def test_insert_text_multiline() -> None:
    ta = RopeTextArea()
    ta.set_value('hello world')
    ta.set_cursor(0, 5)
    ta.insert_text(' beautiful\nnew')
    assert ta.lines == ['hello beautiful', 'new world']
    assert ta.cursor == (1, 3)


def test_char_limit_and_max_lines() -> None:
    limited = RopeTextArea(char_limit=8)
    limited.insert_text('abc')
    limited.insert_text('de')
    limited.insert_text('fghij')
    assert limited.value == 'abcdefgh'
    assert limited.cursor == (0, 8)
    limited.update(KeyMsg('enter'))
    assert limited.value == 'abcdefgh'

    ta = RopeTextArea(max_lines=2)
    ta.insert_text('abcdefgh')
    ta.set_cursor(0, 2)
    ta.update(KeyMsg('enter'))
    assert ta.line_count == 2
    assert ta.value == 'ab\ncdefgh'
    ta.update(KeyMsg('enter'))
    assert ta.line_count == 2


def test_max_lines_counts_native_line_breaks() -> None:
    ta = RopeTextArea(max_lines=1)
    ta.set_value('a\u2028b')
    assert ta.line_count == 1
    assert ta.value == 'a'

    ta = RopeTextArea(max_lines=1)
    ta.insert_text('x\vy')
    assert ta.line_count == 1
    assert ta.value == 'x'

    ta = RopeTextArea(max_lines=2)
    ta.set_value('a\u2028b\nc\nd')
    assert ta.line_count == 2
    assert ta.value == 'a\u2028b'


def test_lines_follow_native_line_model() -> None:
    ta = RopeTextArea()
    ta.set_value('a\vb')
    assert ta.value == 'a\vb'
    assert ta.lines == ['a', 'b']
    assert ta.line_count == 2


def test_word_wrap_toggle_resets_preferred_col() -> None:
    ta = RopeTextArea(width=20, word_wrap=False)
    ta.set_value('abc\ndef')
    ta.set_cursor(0, 2)
    ta.update(KeyMsg('down'))
    assert ta._preferred_col is not None
    ta.word_wrap = True
    assert ta._preferred_col is None


def test_paste_normalizes_crlf_and_applies_limits() -> None:
    ta = RopeTextArea()
    ta.insert_text('ab')
    ta.update(PasteMsg('cd\r\nef\rgh'))
    assert ta.value == 'abcd\nef\ngh'
    assert ta.cursor == (2, 2)

    limited = RopeTextArea(char_limit=8, max_lines=2)
    limited.update(PasteMsg('1234\r\n5678\r\n90'))
    assert limited.value == '1234\n567'
    assert limited.line_count == 2


def test_cursor_setters_clamp() -> None:
    ta = RopeTextArea()
    ta.set_value('line 1\nline 2\nline 3')
    ta.cursor = (1, 3)
    assert ta.cursor == (1, 3)
    ta.set_cursor(-10, -10)
    assert ta.cursor == (0, 0)
    ta.set_cursor(99, 99)
    assert ta.cursor == (2, 6)
    ta.cursor_row = 1
    assert ta.cursor == (1, 6)
    ta.cursor_col = 1
    assert ta.cursor == (1, 1)


def test_focus_controls_cursor_and_input() -> None:
    ta = RopeTextArea()
    ta.set_value('abc')
    assert '\033[7m' in ta.view()
    ta.blur()
    assert not ta.focused
    assert '\033[7m' not in ta.view()
    ta.update(KeyMsg('x'))
    assert ta.value == 'abc'
    ta.focus()
    assert ta.focused


def test_line_number_toggle() -> None:
    ta = RopeTextArea(show_line_numbers=True)
    ta.set_value('line 1\nline 2')
    view_with_nums = ta.view()
    assert '1 │' in view_with_nums
    assert '2 │' in view_with_nums
    ta.toggle_line_numbers()
    assert not ta.show_line_numbers
    assert '│' not in ta.view()


def test_placeholder_rendering() -> None:
    ta = RopeTextArea(placeholder='Type here', width=20, height=2)
    rendered = plain_lines(ta)
    assert 'Type here' in rendered[0]
    assert len(rendered) == 2
    assert all(string_width(line) == 20 for line in rendered)
    assert '\033[7m' in ta.view()

    blurred = RopeTextArea(placeholder='Type here', width=20, height=2)
    blurred.blur()
    assert '\033[7m' not in blurred.view()


def test_placeholder_only_when_document_is_empty() -> None:
    ta = RopeTextArea(placeholder='hint')
    ta.set_value('x')
    assert 'hint' not in ta.view()


def test_zero_and_negative_dimensions() -> None:
    assert RopeTextArea(width=0, height=5).view() == ''
    assert RopeTextArea(width=-5, height=5).view() == ''
    assert RopeTextArea(width=20, height=0).view() == ''
    assert RopeTextArea(width=20, height=-3).view() == ''


def test_exact_width_and_height_with_empty_lines() -> None:
    ta = RopeTextArea(width=16, height=5, show_line_numbers=True)
    ta.set_value('a\n\nb\n')
    rendered = plain_lines(ta)
    assert len(rendered) == 5
    assert all(string_width(line) == 16 for line in rendered)
    assert ta.line_count == 4


def test_vertical_scrolling_keeps_cursor_visible() -> None:
    ta = RopeTextArea(height=3, show_line_numbers=False)
    ta.set_value('\n'.join(f'line {i}' for i in range(10)))
    assert ta.row_offset == 7
    rendered = plain_lines(ta)
    assert len(rendered) == 3
    assert 'line 9' in rendered[-1]
    assert all('line 0' not in line for line in rendered)


def test_horizontal_scrolling_keeps_cursor_visible() -> None:
    ta = RopeTextArea(width=10, height=1, show_line_numbers=False)
    ta.set_value('abcdefghijklmnopqrstuvwxyz')
    rendered = plain_lines(ta)
    assert 'z' in rendered[0]
    assert ta.col_offset > 0
    ta.set_cursor(0, 0)
    rendered = plain_lines(ta)
    assert rendered[0].startswith('abcdefghij')


def test_horizontal_offset_resets_when_a_short_line_fits() -> None:
    ta = RopeTextArea(width=10, height=2, show_line_numbers=False)
    ta.set_value('abcdefghijklmnopqrstuvwxyz\nshort')
    ta.update(KeyMsg('up'))
    assert ta.row_offset >= 0
    ta.set_cursor(1, 0)
    assert ta.col_offset == 0
    assert 'short' in strip_ansi(ta.view())


def test_mouse_wheel_scroll_bounds() -> None:
    ta = RopeTextArea(height=3, show_line_numbers=False)
    ta.set_value('\n'.join(f'line {i}' for i in range(10)))
    ta.row_offset = 0
    ta.update(wheel(MouseButton.WHEEL_DOWN))
    assert ta.row_offset == 1
    for _ in range(20):
        ta.update(wheel(MouseButton.WHEEL_DOWN))
    assert ta.row_offset == 7
    ta.update(wheel(MouseButton.WHEEL_UP))
    assert ta.row_offset == 6
    ta.row_offset = 0
    ta.update(wheel(MouseButton.WHEEL_UP))
    assert ta.row_offset == 0


def test_word_wrap_rendering_and_continuation_gutter() -> None:
    long_text = 'The quick brown fox jumps over the lazy dog.'
    ta = RopeTextArea(width=20, show_line_numbers=True, word_wrap=True)
    ta.set_value(long_text)
    assert ta.lines == [long_text]
    assert ta.line_count == 1
    rendered = plain_lines(ta)
    assert len(rendered) > 1
    assert '1 │' in rendered[0]
    assert '  │' in rendered[1]


def test_word_wrap_does_not_insert_newlines() -> None:
    ta = RopeTextArea(width=10, word_wrap=True)
    ta.set_value('abcdefghijklmno')
    ta.view()
    assert ta.value == 'abcdefghijklmno'
    assert ta.line_count == 1


def test_word_wrap_visual_navigation() -> None:
    ta = RopeTextArea(width=20, show_line_numbers=True, word_wrap=True)
    ta.set_value('The quick brown fox jumps over the lazy dog.')
    ta.set_cursor(0, 0)
    ta.update(KeyMsg('down'))
    assert ta.cursor[0] == 0
    assert ta.cursor[1] > 0
    down_col = ta.cursor[1]
    ta.update(KeyMsg('up'))
    assert ta.cursor == (0, 0)
    ta.update(KeyMsg('down'))
    assert ta.cursor[1] == down_col


def test_word_wrap_home_and_end_use_visual_segments() -> None:
    ta = RopeTextArea(width=10, show_line_numbers=False, word_wrap=True)
    ta.set_value('abcdefghij klmnop')
    ta.set_cursor(0, 0)
    ta.update(KeyMsg('down'))
    segment_start = ta.cursor[1]
    assert segment_start > 0
    ta.update(KeyMsg('home'))
    assert ta.cursor[1] == segment_start
    ta.update(KeyMsg('end'))
    assert ta.cursor[1] > segment_start


def test_wrapped_cache_cold_and_warm_are_identical() -> None:
    ta = RopeTextArea(width=15, height=4, word_wrap=True)
    ta.set_value('alpha beta gamma delta epsilon zeta eta theta')
    cold = ta.view()
    warm = ta.view()
    assert cold == warm
    assert ta._visual_rows(10) == ta._visual_rows(10)


def test_resize_invalidates_layout_and_clamps_scroll() -> None:
    ta = RopeTextArea(width=12, height=3, word_wrap=True, show_line_numbers=False)
    ta.set_value('alpha beta gamma delta epsilon')
    narrow = ta.view()
    ta.width = 40
    wide = ta.view()
    assert narrow != wide
    assert len(plain_lines(ta)) == 3
    ta.height = 1
    assert len(plain_lines(ta)) == 1


def test_wide_cjk_and_emoji_rendering_never_slices_glyphs() -> None:
    ta = RopeTextArea(width=8, height=1, show_line_numbers=False)
    ta.set_value('\u4f60\u597d\U0001f600world')
    rendered = plain_lines(ta)[0]
    assert string_width(rendered) == 8
    assert '\u4f60' in rendered or ta.col_offset > 0

    ta.set_cursor(0, 2)
    assert '\033[7m' in ta.view()


def test_combining_cluster_cursor_snaps_to_cluster_start() -> None:
    ta = RopeTextArea(width=20, height=1, show_line_numbers=False)
    ta.set_value('cafe\u0301')
    ta.set_cursor(0, 4)  # Between 'e' and the combining acute accent.
    rendered = ta.view()
    # The whole cluster is inverted rather than splitting the accent.
    assert 'e\u0301' in strip_ansi(rendered)
    assert '\033[7m' in rendered


def test_zwj_emoji_wrap_and_cursor() -> None:
    family = '\U0001f468\u200d\U0001f469\u200d\U0001f467'
    ta = RopeTextArea(width=4, height=4, word_wrap=True, show_line_numbers=False)
    ta.set_value(family * 3)
    rendered = [line for line in plain_lines(ta) if line.strip()]
    assert rendered
    # The family cluster is wider than the viewport in Espresso's emoji mode;
    # it must be kept whole rather than sliced.
    assert all(family in line for line in rendered)
    ta.set_cursor(0, 1)  # Inside the first ZWJ cluster.
    assert '\033[7m' in ta.view()


def test_revision_only_changes_on_real_document_mutations() -> None:
    ta = RopeTextArea()
    ta.set_value('abc')
    revision = ta.revision
    ta.update(KeyMsg('left'))
    ta.update(KeyMsg('home'))
    ta.update(KeyMsg('end'))
    ta.set_cursor(0, 1)
    assert ta.revision == revision
    ta.update(KeyMsg('x'))
    assert ta.revision == revision + 1
    ta.update(KeyMsg('backspace'))
    assert ta.revision == revision + 2
    ta.update(KeyMsg('up'))
    ta.update(KeyMsg('down'))
    assert ta.revision == revision + 2


def test_large_document_edits_and_unwrapped_view_avoid_full_conversion(mocker: MockerFixture) -> None:
    ta = RopeTextArea(width=40, height=5, show_line_numbers=True)
    ta.set_value('\n'.join(f'line {i}' for i in range(5000)))

    class GuardedRope:
        def __init__(self, inner: Rope) -> None:
            self._inner = inner

        def __getattr__(self, name: str) -> Any:
            return getattr(self._inner, name)

        def to_string(self) -> str:
            raise AssertionError('unexpected full-document conversion')

        def __str__(self) -> str:
            raise AssertionError('unexpected full-document conversion')

    mocker.patch.object(ta, 'rope', GuardedRope(ta.rope))
    ta._cursor_idx = ta.rope.len_chars()
    ta._layout_cache = None
    ta._revision = ta.revision + 1

    mocker.patch.object(
        RopeTextArea,
        'value',
        property(lambda self: (_ for _ in ()).throw(AssertionError('value was read'))),
    )
    mocker.patch.object(
        RopeTextArea,
        'lines',
        property(lambda self: (_ for _ in ()).throw(AssertionError('lines was read'))),
    )

    ta.update(KeyMsg('x'))
    ta.update(KeyMsg('backspace'))
    rendered = ta.view()
    assert 'line 4999' in rendered


def test_public_editor_workflow_surface() -> None:
    ta = RopeTextArea(placeholder='code', show_line_numbers=True, height=4, width=40)
    ta.set_value('def brew():\n    return "coffee"')
    assert ta.line_count == 2
    assert ta.cursor == (1, 19)
    assert len(ta.lines) == 2
    ta.height = 2
    ta.width = 30
    ta.toggle_line_numbers()
    assert ta.focused
    assert ta.revision > 0
    assert isinstance(ta.view(), str)
