use pyo3::prelude::*;

mod rope;

/// Native extension module for Thung.
#[pymodule]
mod _core {
    #[pymodule_export]
    use super::rope::Rope;
}
