"""Builds the self-contained poster HTML from a `Composition`.

This is the pure, browser-free half of rendering: it takes a composition and the
asset library and produces a single HTML string with every image and font
inlined as a data URI. Because it touches no browser, it is fast and fully
unit-testable — you can assert on the markup without launching Chromium.

Geometry note: the composition places birds in the [0, 1] *illustration area*.
The template's `.plate` element *is* that area, so a placement's normalised
centre maps directly to CSS ``left``/``top`` percentages. A bird's on-screen
width is its `scale` expressed as a fraction of the plate width; height follows
from the illustration's own aspect ratio via the image's intrinsic dimensions.
"""

from __future__ import annotations

import base64
import mimetypes
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..assets import AssetLibrary
from ..config import RenderConfig
from ..domain import Composition
from .text import to_sentence_case

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_TEMPLATE_NAME = "poster.html.j2"

# Reference dimensions the template's typography was tuned against. The
# `scale()` helper rescales every typographic size to the configured output, so
# the print looks consistent on any panel size.
_REFERENCE_WIDTH = 1404


@dataclass(frozen=True, slots=True)
class _BirdView:
    """A single bird as the template needs it: a data URI plus CSS geometry."""

    data_uri: str
    left_pct: float
    top_pct: float
    width_pct: float
    z: int
    flip: bool


class PosterHtmlBuilder:
    """Renders the Jinja template into a self-contained HTML document."""

    def __init__(self, library: AssetLibrary, config: RenderConfig, fonts_dir: Path) -> None:
        self._library = library
        self._config = config
        self._fonts_dir = fonts_dir
        self._env = Environment(
            loader=FileSystemLoader(_TEMPLATE_DIR),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def build(self, composition: Composition) -> str:
        """Return a complete, offline-renderable HTML string for the poster."""
        scale_factor = self._config.width_px / _REFERENCE_WIDTH
        template = self._env.get_template(_TEMPLATE_NAME)
        template.globals["scale"] = lambda px: round(px * scale_factor, 2)

        return template.render(
            width_px=self._config.width_px,
            height_px=self._config.height_px,
            background_hex=self._config.background_hex,
            font_faces=self._font_faces(),
            title_date=self._title_date(composition),
            birds=self._bird_views(composition),
            caption=[to_sentence_case(name) for name in composition.species_caption],
        )

    @staticmethod
    def _title_date(composition: Composition) -> str:
        """The masthead date, e.g. "21 July".

        Day and month only — the poster resets daily, so the year would just be
        clutter, in keeping with the "minimal data" ethos. Taken from the
        composition's generation time, rendered in the local timezone it was
        stamped with, so the printed date matches the day being summarised.
        """
        stamped = composition.generated_at
        # Strip a leading zero from the day for an editorial "21 July", not "21".
        return f"{stamped.day} {stamped:%B}"

    # -- internals ---------------------------------------------------------

    def _bird_views(self, composition: Composition) -> list[_BirdView]:
        """Translate placements into template-ready views, in draw order.

        Placements whose illustration is missing from the library are skipped
        defensively (the composer already filters these, but the renderer must
        never emit a broken image).
        """
        views: list[_BirdView] = []
        # The plate is taller than it is wide; a bird's `scale` is defined
        # against the smaller (width) dimension so HERO ~0.62 fills most of the
        # width without overflowing vertically.
        for placement in sorted(composition.placements, key=lambda p: p.z):
            asset = self._library.get(placement.species)
            if asset is None:
                continue
            views.append(
                _BirdView(
                    data_uri=_to_data_uri(asset.image_path),
                    left_pct=round(placement.x * 100, 3),
                    top_pct=round(placement.y * 100, 3),
                    width_pct=round(placement.scale * 100, 3),
                    z=placement.z,
                    flip=placement.flip_horizontal,
                )
            )
        return views

    def _font_faces(self) -> str:
        """Build @font-face rules for the poster's faces, if present.

        The masthead date uses Instrument Serif Italic (a serif "Title" face);
        the eyebrow and caption use Poppins (a sans "Caption" face). Generic
        ``title.ttf`` / ``caption.ttf`` files are honoured first, so the
        typography can be swapped without code changes. Fonts are optional: if
        none are found the template falls back to system fonts and the poster
        still renders.
        """
        # (css family, [candidate filenames in preference order])
        wanted = (
            ("Title", ["title.ttf", "InstrumentSerif-Italic.ttf"]),
            ("Caption", ["caption.ttf", "Poppins-Regular.ttf"]),
        )
        faces: list[str] = []
        for family, candidates in wanted:
            for filename in candidates:
                path = self._fonts_dir / filename
                if path.exists():
                    faces.append(
                        f"@font-face {{ font-family: '{family}'; "
                        f"src: url('{_to_data_uri(path)}'); }}"
                    )
                    break
        return "\n".join(faces)


def _to_data_uri(path: Path) -> str:
    """Encode a file as a base64 data URI so the HTML is fully self-contained."""
    mime, _ = mimetypes.guess_type(path.name)
    if mime is None:
        mime = "application/octet-stream"
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"
