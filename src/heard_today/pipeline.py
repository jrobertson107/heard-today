"""The hourly refresh — the one thing that ever changes the poster.

`PosterRefresh` is the orchestrator. Once an hour it performs exactly the
sequence the brief prescribes:

    read 24h detections -> aggregate by species -> compose -> render -> display

It depends only on the protocols in `interfaces`, so any component can be a real
implementation or a fake. It holds no state between refreshes — each refresh is
a pure function of what has been heard.

The listener (writing detections) runs separately and continuously; this module
only ever *reads* detections.
"""

from __future__ import annotations

import logging
from pathlib import Path

from .interfaces import Composer, DetectionStore, Display, Renderer

logger = logging.getLogger(__name__)


class PosterRefresh:
    """Composes, renders, and displays a fresh poster from recent detections."""

    def __init__(
        self,
        *,
        store: DetectionStore,
        composer: Composer,
        renderer: Renderer,
        display: Display,
        window_hours: int,
        output_path: Path,
    ) -> None:
        self._store = store
        self._composer = composer
        self._renderer = renderer
        self._display = display
        self._window_hours = window_hours
        self._output = output_path

    def run_once(self) -> Path:
        """Perform a single refresh and return the path of the poster shown.

        This is deliberately the whole job: there are no partial updates, no
        animations, no notifications. Just one quiet, considered new print.
        """
        tallies = self._store.tallies_within(window_hours=self._window_hours)
        logger.info("Refreshing poster from %d species heard.", len(tallies))

        composition = self._composer.compose(tallies)
        poster = self._renderer.render(composition, output=self._output)
        self._display.show(poster)

        logger.info("Poster refreshed: %s", poster)
        return poster
