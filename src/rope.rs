//! The native `Rope` Python type.
//!
//! All public methods validate indices before touching Ropey so ordinary
//! invalid Python inputs produce Python exceptions instead of Rust panics.

use pyo3::exceptions::{PyIndexError, PyValueError};
use pyo3::prelude::*;
use ropey::Error as RopeError;
use ropey::Rope as RopeInner;

/// A mutable Unicode rope backed by Ropey.
#[pyclass(module = "thung._core")]
pub struct Rope {
    inner: RopeInner,
}

impl Rope {
    fn char_len(&self) -> usize {
        self.inner.len_chars()
    }

    fn check_index(value: i128, len: usize, allow_end: bool, kind: &str) -> PyResult<usize> {
        if value < 0 {
            return Err(PyIndexError::new_err(format!(
                "negative {kind} index: {value}"
            )));
        }
        let index = usize::try_from(value).map_err(|_| {
            PyIndexError::new_err(format!(
                "{kind} index out of bounds: {value} (length {len})"
            ))
        })?;
        let out_of_bounds = if allow_end { index > len } else { index >= len };
        if out_of_bounds {
            return Err(PyIndexError::new_err(format!(
                "{kind} index out of bounds: {index} (length {len})"
            )));
        }
        Ok(index)
    }

    fn check_range(start: i128, end: i128, len: usize, kind: &str) -> PyResult<(usize, usize)> {
        if start < 0 || end < 0 {
            return Err(PyValueError::new_err(format!(
                "{kind} range indices must be nonnegative: {start}..{end}"
            )));
        }
        let start = usize::try_from(start).map_err(|_| {
            PyIndexError::new_err(format!(
                "{kind} range out of bounds: {start}..{end} (length {len})"
            ))
        })?;
        let end = usize::try_from(end).map_err(|_| {
            PyIndexError::new_err(format!(
                "{kind} range out of bounds: {start}..{end} (length {len})"
            ))
        })?;
        if start > end {
            return Err(PyValueError::new_err(format!(
                "range end must not precede range start: {start}..{end}"
            )));
        }
        if start > len || end > len {
            return Err(PyIndexError::new_err(format!(
                "{kind} range out of bounds: {start}..{end} (length {len})"
            )));
        }
        Ok((start, end))
    }
}

fn map_ropey_error(err: RopeError) -> PyErr {
    match err {
        RopeError::ByteIndexOutOfBounds(..)
        | RopeError::CharIndexOutOfBounds(..)
        | RopeError::LineIndexOutOfBounds(..)
        | RopeError::Utf16IndexOutOfBounds(..)
        | RopeError::ByteRangeOutOfBounds(..)
        | RopeError::CharRangeOutOfBounds(..) => PyIndexError::new_err(err.to_string()),
        _ => PyValueError::new_err(err.to_string()),
    }
}

#[pymethods]
impl Rope {
    #[new]
    #[pyo3(signature = (text = ""))]
    fn new(text: &str) -> Self {
        Self {
            inner: RopeInner::from_str(text),
        }
    }

    fn __str__(&self) -> String {
        self.inner.to_string()
    }

    #[allow(clippy::inherent_to_string)]
    fn to_string(&self) -> String {
        self.inner.to_string()
    }

    fn __repr__(&self) -> String {
        format!(
            "Rope(chars={}, bytes={}, lines={})",
            self.inner.len_chars(),
            self.inner.len_bytes(),
            self.inner.len_lines()
        )
    }

    fn __len__(&self) -> usize {
        self.inner.len_chars()
    }

    fn len_chars(&self) -> usize {
        self.inner.len_chars()
    }

    fn len_bytes(&self) -> usize {
        self.inner.len_bytes()
    }

    fn len_lines(&self) -> usize {
        self.inner.len_lines()
    }

    fn len_utf16_cu(&self) -> usize {
        self.inner.len_utf16_cu()
    }

    fn char(&self, index: i128) -> PyResult<String> {
        let index = Self::check_index(index, self.char_len(), false, "char")?;
        self.inner
            .get_char(index)
            .map(|ch| ch.to_string())
            .ok_or_else(|| {
                PyIndexError::new_err(format!(
                    "char index out of bounds: {index} (length {})",
                    self.char_len()
                ))
            })
    }

    fn byte(&self, index: i128) -> PyResult<u8> {
        let index = Self::check_index(index, self.inner.len_bytes(), false, "byte")?;
        self.inner.get_byte(index).ok_or_else(|| {
            PyIndexError::new_err(format!(
                "byte index out of bounds: {index} (length {})",
                self.inner.len_bytes()
            ))
        })
    }

    fn line(&self, index: i128) -> PyResult<String> {
        let index = Self::check_index(index, self.inner.len_lines(), false, "line")?;
        self.inner
            .get_line(index)
            .map(|line| line.to_string())
            .ok_or_else(|| {
                PyIndexError::new_err(format!(
                    "line index out of bounds: {index} (length {})",
                    self.inner.len_lines()
                ))
            })
    }

