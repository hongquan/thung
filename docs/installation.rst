Installation
============

The native binding has no TUI dependency:

.. code-block:: bash

   pip install thung

Install the Espresso widget extra when you want ``thung.espresso``:

.. code-block:: bash

   pip install "thung[espresso]"

Building from source
--------------------

Building from source requires Rust, Python 3.14 or newer, and Maturin:

.. code-block:: bash

   uv sync --group dev --group lint --extra espresso
   uv run maturin develop --extras espresso
