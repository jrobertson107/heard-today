"""A deterministic fake detector for development.

On a Mac there is no weatherproof microphone and no BirdNET install, but we
still want to exercise the whole pipeline and see a real poster. `ReplayDetector`
emits a scripted sequence of detections drawn from the garden species in the
illustration library, so `heard listen --replay` populates the database with
plausible data.

It is deterministic (seeded) so tests and demos are reproducible.
"""

from __future__ import annotations

import random
import time
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime

from ..domain import Detection, Species

# A small cast of common British garden birds, matching the seed illustration
# library. The weights bias the stream so some birds are clearly "heard more",
# which gives the composer something interesting to rank.
_GARDEN_BIRDS: Sequence[tuple[Species, float]] = (
    (Species("Erithacus rubecula", "European Robin"), 5.0),
    (Species("Cyanistes caeruleus", "Blue Tit"), 4.0),
    (Species("Aegithalos caudatus", "Long-tailed Tit"), 2.0),
    (Species("Turdus merula", "Common Blackbird"), 3.5),
    (Species("Parus major", "Great Tit"), 3.0),
    (Species("Fringilla coelebs", "Common Chaffinch"), 1.5),
    (Species("Carduelis carduelis", "European Goldfinch"), 1.5),
    (Species("Prunella modularis", "Dunnock"), 1.0),
    (Species("Troglodytes troglodytes", "Eurasian Wren"), 1.0),
    (Species("Sitta europaea", "Eurasian Nuthatch"), 0.7),
)


class ReplayDetector:
    """Yields a deterministic, weighted-random stream of garden detections."""

    def __init__(
        self,
        *,
        seed: int = 1,
        interval_seconds: float = 0.0,
        limit: int | None = None,
    ) -> None:
        """Create a replay detector.

        Args:
            seed: Seeds the RNG so the stream is reproducible.
            interval_seconds: Real delay between detections. 0 (the default)
                emits as fast as possible, for seeding a database or tests.
            limit: Stop after this many detections; None streams forever.
        """
        self._rng = random.Random(seed)
        self._interval = interval_seconds
        self._limit = limit
        self._species, self._weights = zip(*_GARDEN_BIRDS, strict=True)

    def listen(self) -> Iterator[Detection]:
        """Yield scripted detections, honouring the configured interval/limit."""
        emitted = 0
        while self._limit is None or emitted < self._limit:
            species = self._rng.choices(self._species, weights=self._weights, k=1)[0]
            # Confidences cluster high, as confirmed detections would.
            confidence = round(self._rng.uniform(0.72, 0.98), 3)
            yield Detection(
                species=species,
                confidence=confidence,
                detected_at=datetime.now(UTC),
            )
            emitted += 1
            if self._interval > 0:
                time.sleep(self._interval)
