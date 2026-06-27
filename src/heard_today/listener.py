"""The detection listener loop.

Drains a `Detector`'s stream and writes every confirmed detection to the store.
This runs continuously and independently of the hourly refresh — birds are heard
all day; the poster only redraws on the hour.

Kept tiny on purpose: the intelligence (what counts as a detection) lives in the
detector; the durability lives in the store; this loop just connects them.
"""

from __future__ import annotations

import logging

from .interfaces import DetectionStore, Detector

logger = logging.getLogger(__name__)


def run_listener(detector: Detector, store: DetectionStore) -> None:
    """Record confirmed detections from `detector` into `store`, indefinitely."""
    logger.info("Listening for birds.")
    for detection in detector.listen():
        store.record(detection)
        logger.debug(
            "Heard %s (%.2f).",
            detection.species.common_name,
            detection.confidence,
        )
