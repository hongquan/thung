"""Tests for the native thung.Rope binding."""

import random

import pytest

from thung import Rope


def test_construction_and_string_conversion() -> None:
    assert str(Rope()) == ''
    assert Rope().to_string() == ''
    rope = Rope('hello')
    assert str(rope) == 'hello'
    assert rope.to_string() == 'hello'
    assert repr(rope) == 'Rope(chars=5, bytes=5, lines=1)'


def test_repr_is_bounded_for_large_documents() -> None:
    rope = Rope('x' * 1_000_000)
    assert repr(rope) == 'Rope(chars=1000000, bytes=1000000, lines=1)'


def test_lengths_ascii_and_unicode() -> None:
    rope = Rope('a\u00e9\U0001f600')
    assert len(rope) == 3
    assert rope.len_chars() == 3
    assert rope.len_bytes() == 7
    assert rope.len_lines() == 1
    assert rope.len_utf16_cu() == 4


def test_line_lengths_and_final_empty_line() -> None:
    assert Rope().len_lines() == 1
    assert Rope('a').len_lines() == 1
    assert Rope('a\n').len_lines() == 2
    assert Rope('a\nb').len_lines() == 2
    assert Rope('a\r\nb\rc\u2028d\u2029e\x85f\x0bg\x0ch').len_lines() == 8


def test_line_includes_terminator() -> None:
    rope = Rope('alpha\nbeta\r\ngamma')
    assert rope.line(0) == 'alpha\n'
    assert rope.line(1) == 'beta\r\n'
    assert rope.line(2) == 'gamma'
    assert Rope('a\n').line(1) == ''


def test_line_fetch_bounds() -> None:
    rope = Rope('a\nb')
    assert rope.line(0) == 'a\n'
    assert rope.line(1) == 'b'
    with pytest.raises(IndexError):
        rope.line(2)
    with pytest.raises(IndexError):
        rope.line(-1)


def test_char_and_byte_fetch() -> None:
    rope = Rope('a\u00e9\U0001f600')
    assert rope.char(0) == 'a'
    assert rope.char(1) == '\u00e9'
    assert rope.char(2) == '\U0001f600'
    assert rope.byte(0) == ord('a')
    assert rope.byte(1) == 0xC3
    assert rope.byte(7 - 1) == 0x80
    for bad in (-1, 3):
        with pytest.raises(IndexError):
            rope.char(bad)
    for bad in (-1, 7):
        with pytest.raises(IndexError):
            rope.byte(bad)


def test_slice_and_empty_slice() -> None:
    rope = Rope('a\u00e9\U0001f600b')
    assert rope.slice(0, 4) == 'a\u00e9\U0001f600b'
    assert rope.slice(1, 3) == '\u00e9\U0001f600'
    assert rope.slice(2, 2) == ''
    assert rope.slice(4, 4) == ''
    with pytest.raises(ValueError):
        rope.slice(3, 1)
    with pytest.raises(ValueError):
        rope.slice(-1, 1)
    with pytest.raises(ValueError):
        rope.slice(0, -1)
    with pytest.raises(IndexError):
        rope.slice(0, 5)
    with pytest.raises(IndexError):
        rope.slice(5, 5)


def test_byte_slice_boundaries() -> None:
    rope = Rope('a\u00e9\U0001f600')
    assert rope.byte_slice(0, 7) == 'a\u00e9\U0001f600'
    assert rope.byte_slice(1, 3) == '\u00e9'
    assert rope.byte_slice(3, 7) == '\U0001f600'
    assert rope.byte_slice(1, 1) == ''
    with pytest.raises(ValueError):
        rope.byte_slice(2, 3)
    with pytest.raises(ValueError):
        rope.byte_slice(0, 2)
    with pytest.raises(ValueError):
        rope.byte_slice(3, 1)
    with pytest.raises(ValueError):
        rope.byte_slice(-1, 3)
    with pytest.raises(IndexError):
        rope.byte_slice(0, 8)


