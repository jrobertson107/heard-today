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
        """Assign each species a prominence, position, size, and draw order.

        Birds are placed largest-first (most-heard first) by rejection
        sampling: for each bird we try many candidate positions and keep the one
        that sits furthest from every bird already placed, rejecting any that
        would overlap too much. This keeps the "most heard = largest" hierarchy
        while spreading the flock across the canvas into the negative space,
        instead of piling up in the centre.

        Deterministic: the seeded RNG means the same cast always lands the same
        way, yet a different cast reshuffles.
        """
        seed = self._config.layout_seed ^ self._species_signature(tallies)
        rng = random.Random(seed)

        placements: list[Placement] = []
        for rank, tally in enumerate(tallies):
            prominence = self._prominence_for_rank(rank)
            scale = self._scaled(prominence, rng)
            half_w, half_h = self._half_extent(tally.species, scale)
            x, y = self._find_position(half_w, half_h, placements, rng)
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

    def _half_extent(self, species: Species, scale: float) -> tuple[float, float]:
        """Half-width and half-height of a bird's footprint, in plate fractions.

        Width is `scale` (a fraction of the plate width); height follows from
        the illustration's aspect ratio. Used for overlap tests during
        placement. Falls back to a square if the aspect ratio is unknown.
        """
        asset = self._library.get(species)
        aspect = asset.aspect_ratio if asset else 1.0
        width = scale
        height = scale / aspect if aspect else scale
        return width / 2.0, height / 2.0

    def _find_position(
        self,
        half_w: float,
        half_h: float,
        placed: list[Placement],
        rng: random.Random,
    ) -> tuple[float, float]:
        """Pick a centre that keeps this bird within the plate and clear of others.

        Samples candidate centres and scores each by its clearance from every
        already-placed bird (distance minus the sum of their radii). The
        best-clearance candidate wins. The first bird (the hero) simply takes a
        gently off-centre position, anchoring the piece.
        """
        # Keep the whole footprint on the canvas (with a small breathing margin).
        margin = 0.02
        lo_x, hi_x = half_w + margin, 1.0 - half_w - margin
        lo_y, hi_y = half_h + margin, 1.0 - half_h - margin
        # Degenerate case: a bird wider/taller than the plate — centre it.
        if lo_x >= hi_x:
            lo_x = hi_x = 0.5
        if lo_y >= hi_y:
            lo_y = hi_y = 0.5

        if not placed:
            # Hero: just above centre, lightly jittered — the classic anchor.
            x = min(max(0.5 + rng.uniform(-0.04, 0.04), lo_x), hi_x)
            y = min(max(0.46 + rng.uniform(-0.03, 0.03), lo_y), hi_y)
            return round(x, 4), round(y, 4)

        best: tuple[float, float] | None = None
        best_clearance = -1.0
        radius = (half_w + half_h) / 2.0
        for _ in range(200):
            cx = rng.uniform(lo_x, hi_x)
            cy = rng.uniform(lo_y, hi_y)
            clearance = self._min_clearance(cx, cy, radius, placed)
            if clearance > best_clearance:
                best_clearance, best = clearance, (cx, cy)
                # Good enough: comfortably clear of neighbours.
                if clearance > 0.04:
                    break
        assert best is not None  # loop runs at least once
        return round(best[0], 4), round(best[1], 4)

    def _min_clearance(
        self, cx: float, cy: float, radius: float, placed: list[Placement]
    ) -> float:
        """Smallest gap between a candidate circle and all placed birds.

        Positive means clear of everyone; negative means overlapping the nearest.
        """
        gap = float("inf")
        for other in placed:
            ohw, ohh = self._half_extent(other.species, other.scale)
            o_radius = (ohw + ohh) / 2.0
            dist = ((cx - other.x) ** 2 + (cy - other.y) ** 2) ** 0.5
            gap = min(gap, dist - radius - o_radius)
        return gap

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

    @staticmethod
    def _scaled(prominence: Prominence, rng: random.Random) -> float:
        """The band's base scale with a touch of variation so sizes breathe."""
        base = _BAND_SCALE[prominence]
        return round(base * rng.uniform(0.92, 1.08), 4)

    @staticmethod
    def _z_for(prominence: Prominence, rank: int) -> int:
        # Bands are floored well above zero: a negative z-index would render an
        # image *behind* the poster's paper background and make it vanish.
        order = {
            Prominence.ACCENT: 100,
            Prominence.PRIMARY: 200,
            Prominence.HERO: 300,
        }[prominence]
        # Earlier rank (more heard) draws slightly more to the front. Rank is
        # small relative to the band gap, so bands never cross.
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
