"""Tests for the pure, browser-free poster HTML builder."""

from __future__ import annotations

from datetime import UTC, datetime

from heard_today.assets import AssetLibrary
from heard_today.config import RenderConfig
from heard_today.domain import Composition, Placement, Prominence, Species
from heard_today.renderer import PosterHtmlBuilder


def _builder(library: AssetLibrary) -> PosterHtmlBuilder:
    from pathlib import Path

    fonts_dir = Path(__file__).resolve().parents[1] / "fonts"
    return PosterHtmlBuilder(library, RenderConfig(), fonts_dir)


def test_builds_self_contained_html_with_caption(library: AssetLibrary) -> None:
    composition = Composition(
        placements=(
            Placement(
                species=Species("Erithacus rubecula", "European Robin"),
                prominence=Prominence.HERO,
                x=0.5,
                y=0.5,
                scale=0.6,
                z=200,
            ),
        ),
        species_caption=("European Robin",),
        generated_at=datetime(2026, 6, 27, tzinfo=UTC),
    )

    html = _builder(library).build(composition)

    # Masthead: fixed eyebrow + today's date (day + month) from generated_at.
    assert "Heard" in html
    assert "27 June" in html
    # Caption present, in sentence case.
    assert "European robin" in html
    # Image inlined as a data URI -> fully offline / self-contained.
    assert "data:image/png;base64," in html
    # No external references.
    assert "http://" not in html
    assert "https://" not in html


def test_empty_composition_renders_quiet_state(library: AssetLibrary) -> None:
    composition = Composition(
        placements=(),
        species_caption=(),
        generated_at=datetime(2026, 6, 27, tzinfo=UTC),
    )

    html = _builder(library).build(composition)

    assert "the garden is quiet" in html
