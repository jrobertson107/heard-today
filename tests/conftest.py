"""Shared test fixtures."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from heard_today.assets import AssetLibrary
from heard_today.config import CompositionConfig
from heard_today.domain import Species, SpeciesTally


@pytest.fixture
def fixed_now() -> datetime:
    return datetime(2026, 6, 27, 9, 30, tzinfo=UTC)


@pytest.fixture
def library() -> AssetLibrary:
    """The real placeholder asset library shipped in the repo."""
    from pathlib import Path

    assets_dir = Path(__file__).resolve().parents[1] / "assets"
    return AssetLibrary(assets_dir)


@pytest.fixture
def composition_config() -> CompositionConfig:
    return CompositionConfig()


def make_tally(scientific: str, common: str, count: int) -> SpeciesTally:
    """Build a SpeciesTally (small helper imported by the composer tests)."""
    return SpeciesTally(species=Species(scientific, common), count=count)
