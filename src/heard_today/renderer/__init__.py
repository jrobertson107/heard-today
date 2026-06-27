"""The renderer — turns a `Composition` into an editorial poster image.

Two interchangeable renderers, both satisfying the `Renderer` protocol:

* `PlaywrightRenderer` — high-fidelity HTML/CSS via headless Chromium. The
  preferred path; gives the editorial typography the brief asks for.
* `PillowRenderer` — a lightweight, browser-free fallback that composites the
  illustrations directly. Works offline with no browser, on any machine.

`PlaywrightRenderer` is imported lazily because it requires the optional
``render`` extra; importing this package never forces a browser dependency.
"""

from .html_builder import PosterHtmlBuilder
from .pillow_renderer import PillowRenderer

__all__ = ["PillowRenderer", "PlaywrightRenderer", "PosterHtmlBuilder"]


def __getattr__(name: str) -> object:
    if name == "PlaywrightRenderer":
        from .playwright_renderer import PlaywrightRenderer

        return PlaywrightRenderer
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