    fn slice(&self, start: i128, end: i128) -> PyResult<String> {
        let (start, end) = Self::check_range(start, end, self.char_len(), "char")?;
        self.inner
            .get_slice(start..end)
            .map(|slice| slice.to_string())
            .ok_or_else(|| PyValueError::new_err(format!("invalid char range: {start}..{end}")))
    }

    fn byte_slice(&self, start: i128, end: i128) -> PyResult<String> {
        let len = self.inner.len_bytes();
        let (start, end) = Self::check_range(start, end, len, "byte")?;
        match self.inner.get_byte_slice(start..end) {
            Some(slice) => Ok(slice.to_string()),
            None => Err(PyValueError::new_err(format!(
                "byte range is not on UTF-8 character boundaries: {start}..{end}"
            ))),
        }
    }

    fn insert(&mut self, index: i128, text: &str) -> PyResult<()> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        self.inner.try_insert(index, text).map_err(map_ropey_error)
    }

    fn insert_char(&mut self, index: i128, text: &str) -> PyResult<()> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        let mut chars = text.chars();
        let ch = match (chars.next(), chars.next()) {
            (Some(ch), None) => ch,
            _ => {
                return Err(PyValueError::new_err(
                    "insert_char requires exactly one Unicode scalar value",
                ));
            }
        };
        self.inner
            .try_insert_char(index, ch)
            .map_err(map_ropey_error)
    }

    fn remove(&mut self, start: i128, end: i128) -> PyResult<()> {
        let (start, end) = Self::check_range(start, end, self.char_len(), "char")?;
        self.inner.try_remove(start..end).map_err(map_ropey_error)
    }

    fn replace(&mut self, start: i128, end: i128, text: &str) -> PyResult<()> {
        let (start, end) = Self::check_range(start, end, self.char_len(), "char")?;
        self.inner.try_remove(start..end).map_err(map_ropey_error)?;
        self.inner.try_insert(start, text).map_err(map_ropey_error)
    }

    fn clear(&mut self) {
        self.inner = RopeInner::new();
    }

    fn split_off(&mut self, index: i128) -> PyResult<Rope> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        let inner = self.inner.try_split_off(index).map_err(map_ropey_error)?;
        Ok(Rope { inner })
    }

    fn append(this: Py<Self>, py: Python<'_>, other: &Bound<'_, PyAny>) -> PyResult<()> {
        if other.is(&this) {
            return Err(PyValueError::new_err("cannot append a rope to itself"));
        }
        let mut this = this.try_borrow_mut(py)?;
        let mut other = other.cast::<Self>()?.try_borrow_mut()?;
        let other_inner = std::mem::take(&mut other.inner);
        this.inner.append(other_inner);
        Ok(())
    }

    fn byte_to_char(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.inner.len_bytes(), true, "byte")?;
        self.inner.try_byte_to_char(index).map_err(map_ropey_error)
    }

    fn char_to_byte(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        self.inner.try_char_to_byte(index).map_err(map_ropey_error)
    }

    fn char_to_line(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        self.inner.try_char_to_line(index).map_err(map_ropey_error)
    }

    fn line_to_char(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.inner.len_lines(), true, "line")?;
        self.inner.try_line_to_char(index).map_err(map_ropey_error)
    }

    fn byte_to_line(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.inner.len_bytes(), true, "byte")?;
        self.inner.try_byte_to_line(index).map_err(map_ropey_error)
    }

    fn line_to_byte(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.inner.len_lines(), true, "line")?;
        self.inner.try_line_to_byte(index).map_err(map_ropey_error)
    }

    fn char_to_utf16_cu(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.char_len(), true, "char")?;
        self.inner
            .try_char_to_utf16_cu(index)
            .map_err(map_ropey_error)
    }

    fn utf16_cu_to_char(&self, index: i128) -> PyResult<usize> {
        let index = Self::check_index(index, self.inner.len_utf16_cu(), true, "utf16")?;
        self.inner
            .try_utf16_cu_to_char(index)
            .map_err(map_ropey_error)
    }
}

#[cfg(test)]
mod tests {
    use super::Rope;

    #[test]
    fn index_validation_allows_one_past_end_only_when_requested() {
        assert_eq!(Rope::check_index(0, 3, false, "char").unwrap(), 0);
        assert_eq!(Rope::check_index(2, 3, false, "char").unwrap(), 2);
        assert_eq!(Rope::check_index(3, 3, true, "char").unwrap(), 3);
        assert!(Rope::check_index(3, 3, false, "char").is_err());
        assert!(Rope::check_index(4, 3, true, "char").is_err());
        assert!(Rope::check_index(-1, 3, true, "char").is_err());
        assert!(Rope::check_index(0, 0, false, "char").is_err());
    }

    #[test]
    fn range_validation_distinguishes_invalid_and_out_of_bounds() {
        assert_eq!(Rope::check_range(0, 3, 3, "char").unwrap(), (0, 3));
        assert_eq!(Rope::check_range(2, 2, 3, "char").unwrap(), (2, 2));
        assert!(Rope::check_range(3, 2, 3, "char").is_err());
        assert!(Rope::check_range(-1, 2, 3, "char").is_err());
        assert!(Rope::check_range(0, 4, 3, "char").is_err());
    }
}
