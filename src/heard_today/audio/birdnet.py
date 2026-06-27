"""Real, local bird recognition via BirdNET.

This adapter runs entirely on the Raspberry Pi. It captures short audio chunks
from the external microphone, runs BirdNET inference locally, and yields only
detections above the configured confidence threshold. **No audio leaves the
device, and no raw audio is written to disk** unless debugging is explicitly
enabled in config.

The heavy dependencies (``birdnetlib``, ``sounddevice`` and, transitively,
TensorFlow Lite) are imported inside methods so that this module can be imported
on a development machine without them installed. On a Mac you would never
instantiate this class — you would use `ReplayDetector` instead.

This file is intentionally a thin, well-documented stub of the capture loop: the
exact chunking, resampling and microphone parameters are best tuned against the
real hardware, which we do not have yet. The contract (`listen`) and the privacy
guarantees are fully specified here.
"""

from __future__ import annotations

from collections.abc import Iterator

from ..config import AudioConfig
from ..domain import Detection


class BirdNetDetector:
    """Continuous local inference producing confirmed detections.

    Args:
        config: Audio settings, including the confidence threshold below which
            detections are discarded and never stored.
        chunk_seconds: Length of each analysed audio window. BirdNET works on
            3-second windows by default.
    """

    def __init__(self, config: AudioConfig, *, chunk_seconds: float = 3.0) -> None:
        self._config = config
        self._chunk_seconds = chunk_seconds

    def listen(self) -> Iterator[Detection]:
        """Capture audio and yield confirmed detections, indefinitely.

        Outline of the real implementation (to be finalised against hardware):

        1. Open the microphone stream with ``sounddevice`` at BirdNET's
           expected sample rate (48 kHz mono).
        2. Accumulate ``chunk_seconds`` of audio into an in-memory buffer.
        3. Run ``birdnetlib`` analysis on the buffer (optionally weighted by the
           configured latitude/longitude and week of year).
        4. For each species above ``config.min_confidence``, yield a
           `Detection` stamped with the current time.
        5. Discard the audio buffer immediately. Only if
           ``config.retain_audio_for_debug`` is set is the chunk written to a
           temporary WAV — and that path is the single, auditable exception to
           the no-audio rule.

        Until the hardware is in hand, this raises a clear error so that nobody
        mistakes the stub for a working microphone path; development uses
        `ReplayDetector`.
        """
        # `listen` is part of the `Detector` protocol and must return an
        # iterator of detections. The real implementation will be a generator
        # yielding `Detection`s; here we delegate to a helper that raises, so
        # the public method's signature stays honest without unreachable code.
        return self._capture_loop()

    def _capture_loop(self) -> Iterator[Detection]:
        raise NotImplementedError(
            "BirdNetDetector is a hardware-bound stub. Install the 'audio' "
            "extra on the Raspberry Pi and implement the capture loop against "
            "the real microphone. For development on a Mac, use ReplayDetector."
        )