def test_char_byte_conversions() -> None:
    rope = Rope('a\u00e9\U0001f600')
    assert [rope.char_to_byte(i) for i in range(4)] == [0, 1, 3, 7]
    # Ropey maps a byte inside a multi-byte sequence to the containing character.
    assert [rope.byte_to_char(i) for i in range(8)] == [0, 1, 1, 2, 2, 2, 2, 3]
    with pytest.raises(IndexError):
        rope.char_to_byte(4)
    with pytest.raises(IndexError):
        rope.byte_to_char(8)
    with pytest.raises(IndexError):
        rope.char_to_byte(-1)
    with pytest.raises(IndexError):
        rope.byte_to_char(-1)


def test_char_line_conversions() -> None:
    rope = Rope('ab\ncd\ne')
    # char indices:       0  1  2  3  4  5  6
    assert [rope.char_to_line(i) for i in range(8)] == [0, 0, 0, 1, 1, 1, 2, 2]
    assert [rope.line_to_char(i) for i in range(4)] == [0, 3, 6, 7]
    with pytest.raises(IndexError):
        rope.char_to_line(8)
    with pytest.raises(IndexError):
        rope.line_to_char(4)


def test_byte_line_conversions() -> None:
    rope = Rope('ab\ncd\ne')
    assert [rope.byte_to_line(i) for i in range(8)] == [0, 0, 0, 1, 1, 1, 2, 2]
    assert [rope.line_to_byte(i) for i in range(4)] == [0, 3, 6, 7]
    with pytest.raises(IndexError):
        rope.byte_to_line(8)
    with pytest.raises(IndexError):
        rope.line_to_byte(4)


def test_utf16_conversions_inside_surrogate_pair() -> None:
    rope = Rope('a\U0001f600')
    assert rope.len_utf16_cu() == 3
    assert [rope.char_to_utf16_cu(i) for i in range(3)] == [0, 1, 3]
    # A code unit inside a surrogate pair maps to the containing character.
    assert [rope.utf16_cu_to_char(i) for i in range(4)] == [0, 1, 1, 2]
    with pytest.raises(IndexError):
        rope.char_to_utf16_cu(3)
    with pytest.raises(IndexError):
        rope.utf16_cu_to_char(4)


def test_insert_and_insert_char() -> None:
    rope = Rope('ac')
    rope.insert(1, 'b')
    assert str(rope) == 'abc'
    rope.insert(3, 'd')
    assert str(rope) == 'abcd'
    rope.insert(0, 'z')
    assert str(rope) == 'zabcd'
    rope.insert_char(2, '\U0001f600')
    assert str(rope) == 'za\U0001f600bcd'
    with pytest.raises(IndexError):
        rope.insert(7, 'x')
    with pytest.raises(IndexError):
        rope.insert(-1, 'x')
    with pytest.raises(ValueError):
        rope.insert_char(0, '')
    with pytest.raises(ValueError):
        rope.insert_char(0, 'ab')
    with pytest.raises(ValueError):
        rope.insert_char(0, '\u0301\u0301')


def test_insert_large_text_crosses_chunks() -> None:
    rope = Rope('start-end')
    text = ''.join(chr(0x4E00 + (i % 200)) for i in range(20_000))
    rope.insert(5, text)
    assert str(rope) == 'start' + text + '-end'
    assert rope.len_chars() == len('start-end') + len(text)


def test_remove() -> None:
    rope = Rope('abcdef')
    rope.remove(1, 4)
    assert str(rope) == 'aef'
    rope.remove(0, 0)
    assert str(rope) == 'aef'
    rope.remove(1, 3)
    assert str(rope) == 'a'
    rope.remove(0, 1)
    assert str(rope) == ''
    with pytest.raises(IndexError):
        rope.remove(0, 1)
    with pytest.raises(ValueError):
        Rope('abc').remove(-1, 2)
    with pytest.raises(ValueError):
        Rope('abc').remove(2, 1)
    with pytest.raises(IndexError):
        Rope('abc').remove(0, 4)


def test_remove_joins_lines() -> None:
    rope = Rope('ab\ncd')
    rope.remove(2, 3)
    assert str(rope) == 'abcd'
    assert rope.len_lines() == 1


