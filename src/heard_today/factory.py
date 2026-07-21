"""The composition root.

The single place where concrete implementations are chosen and wired together.
Everywhere else depends on protocols; here we decide *which* protocol
implementations to use for a given environment (Mac preview vs. Pi hardware).

Keeping all construction in one module means swapping the detector or display is
a one-line change here, and nothing downstream notices.
"""

from __future__ import annotations

from .assets import AssetLibrary
from .composer import OrganicComposer
from .config import Settings
from .database import SqliteDetectionStore
from .interfaces import Composer, DetectionStore, Display, Renderer
from .pipeline import PosterRefresh


def build_store(settings: Settings) -> DetectionStore:
    """Create the durable detection store."""
    return SqliteDetectionStore(settings.paths.database)


def build_composer(settings: Settings) -> Composer:
    """Create the layout engine, wired to the illustration library.

    The composition is stamped in the configured local timezone so the masthead
    date reflects the day being summarised (not UTC).
    """
    from datetime import datetime

    library = AssetLibrary(settings.paths.assets_dir)
    return OrganicComposer(
        library,
        settings.composition,
        clock=lambda: datetime.now(settings.timezone),
    )


def build_renderer(settings: Settings) -> Renderer:
    """Create a renderer, preferring high-fidelity HTML/CSS.

    Uses the Playwright (headless Chromium) renderer when the optional ``render``
    extra is installed, and transparently falls back to the browser-free Pillow
    renderer otherwise. Both produce the same composition, so the system always
    shows a poster — it simply renders with whatever is available.
    """
    library = AssetLibrary(settings.paths.assets_dir)
    try:
        import playwright  # noqa: F401  — availability probe only

        from .renderer.playwright_renderer import PlaywrightRenderer

        return PlaywrightRenderer(library, settings.render, settings.paths.fonts_dir)
    except ImportError:
        from .renderer.pillow_renderer import PillowRenderer

        return PillowRenderer(library, settings.render, settings.paths.fonts_dir)


def build_preview_display(settings: Settings) -> Display:
    """Create the Mac preview display."""
    from .display import PreviewDisplay

    return PreviewDisplay(
        current_poster=settings.paths.current_poster,
        open_viewer=settings.display.open_preview,
    )


def build_web_display(settings: Settings) -> Display:
    """Create the local web-viewer display (prototyping)."""
    from .display.web import WebDisplay

    return WebDisplay(served_poster=settings.paths.served_poster)


def build_eink_display(settings: Settings) -> Display:
    """Create the physical e-ink display (Pi only)."""
    # Import the submodule directly (not via the package's lazy __getattr__) so
    # the concrete type is known to the type checker, while still deferring the
    # hardware-bound import until this function is actually called.
    from .display.eink import EinkDisplay

    return EinkDisplay(settings.render)


def build_refresh(settings: Settings, *, display: Display) -> PosterRefresh:
    """Assemble the full hourly refresh pipeline around a chosen display."""
    return PosterRefresh(
        store=build_store(settings),
        composer=build_composer(settings),
        renderer=build_renderer(settings),
        display=display,
        window_hours=settings.composition.observation_window_hours,
        output_path=settings.paths.posters_dir / "latest.png",
    )
