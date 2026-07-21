"""Core domain model.

These are the small, immutable, strongly typed values that flow between the
components of the pipeline. They contain no behaviour beyond derivation that is
intrinsic to the value itself, and they know nothing about how they are stored,
detected, composed, or rendered.

Deliberately, the domain speaks the language of *birds and art*, not of
databases or pixels. A `SpeciesTally` knows it was "heard often"; it does not
know it came from a `COUNT(*)` query.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


@dataclass(frozen=True, slots=True)
class Species:
    """A bird species.

    The scientific name is the stable identity used to match against the
    illustration library; the common name is what is shown to the owner. We
    keep both because BirdNET reports both, common names vary by locale, and
    the poster must display the common name exactly.
    """

    scientific_name: str
    common_name: str

    def __post_init__(self) -> None:
        if not self.scientific_name.strip():
            raise ValueError("scientific_name must not be empty")
        if not self.common_name.strip():
            raise ValueError("common_name must not be empty")

    @property
    def is_bird(self) -> bool:
        """Whether this is a real bird species rather than a background sound.

        BirdNET's classifier also emits non-bird classes — "Human vocal",
        "Engine", "Fireworks", "Siren", "Dog", "Gun" — which must never reach
        the poster. Every genuine species has a two-word Latin binomial
        (genus + species), whereas the non-bird classes use the same plain
        label for both names (e.g. scientific and common are both "Engine").
        We treat "scientific name is a multi-word binomial that differs from the
        common name" as the mark of a real species.
        """
        sci = self.scientific_name.strip()
        return len(sci.split()) >= 2 and sci.lower() != self.common_name.strip().lower()


@dataclass(frozen=True, slots=True)
class Detection:
    """A single confirmed detection of a bird at a moment in time.

    This is the only thing ever written to the database. Note what is *absent*:
    no raw audio, no spectrogram, no location. Privacy is a structural property
    of the model, not a setting.
    """

    species: Species
    confidence: float
    """Model confidence in the range [0, 1]."""

    detected_at: datetime
    """Timezone-aware instant at which the bird was heard."""

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be in [0, 1], got {self.confidence}")
        if self.detected_at.tzinfo is None:
            raise ValueError("detected_at must be timezone-aware")


@dataclass(frozen=True, slots=True)
class RecordedDetection:
    """A detection as it exists in the store: a `Detection` plus its identity.

    Carries the database id (so a specific detection can be reviewed and marked
    wrong) and whether it has been dismissed. Dismissed detections are kept for
    the record but excluded from the poster — the owner's correction, honoured
    quietly.
    """

    id: int
    detection: Detection
    dismissed: bool


@dataclass(frozen=True, slots=True)
class SpeciesTally:
    """How often a single species was heard within the observation window.

    The composer ranks these by `count` to decide visual prominence. We keep
    the count internally because composition needs it — but it is never shown
    to the owner. The object remains decorative.
    """

    species: Species
    count: int

    def __post_init__(self) -> None:
        if self.count < 1:
            raise ValueError(f"count must be >= 1, got {self.count}")


class Prominence(Enum):
    """The visual weight a bird is given in the composition.

    Mapped from frequency by the composer: the most-heard bird is HERO, the
    next few PRIMARY, the rest ACCENT. This is the only place "how often" is
    allowed to leak into the artwork — and it does so as *size*, never numbers.
    """

    HERO = "hero"
    PRIMARY = "primary"
    ACCENT = "accent"


@dataclass(frozen=True, slots=True)
class Placement:
    """Where and how large one bird illustration sits on the poster.

    Coordinates are normalised to the [0, 1] unit square of the illustration
    area (NOT the whole poster), so the layout is resolution-independent and
    the same composition renders identically at preview size and full A3.
    `scale` is a multiplier on the bird's natural size for its prominence band.
    `z` controls draw order so larger/nearer birds sit in front.
    """

    species: Species
    prominence: Prominence
    x: float
    """Horizontal centre, normalised [0, 1] within the illustration area."""
    y: float
    """Vertical centre, normalised [0, 1] within the illustration area."""
    scale: float
    """Size multiplier (> 0). 1.0 is the natural size for the prominence band."""
    z: int
    """Draw order; higher is drawn later (in front)."""
    flip_horizontal: bool = False
    """Whether to mirror the illustration, for compositional balance."""

    def __post_init__(self) -> None:
        for name, value in (("x", self.x), ("y", self.y)):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1], got {value}")
        if self.scale <= 0.0:
            raise ValueError(f"scale must be > 0, got {self.scale}")


@dataclass(frozen=True, slots=True)
class Composition:
    """A complete, deterministic description of one poster.

    This is the hand-off between the composer (decides *what* the poster is)
    and the renderer (decides *how* it is drawn). It is fully serialisable and
    contains everything needed to reproduce the artwork bit-for-bit, which is
    what makes the system deterministic, cacheable, and testable.
    """

    placements: tuple[Placement, ...]
    """Birds to draw, in no particular order; `z` governs draw order."""

    species_caption: tuple[str, ...]
    """Common names for the caption list, in display order (most heard first)."""

    generated_at: datetime
    """When this composition was produced (for the renderer's records only;
    never shown on the poster)."""

    @property
    def is_empty(self) -> bool:
        """True when nothing has been heard yet (e.g. just after midnight)."""
        return len(self.placements) == 0
