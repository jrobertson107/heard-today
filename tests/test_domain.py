"""Tests for the core domain invariants."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from heard_today.domain import Detection, Placement, Prominence, Species, SpeciesTally


def test_is_bird_distinguishes_species_from_background_sounds() -> None:
    # Real species: two-word binomial differing from the common name.
    assert Species("Erithacus rubecula", "European Robin").is_bird
    assert Species("Cyanistes caeruleus", "Blue Tit").is_bird
    # BirdNET non-bird classes: scientific == common, single word.
    assert not Species("Human vocal", "Human vocal").is_bird
    assert not Species("Engine", "Engine").is_bird
    assert not Species("Fireworks", "Fireworks").is_bird
    assert not Species("Siren", "Siren").is_bird


def test_species_rejects_blank_names() -> None:
    with pytest.raises(ValueError):
        Species("", "Robin")
    with pytest.raises(ValueError):
        Species("Erithacus rubecula", "  ")


def test_detection_requires_timezone_aware_time() -> None:
    naive = datetime(2026, 6, 27, 9, 0)  # noqa: DTZ001 — deliberately naive
    with pytest.raises(ValueError, match="timezone-aware"):
        Detection(Species("Erithacus rubecula", "Robin"), 0.9, naive)


def test_detection_confidence_bounds() -> None:
    species = Species("Erithacus rubecula", "Robin")
    now = datetime.now(UTC)
    with pytest.raises(ValueError):
        Detection(species, 1.5, now)
    with pytest.raises(ValueError):
        Detection(species, -0.1, now)


def test_species_tally_must_be_positive() -> None:
    with pytest.raises(ValueError):
        SpeciesTally(Species("Erithacus rubecula", "Robin"), 0)


def test_placement_coordinates_clamped_to_unit_square() -> None:
    species = Species("Erithacus rubecula", "Robin")
    with pytest.raises(ValueError):
        Placement(species, Prominence.HERO, x=1.2, y=0.5, scale=1.0, z=0)
    with pytest.raises(ValueError):
        Placement(species, Prominence.HERO, x=0.5, y=0.5, scale=0.0, z=0)
