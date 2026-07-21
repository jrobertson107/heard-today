"""A lightweight, browser-free renderer using Pillow.

This satisfies the same `Renderer` protocol as the Playwright renderer but
composites the transparent bird illustrations directly onto a paper-toned
canvas. It has no browser dependency, so it runs anywhere Pillow does — useful
as an offline fallback, on a minimal Raspberry Pi, and for fast iteration.

The trade-off versus the HTML/CSS renderer is typography: Pillow draws text with
bundled fonts and simple layout rather than a full CSS engine. The composition
geometry, however, is identical because both renderers consume the same
`Composition`, so a poster looks substantially the same either way.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..assets import AssetLibrary
from ..config import RenderConfig
from ..domain import Composition
from .text import to_sentence_case

# Layout proportions, mirroring the HTML template's three areas so the two
# renderers agree on where things sit.
_MARGIN_X = 0.07
_MARGIN_TOP = 0.06
_MASTHEAD_H = 0.16
_CAPTION_H = 0.18
_GAP = 0.015


class PillowRenderer:
    """Composites a `Composition` into a poster PNG with Pillow."""

    def __init__(self, library: AssetLibrary, config: RenderConfig, fonts_dir: Path) -> None:
        self._library = library
        self._config = config
        self._fonts_dir = fonts_dir
        # Set per-render from the composition's generation time.
        self._title_date: datetime

    def render(self, composition: Composition, *, output: Path) -> Path:
        """Render `composition` to `output` (PNG) and return the path."""
        w, h = self._config.width_px, self._config.height_px
        canvas = Image.new("RGBA", (w, h), self._paper_rgba())

        # The masthead date is taken from the composition's generation time.
        self._title_date = composition.generated_at

        plate = self._plate_box(w, h)
        self._draw_birds(canvas, composition, plate)

        draw = ImageDraw.Draw(canvas)
        self._draw_masthead(draw, w, h)
        self._draw_caption(draw, composition, w, h)

        output.parent.mkdir(parents=True, exist_ok=True)
        canvas.convert("RGB").save(output, "PNG")
        return output

    # -- geometry ----------------------------------------------------------

    def _plate_box(self, w: int, h: int) -> tuple[int, int, int, int]:
        """Pixel bounds (left, top, right, bottom) of the illustration area."""
        left = int(_MARGIN_X * w)
        right = int((1 - _MARGIN_X) * w)
        top = int((_MARGIN_TOP + _MASTHEAD_H + _GAP) * h)
        bottom = int((1 - _CAPTION_H - _GAP) * h)
        return left, top, right, bottom

    # -- drawing -----------------------------------------------------------

    def _draw_birds(
        self,
        canvas: Image.Image,
        composition: Composition,
        plate: tuple[int, int, int, int],
    ) -> None:
        left, top, right, bottom = plate
        plate_w = right - left
        plate_h = bottom - top

        for placement in sorted(composition.placements, key=lambda p: p.z):
            asset = self._library.get(placement.species)
            if asset is None:
                continue
            bird = Image.open(asset.image_path).convert("RGBA")
            if placement.flip_horizontal:
                bird = bird.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

            # `scale` is a fraction of the plate width (matches the HTML
            # renderer's width-based sizing). Height follows the illustration's
            # own aspect ratio.
            target_w = max(1, int(placement.scale * plate_w))
            target_h = max(1, int(target_w / asset.aspect_ratio))
            bird = bird.resize((target_w, target_h), Image.Resampling.LANCZOS)

            # Placement x/y is the centre, normalised within the plate.
            cx = left + int(placement.x * plate_w)
            cy = top + int(placement.y * plate_h)
            paste_x = cx - target_w // 2
            paste_y = cy - target_h // 2
            canvas.alpha_composite(bird, (paste_x, paste_y))

        if composition.is_empty:
            self._draw_quiet(canvas, plate)

    def _draw_masthead(self, draw: ImageDraw.ImageDraw, w: int, h: int) -> None:
        ink = (43, 38, 34, 255)
        soft = (111, 103, 94, 255)
        cx = w // 2
        eyebrow_y = int((_MARGIN_TOP + 0.01) * h)
        title_y = int((_MARGIN_TOP + 0.04) * h)

        eyebrow_font = self._font("caption.ttf", int(0.014 * h))
        title_font = self._font("title.ttf", int(0.075 * h))

        self._centered_tracked(draw, "HEARD", cx, eyebrow_y, eyebrow_font, soft, tracking=0.42)
        # The masthead shows today's date (day + month), not "Today".
        date_text = f"{self._title_date.day} {self._title_date:%B}"
        draw.text((cx, title_y), date_text, font=title_font, fill=ink, anchor="ma")
        # (No keyline under the title — removed for a cleaner masthead.)

    def _draw_caption(
        self, draw: ImageDraw.ImageDraw, composition: Composition, w: int, h: int
    ) -> None:
        if not composition.species_caption:
            return
        # Subtler than before: smaller, in the soft ink so it recedes.
        soft = (111, 103, 94, 255)
        font = self._font("caption.ttf", int(0.013 * h))
        cx = w // 2
        top = int((1 - _CAPTION_H + 0.02) * h)

        # Names in sentence case, matching the HTML renderer.
        names = tuple(to_sentence_case(n) for n in composition.species_caption)
        line_h = int(0.022 * h)
        max_width = int((1 - 2 * _MARGIN_X) * w)
        y = top
        for line in self._wrap_names(names, font, max_width, draw):
            draw.text((cx, y), line, font=font, fill=soft, anchor="ma")
            y += line_h

    def _draw_quiet(self, canvas: Image.Image, plate: tuple[int, int, int, int]) -> None:
        left, top, right, bottom = plate
        draw = ImageDraw.Draw(canvas)
        font = self._font("caption.ttf", int(0.02 * canvas.height))
        cx = (left + right) // 2
        cy = (top + bottom) // 2
        draw.text((cx, cy), "the garden is quiet", font=font, fill=(111, 103, 94, 255), anchor="mm")

    # -- helpers -----------------------------------------------------------

    def _paper_rgba(self) -> tuple[int, int, int, int]:
        hex_ = self._config.background_hex.lstrip("#")
        r, g, b = (int(hex_[i : i + 2], 16) for i in (0, 2, 4))
        return (r, g, b, 255)

    def _font(self, filename: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        """Load a project font if present, else fall back to Pillow's default.

        Prefers a generic ``title.ttf`` / ``caption.ttf`` if provided, then the
        shipped Instrument Serif faces, then a system serif.
        """
        fallback = {
            "title.ttf": "InstrumentSerif-Italic.ttf",
            "caption.ttf": "Poppins-Regular.ttf",
        }.get(filename)
        for candidate in (filename, fallback):
            if candidate:
                path = self._fonts_dir / candidate
                if path.exists():
                    return ImageFont.truetype(str(path), size)
        try:
            # A common system serif gives a far better default than Pillow's
            # bitmap font; harmless if absent.
            return ImageFont.truetype("Georgia.ttf", size)
        except OSError:
            return ImageFont.load_default()

    @staticmethod
    def _centered_tracked(
        draw: ImageDraw.ImageDraw,
        text: str,
        cx: int,
        y: int,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        fill: tuple[int, int, int, int],
        *,
        tracking: float,
    ) -> None:
        """Draw letter-spaced (tracked) text centred on `cx`.

        Pillow has no native letter-spacing, so we measure and place each glyph.
        """
        # `size` is present on FreeTypeFont; the bundled bitmap fallback lacks
        # it, so derive a sensible tracking step from the text height instead.
        font_size = getattr(font, "size", draw.textbbox((0, 0), "M", font=font)[3])
        space = int(font_size * tracking)
        widths = [draw.textlength(ch, font=font) for ch in text]
        total = sum(widths) + space * (len(text) - 1)
        x = cx - total / 2
        for ch, cw in zip(text, widths, strict=True):
            draw.text((x, y), ch, font=font, fill=fill)
            x += cw + space

    @staticmethod
    def _wrap_names(
        names: tuple[str, ...],
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        max_width: int,
        draw: ImageDraw.ImageDraw,
    ) -> list[str]:
        """Greedily wrap species names into centred lines separated by spacing."""
        sep = "     "
        lines: list[str] = []
        current = ""
        for name in names:
            candidate = name if not current else f"{current}{sep}{name}"
            if draw.textlength(candidate, font=font) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = name
        if current:
            lines.append(current)
        return lines
