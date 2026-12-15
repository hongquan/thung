Thung
=====

Python bindings to `Ropey <https://crates.io/crates/ropey>`_, the Rust text
rope, built with PyO3, plus an
`Espresso <https://pypi.org/project/espressoTUI/>`_ text-area widget backed by
the native rope.

Thung is Vietnamese for rope (dây thừng), a nod to Ropey, the Rust crate this
package binds to.

Ropey stores text as a tree of chunks, so inserting, removing, and slicing
large documents does not copy the whole document. The Python API exposes those
operations without allowing Rust panics to escape on ordinary invalid input.

.. toctree::
   :maxdepth: 2
   :caption: Contents

   installation
   usage
   espresso
   keys
   api
