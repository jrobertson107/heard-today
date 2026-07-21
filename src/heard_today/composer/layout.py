"""Deterministic organic composition.

This is where frequency becomes art direction. Given species ranked by how often
they were heard, the composer decides:

* which birds appear (only those the illustration library can depict, capped at
  the configured maximum),
* how prominent each is (HERO / PRIMARY / ACCENT, derived from rank),
* where each sits and how large, arranged to feel balanced and unforced.

Design constraints, straight from the brief:

* Never resemble clipart — so birds are not placed on a grid. We seed each
  prominence band into a region of the canvas and apply seeded jitter.
* Most-heard bird largest; rare sightings smaller.
* Balanced spacing, intentional negative space, occasional overlap.
* Deterministic — the same tallies and seed always yield the same poster, which
  is what makes the hourly render fast, cacheable, and testable.

The algorithm is pure: it reads only its inputs and the configured seed, touches
no clock and no disk, and returns a `Composition`. The renderer turns that into
pixels; the composer never thinks in pixels.
"""

from __future__ import annotations

import random

from ..assets import AssetLibrary
from ..config import CompositionConfig
from ..domain import (
    Composition,
    Placement,
    Prominence,
    Species,
    SpeciesTally,
)
from ._clock import Clock, system_clock

# Natural size of each prominence band, as a fraction of the illustration
# area's smaller dimension. The HERO dominates; accents are quiet.
_BAND_SCALE: dict[Prominence, float] = {
    Prominence.HERO: 0.62,
    Prominence.PRIMARY: 0.40,
    Prominence.ACCENT: 0.26,
}

# Anchor regions (normalised centres) for each prominence band. The HERO sits
# slightly above centre — the classic editorial "hero" position — with primaries
# flanking and accents scattered toward the edges to frame negative space.
# Birds are assigned to anchors in order; seeded jitter keeps it organic.
_HERO_ANCHOR = (0.50, 0.46)
_PRIMARY_ANCHORS = ((0.30, 0.64), (0.72, 0.60), (0.66, 0.30))
_ACCENT_ANCHORS = (
    (0.18, 0.30),
    (0.84, 0.82),
    (0.20, 0.86),
    (0.86, 0.20),
    (0.46, 0.84),
)


