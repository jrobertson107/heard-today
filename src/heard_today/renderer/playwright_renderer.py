"""Renders poster HTML to a PNG via headless Chromium.

The impure half of rendering. It delegates all layout to `PosterHtmlBuilder`,
then uses Playwright to take a pixel-exact screenshot of the page at the
configured resolution. Chromium gives us the editorial typography and layout
fidelity that raw raster compositing cannot.

Playwright is imported lazily so the rest of the package — and the pure HTML
builder's tests — do not require a browser engine to be installed.
"""

from __future__ import annotations

from pathlib import Path

from ..assets import AssetLibrary
from ..config import RenderConfig
from ..domain import Composition
from .html_builder import PosterHtmlBuilder


class PlaywrightRenderer:
    """Renders a `Composition` to a PNG using headless Chromium."""

    def __init__(self, library: AssetLibrary, config: RenderConfig, fonts_dir: Path) -> None:
        self._config = config
        self._builder = PosterHtmlBuilder(library, config, fonts_dir)

    def render(self, composition: Composition, *, output: Path) -> Path:
        """Render `composition` to `output` (a PNG) and return the path.

        The whole page is self-contained HTML (assets and fonts inlined), so the
        browser makes no network requests — this works fully offline, which the
        frame requires.
        """
        from playwright.sync_api import sync_playwright

        html = self._builder.build(composition)
        output.parent.mkdir(parents=True, exist_ok=True)

        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--force-color-profile=srgb"])
            try:
                page = browser.new_page(
                    viewport={
                        "width": self._config.width_px,
                        "height": self._config.height_px,
                    },
                    device_scale_factor=1,
                )
                page.set_content(html, wait_until="networkidle")
                page.screenshot(path=str(output), type="png")
            finally:
                browser.close()

        return output
