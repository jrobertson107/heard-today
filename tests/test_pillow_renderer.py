"""Smoke tests for the browser-free Pillow renderer.

These assert that a real PNG of the configured size is produced for both a
populated and an empty composition — proving the whole compose→render path runs
end-to-end without a browser.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

from heard_today.assets import AssetLibrary
from heard_today.composer import OrganicComposer
from heard_today.config import CompositionConfig, RenderConfig
from heard_today.renderer import PillowRenderer

from heard_today.domain import SpeciesTally

from .conftest import make_tally


def _render(tallies: list[SpeciesTally], tmp_path: Path, library: AssetLibrary) -> Path:
    composer = OrganicComposer(
        library, CompositionConfig(), clock=lambda: datetime(2026, 6, 27, tzinfo=UTC)
    )
    config = RenderConfig(width_px=702, height_px=936)  # half-size for speed
    renderer = PillowRenderer(library, config, Path(__file__).resolve().parents[1] / "fonts")
    return renderer.render(composer.compose(tallies), output=tmp_path / "poster.png")


def test_renders_png_of_configured_size(tmp_path: Path, library: AssetLibrary) -> None:
    tallies = [
        make_tally("Erithacus rubecula", "European Robin", 10),
        make_tally("Cyanistes caeruleus", "Blue Tit", 6),
        make_tally("Turdus merula", "Common Blackbird", 3),
    ]
    out = _render(tallies, tmp_path, library)

    assert out.exists()
    with Image.open(out) as img:
        assert img.size == (702, 936)


def test_renders_empty_state(tmp_path: Path, library: AssetLibrary) -> None:
    out = _render([], tmp_path, library)
    assert out.exists()
    with Image.open(out) as img:
        assert img.size == (702, 936)