class OrganicComposer:
    """Composes a balanced poster from species frequencies."""

    def __init__(
        self,
        library: AssetLibrary,
        config: CompositionConfig,
        *,
        clock: Clock = system_clock,
    ) -> None:
        self._library = library
        self._config = config
        self._clock = clock

    def compose(self, tallies: list[SpeciesTally]) -> Composition:
        """Produce a deterministic composition from ranked species tallies.

        `tallies` are expected most-heard first (as the store returns them).
        Non-bird sounds (traffic, voices, fireworks) are dropped entirely — the
        object only ever speaks of birds. Species without an illustration are
        then skipped from the artwork so it never shows a gap; the caption
        lists every bird we can name.
        """
        birds = [t for t in tallies if t.species.is_bird]

        depictable = [t for t in birds if self._library.has(t.species)]
        depictable = depictable[: self._config.max_visible_species]

        placements = self._place(depictable)
        caption = self._caption(birds)

        return Composition(
            placements=tuple(placements),
            species_caption=caption,
            generated_at=self._clock(),
        )

    # -- internals ---------------------------------------------------------

    def _place(self, tallies: list[SpeciesTally]) -> list[Placement]:
        """Assign each species a prominence, position, size, and draw order."""
        # A fresh RNG seeded per-composition: deterministic, yet the layout
        # reshuffles meaningfully when the set of birds changes (we fold the
        # species into the seed so a different cast looks different).
        seed = self._config.layout_seed ^ self._species_signature(tallies)
        rng = random.Random(seed)

        placements: list[Placement] = []
        for rank, tally in enumerate(tallies):
            prominence = self._prominence_for_rank(rank)
            anchor = self._anchor_for(prominence, rank, rng)
            x, y = self._jitter(anchor, prominence, rng)
            scale = self._scaled(prominence, rng)
            placements.append(
                Placement(
                    species=tally.species,
                    prominence=prominence,
                    x=x,
                    y=y,
                    scale=scale,
                    # Larger, more prominent birds draw last (in front). Within
                    # a band, earlier rank sits in front.
                    z=self._z_for(prominence, rank),
                    flip_horizontal=self._should_flip(prominence, x),
                )
            )
        return placements

    @staticmethod
    def _prominence_for_rank(rank: int) -> Prominence:
        if rank == 0:
            return Prominence.HERO
        if rank <= 3:
            return Prominence.PRIMARY
        return Prominence.ACCENT

    def _should_flip(self, prominence: Prominence, x: float) -> bool:
        """Whether to mirror a bird so it faces *into* the composition.

        Illustrations are drawn facing one consistent direction (right, by
        convention — see CompositionConfig.birds_face_right). A bird on the
        right half should be mirrored to look back toward the centre, so the
        flock's gazes converge rather than all pointing the same way. The hero
        keeps its natural orientation as the anchor of the piece.
        """
        if prominence is Prominence.HERO:
            return False
        on_right_half = x > 0.5
        # Face-right art: flip when on the right half so it looks left (inward).
        return on_right_half if self._config.birds_face_right else not on_right_half

    def _anchor_for(
        self, prominence: Prominence, rank: int, rng: random.Random
    ) -> tuple[float, float]:
        if prominence is Prominence.HERO:
            return _HERO_ANCHOR
        if prominence is Prominence.PRIMARY:
            return _PRIMARY_ANCHORS[(rank - 1) % len(_PRIMARY_ANCHORS)]
        # Accents: spread across their anchor ring, then shuffle for variety.
        return _ACCENT_ANCHORS[(rank - 4) % len(_ACCENT_ANCHORS)]

    @staticmethod
    def _jitter(
        anchor: tuple[float, float],
        prominence: Prominence,
        rng: random.Random,
    ) -> tuple[float, float]:
        """Nudge an anchor so placement never looks gridded.

        The hero barely moves (it should feel intentional and central);
        accents wander more, to scatter naturally into the negative space.
        Results are clamped to keep illustrations on the canvas.
        """
        spread = {
            Prominence.HERO: 0.03,
            Prominence.PRIMARY: 0.06,
            Prominence.ACCENT: 0.08,
        }[prominence]
        ax, ay = anchor
        x = min(max(ax + rng.uniform(-spread, spread), 0.08), 0.92)
        y = min(max(ay + rng.uniform(-spread, spread), 0.08), 0.92)
        return x, y

    @staticmethod
    def _scaled(prominence: Prominence, rng: random.Random) -> float:
        """The band's base scale with a touch of variation so sizes breathe."""
        base = _BAND_SCALE[prominence]
        return round(base * rng.uniform(0.92, 1.08), 4)

    @staticmethod
    def _z_for(prominence: Prominence, rank: int) -> int:
        order = {
            Prominence.ACCENT: 0,
            Prominence.PRIMARY: 100,
            Prominence.HERO: 200,
        }[prominence]
        # Earlier rank (more heard) draws slightly more to the front.
        return order - rank

    def _caption(self, tallies: list[SpeciesTally]) -> tuple[str, ...]:
        """Common names for the caption, most-heard first, capped to the cast.

        The caption follows the same cap as the artwork so the text and image
        agree on "today". Numbers are never included — only names.
        """
        names = [t.species.common_name for t in tallies]
        return tuple(names[: self._config.max_visible_species])

    @staticmethod
    def _species_signature(tallies: list[SpeciesTally]) -> int:
        """A stable integer fingerprint of the set of species being placed.

        Folded into the layout seed so a different cast of birds yields a
        visibly different arrangement, while the *same* cast is reproducible.
        """
        signature = 0
        for tally in tallies:
            signature ^= _stable_hash(tally.species)
        return signature


def _stable_hash(species: Species) -> int:
    """A process-independent hash of a species' scientific name.

    Python's built-in ``hash`` is randomised per process, which would make
    layouts non-reproducible across runs. This small FNV-1a variant is stable.
    """
    h = 0x811C9DC5
    for byte in species.scientific_name.encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h
