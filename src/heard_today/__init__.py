"""Heard Today.

A living piece of art that quietly reflects the birds visiting our garden.

The package is organised as a pipeline of independent components, each hidden
behind a small protocol so that any one of them can be replaced without
touching the others:

    audio (BirdNET)  ->  database (SQLite)  ->  composer  ->  renderer  ->  display

The guiding principle throughout: prefer whichever option best preserves the
illusion that this is simply a beautiful framed print quietly observing the
garden.
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
