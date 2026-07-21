"""Component boundaries.

Every seam in the pipeline is expressed here as a `Protocol`. Concrete
implementations live in their own subpackages and depend only on these
contracts, never on each other. This is what lets us run a fake detector and a
preview display on a Mac, then swap in BirdNET and an e-ink panel on the Pi
without changing a line of the composer, renderer, or orchestrator.

Protocols (structural typing) are preferred over abstract base classes so that
implementations need not import a shared base — they simply *fit the shape*.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Protocol, runtime_checkable

from .domain import Composition, Detection, RecordedDetection, SpeciesTally


@runtime_checkable
class Detector(Protocol):
    """A source of confirmed bird detections.

    Implementations: a real BirdNET listener on the Pi, or a replay/fake
    detector for development. The contract is a blocking stream — the listener
    yields detections as birds are heard, indefinitely.
    """

    def listen(self) -> Iterator[Detection]:
        """Yield confirmed detections as they occur, forever (or until closed).

        Implementations must apply their own confidence threshold; anything
        yielded is considered confirmed and storable.
        """
        ...


@runtime_checkable
class DetectionStore(Protocol):
    """Durable storage of detections and the aggregation the composer needs."""

    def record(self, detection: Detection) -> None:
        """Persist a single confirmed detection."""
        ...

    def tallies_within(self, *, window_hours: int) -> list[SpeciesTally]:
        """Aggregate detections from the last `window_hours` by species.

        Returns one tally per species heard in the window, sorted most-heard
        first. Dismissed detections are excluded. An empty list means nothing
        has been heard (e.g. just after the midnight reset).
        """
        ...

    def recent(
        self, *, limit: int = 50, window_hours: int | None = 24
    ) -> list[RecordedDetection]:
        """Return recent detections (newest first) for review, with their ids."""
        ...

    def set_dismissed(self, detection_id: int, *, dismissed: bool) -> bool:
        """Mark a detection wrong, or restore it. Returns whether a row changed."""
        ...


@runtime_checkable
class Composer(Protocol):
    """Turns a ranking of species into a concrete poster layout."""

    def compose(self, tallies: list[SpeciesTally]) -> Composition:
        """Produce a deterministic `Composition` from species frequencies.

        The same input must always yield the same output (given the same
        configured seed) so posters are reproducible and cacheable.
        """
        ...


@runtime_checkable
class Renderer(Protocol):
    """Draws a `Composition` to an image file on disk."""

    def render(self, composition: Composition, *, output: Path) -> Path:
        """Render the composition to `output` and return the path written."""
        ...


@runtime_checkable
class Display(Protocol):
    """Presents a rendered poster image to the world.

    Implementations: a preview window/file on the Mac, or the e-ink panel
    driver on the Pi. The contract is intentionally tiny — show this image —
    because the object should do exactly one thing.
    """

    def show(self, image_path: Path) -> None:
        """Display the image at `image_path`."""
        ...
