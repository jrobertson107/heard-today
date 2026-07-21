"""Tests for the organic composition engine.

These pin the behaviours the brief cares about: most-heard bird is largest,
output is deterministic, the cast is capped, undepictable species are skipped
from the art but kept in the caption, and placements stay on the canvas.
"""

from __future__ import annotations

from datetime import UTC, datetime

from heard_today.assets import AssetLibrary
from heard_today.composer import OrganicComposer
from heard_today.config import CompositionConfig
from heard_today.domain import Prominence, Species, SpeciesTally

from .conftest import make_tally as tally


def _composer(library: AssetLibrary, config: CompositionConfig) -> OrganicComposer:
    return OrganicComposer(library, config, clock=lambda: datetime(2026, 6, 27, tzinfo=UTC))


def test_most_heard_bird_is_the_hero(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 3),
        tally("Turdus merula", "Common Blackbird", 1),
    ]
    composition = _composer(library, composition_config).compose(tallies)

    heroes = [p for p in composition.placements if p.prominence is Prominence.HERO]
    assert len(heroes) == 1
    assert heroes[0].species.common_name == "Blue Tit"


def test_hero_is_larger_than_accents(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 8),
        tally("Turdus merula", "Common Blackbird", 6),
        tally("Parus major", "Great Tit", 4),
        tally("Sitta europaea", "Eurasian Nuthatch", 1),
    ]
    composition = _composer(library, composition_config).compose(tallies)
    by_name = {p.species.common_name: p for p in composition.placements}

    assert by_name["Blue Tit"].scale > by_name["Eurasian Nuthatch"].scale


def test_output_is_deterministic(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 5),
    ]
    a = _composer(library, composition_config).compose(tallies)
    b = _composer(library, composition_config).compose(tallies)

    assert a.placements == b.placements
    assert a.species_caption == b.species_caption


def test_caps_visible_species_but_caption_follows_cap(library: AssetLibrary) -> None:
    config = CompositionConfig(max_visible_species=3)
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 8),
        tally("Turdus merula", "Common Blackbird", 6),
        tally("Parus major", "Great Tit", 4),
        tally("Sitta europaea", "Eurasian Nuthatch", 2),
    ]
    composition = _composer(library, config).compose(tallies)

    assert len(composition.placements) == 3
    assert len(composition.species_caption) == 3


def test_undepictable_species_skipped_from_art(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        # Not in the placeholder library:
        SpeciesTally(Species("Bucorvus leadbeateri", "Southern Ground Hornbill"), 9),
    ]
    composition = _composer(library, composition_config).compose(tallies)

    names_in_art = {p.species.common_name for p in composition.placements}
    assert "Southern Ground Hornbill" not in names_in_art
    assert "Blue Tit" in names_in_art


def test_non_bird_sounds_excluded_from_caption_and_art(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    # BirdNET emits non-bird classes whose scientific == common name.
    tallies = [
        SpeciesTally(Species("Human vocal", "Human vocal"), 255),
        SpeciesTally(Species("Engine", "Engine"), 10),
        SpeciesTally(Species("Fireworks", "Fireworks"), 5),
        tally("Erithacus rubecula", "European Robin", 3),
    ]
    composition = _composer(library, composition_config).compose(tallies)

    assert composition.species_caption == ("European Robin",)
    art_names = {p.species.common_name for p in composition.placements}
    assert art_names == {"European Robin"}


def test_empty_tallies_yields_empty_composition(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    composition = _composer(library, composition_config).compose([])
    assert composition.is_empty
    assert composition.species_caption == ()


def test_all_placements_have_positive_z(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    # A negative z-index renders an image behind the poster background and makes
    # it disappear — guard against regressing that.
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 9),
        tally("Turdus merula", "Common Blackbird", 8),
        tally("Parus major", "Great Tit", 7),
        tally("Fringilla coelebs", "Common Chaffinch", 6),
        tally("Carduelis carduelis", "European Goldfinch", 5),
        tally("Prunella modularis", "Dunnock", 4),
        tally("Troglodytes troglodytes", "Eurasian Wren", 3),
        tally("Sitta europaea", "Eurasian Nuthatch", 2),
    ]
    composition = _composer(library, composition_config).compose(tallies)

    assert len(composition.placements) == 9
    assert all(p.z > 0 for p in composition.placements)


def test_placements_stay_within_canvas(
    library: AssetLibrary, composition_config: CompositionConfig
) -> None:
    tallies = [
        tally("Cyanistes caeruleus", "Blue Tit", 10),
        tally("Erithacus rubecula", "European Robin", 9),
        tally("Turdus merula", "Common Blackbird", 8),
        tally("Parus major", "Great Tit", 7),
        tally("Fringilla coelebs", "Common Chaffinch", 6),
        tally("Carduelis carduelis", "European Goldfinch", 5),
        tally("Prunella modularis", "Dunnock", 4),
        tally("Troglodytes troglodytes", "Eurasian Wren", 3),
        tally("Sitta europaea", "Eurasian Nuthatch", 2),
    ]
    composition = _composer(library, composition_config).compose(tallies)

    for p in composition.placements:
        assert 0.0 <= p.x <= 1.0
        assert 0.0 <= p.y <= 1.0