def test_replace_is_atomic_when_range_is_invalid() -> None:
    rope = Rope('abcdef')
    with pytest.raises(ValueError):
        rope.replace(4, 2, 'X')
    assert str(rope) == 'abcdef'
    with pytest.raises(IndexError):
        rope.replace(0, 7, 'X')
    assert str(rope) == 'abcdef'
    with pytest.raises(ValueError):
        rope.replace(-1, 2, 'X')
    assert str(rope) == 'abcdef'
    rope.replace(1, 4, 'X')
    assert str(rope) == 'aXef'


def test_clear() -> None:
    rope = Rope('abc')
    rope.clear()
    assert str(rope) == ''
    assert len(rope) == 0
    assert rope.len_lines() == 1


def test_split_off_and_append() -> None:
    rope = Rope('abcdef')
    tail = rope.split_off(3)
    assert str(rope) == 'abc'
    assert str(tail) == 'def'
    rope.append(tail)
    assert str(rope) == 'abcdef'
    assert str(tail) == ''

    left = Rope('abc')
    assert str(left.split_off(0)) == 'abc'
    assert str(left) == ''
    assert str(left.split_off(0)) == ''

    full = Rope('abc')
    assert str(full.split_off(3)) == ''
    assert str(full) == 'abc'

    with pytest.raises(IndexError):
        Rope('abc').split_off(4)
    with pytest.raises(IndexError):
        Rope('abc').split_off(-1)


def test_append_rejects_self() -> None:
    rope = Rope('abc')
    with pytest.raises(ValueError, match='cannot append a rope to itself'):
        rope.append(rope)
    assert str(rope) == 'abc'


def test_exception_messages_are_deterministic() -> None:
    rope = Rope('abc')
    with pytest.raises(IndexError, match='char index out of bounds: 3'):
        rope.char(3)
    with pytest.raises(IndexError, match='negative char index: -1'):
        rope.char(-1)
    with pytest.raises(ValueError, match='range end must not precede range start'):
        rope.remove(2, 1)
    with pytest.raises(ValueError, match='range indices must be nonnegative'):
        rope.slice(-1, 2)
    with pytest.raises(ValueError, match='not on UTF-8 character boundaries'):
        Rope('\u00e9').byte_slice(0, 1)
    with pytest.raises(ValueError, match='exactly one Unicode scalar'):
        rope.insert_char(0, 'ab')


def test_wrong_argument_types() -> None:
    with pytest.raises(TypeError):
        Rope(1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Rope().insert('0', 'x')  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Rope().slice('a', 1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Rope().insert_char(0, 1)  # type: ignore[arg-type]


def test_unicode_line_separators_are_preserved() -> None:
    text = 'one\u2028two\u2029three\x85four\vfive\fsix'
    rope = Rope(text)
    assert str(rope) == text
    assert rope.len_lines() == 6
    assert rope.line(0) == 'one\u2028'


def test_randomized_differential_editing() -> None:
    rng = random.Random(20261214)
    alphabet = ['a', 'b', ' ', '\n', '\u00e9', '\U0001f600', '\u0301', '\r\n']
    rope = Rope()
    reference = ''

    for step in range(400):
        length = len(reference)
        op = rng.randrange(4)
        if op == 0:
            index = rng.randint(0, length)
            text = ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 8)))
            rope.insert(index, text)
            reference = reference[:index] + text + reference[index:]
        elif op == 1:
            start = rng.randint(0, length)
            end = rng.randint(start, length)
            rope.remove(start, end)
            reference = reference[:start] + reference[end:]
        elif op == 2:
            start = rng.randint(0, length)
            end = rng.randint(start, length)
            text = ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 5)))
            rope.replace(start, end, text)
            reference = reference[:start] + text + reference[end:]
        else:
            if length:
                index = rng.randint(0, length)
                rope.insert_char(index, rng.choice(['x', '\u00e9', '\U0001f600', '\n']))
                char = rope.char(index)
                reference = reference[:index] + char + reference[index:]

        if step % 25 == 0:
            assert str(rope) == reference
            assert len(rope) == len(reference)
            assert rope.len_bytes() == len(reference.encode())
            assert rope.len_utf16_cu() == len(reference.encode('utf-16-le')) // 2

    assert str(rope) == reference
