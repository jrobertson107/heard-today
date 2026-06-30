"""Real, local bird recognition via BirdNET.

This adapter captures short audio chunks from the microphone, runs BirdNET
inference locally, and yields only detections above the configured confidence
threshold. **No audio leaves the device, and no raw audio is written to disk**
beyond a transient buffer that is deleted immediately after analysis — unless
``AudioConfig.retain_audio_for_debug`` is explicitly enabled, the single
auditable exception to the no-audio rule.

It runs unchanged on a Mac (for prototyping against the built-in or a USB mic)
and on the Raspberry Pi (against the weatherproof garden mic).

The heavy dependencies (``birdnetlib``, ``sounddevice`` and, transitively,
TensorFlow Lite) are imported inside methods so this module imports cleanly on a
machine that does not have them installed.
"""

from __future__ import annotations

import logging
import tempfile
import wave
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from ..config import AudioConfig
from ..domain import Detection, Species

logger = logging.getLogger(__name__)

# BirdNET's models expect 48 kHz mono. birdnetlib will resample if needed, but
# capturing at the target rate avoids an extra conversion.
_TARGET_SAMPLE_RATE = 48_000


class BirdNetDetector:
    """Continuous local inference producing confirmed detections.

    Args:
        config: Audio settings, including the confidence threshold below which
            detections are discarded and never stored, and optional location to
            weight plausible species.
        chunk_seconds: Length of each analysed audio window. BirdNET operates on
            3-second windows; a slightly longer window gives it more context.
        sample_rate: Capture rate. Defaults to BirdNET's native 48 kHz.
        device: Optional input device index/name for sounddevice; None uses the
            system default input.
        debug_audio_dir: Where retained WAVs are written when debugging is on.
    """

    def __init__(
        self,
        config: AudioConfig,
        *,
        chunk_seconds: float = 3.0,
        sample_rate: int = _TARGET_SAMPLE_RATE,
        device: int | str | None = None,
        debug_audio_dir: Path | None = None,
    ) -> None:
        self._config = config
        self._chunk_seconds = chunk_seconds
        self._sample_rate = sample_rate
        self._device = device
        self._debug_audio_dir = debug_audio_dir

    def listen(self) -> Iterator[Detection]:
        """Capture audio and yield confirmed detections, indefinitely."""
        return self._capture_loop()

    def _capture_loop(self) -> Iterator[Detection]:
        import numpy as np
        import sounddevice as sd
        from birdnetlib import Recording
        from birdnetlib.analyzer import Analyzer

        # The analyzer loads the model once; reused for every chunk.
        analyzer = Analyzer()
        frames_per_chunk = int(self._sample_rate * self._chunk_seconds)
        logger.info(
            "BirdNET listening: %.1fs chunks at %d Hz (min confidence %.2f).",
            self._chunk_seconds,
            self._sample_rate,
            self._config.min_confidence,
        )

        with sd.InputStream(
            samplerate=self._sample_rate,
            channels=1,
            dtype="float32",
            device=self._device,
        ) as stream:
            while True:
                # Block until a full chunk of audio is captured.
                audio, overflowed = stream.read(frames_per_chunk)
                if overflowed:
                    logger.debug("Audio input overflowed; some samples dropped.")
                # `audio` is shape (frames, 1); flatten to mono.
                chunk = np.asarray(audio, dtype=np.float32).reshape(-1)
                # `yield from` so each detection in the chunk is emitted.
                yield from self._analyse_chunk(chunk, analyzer, Recording)

    def _analyse_chunk(
        self,
        chunk: object,  # numpy.ndarray[float32]; kept loose to avoid a hard numpy type dep
        analyzer: object,
        recording_cls: type,
    ) -> Iterator[Detection]:
        """Run BirdNET on one captured chunk, yielding confirmed detections.

        The chunk is written to a transient WAV (birdnetlib analyses files),
        analysed, then the WAV is deleted immediately — unless debug retention
        is enabled. The timestamp is taken at analysis time.
        """
        wav_path = self._write_wav(chunk)
        try:
            recording = recording_cls(
                analyzer,
                str(wav_path),
                min_conf=self._config.min_confidence,
                lat=self._config.latitude,
                lon=self._config.longitude,
            )
            recording.analyze()
            now = datetime.now(UTC)
            for det in recording.detections:
                yield Detection(
                    species=Species(
                        scientific_name=det["scientific_name"],
                        common_name=det["common_name"],
                    ),
                    confidence=float(det["confidence"]),
                    detected_at=now,
                )
        finally:
            if not self._config.retain_audio_for_debug:
                wav_path.unlink(missing_ok=True)

    def _write_wav(self, chunk: object) -> Path:
        """Write a mono float32 chunk to a 16-bit PCM WAV and return its path."""
        import numpy as np

        samples = np.asarray(chunk, dtype=np.float32)
        # Convert float [-1, 1] to 16-bit PCM.
        pcm = np.clip(samples, -1.0, 1.0)
        pcm16 = (pcm * 32767.0).astype(np.int16)

        if self._config.retain_audio_for_debug and self._debug_audio_dir is not None:
            self._debug_audio_dir.mkdir(parents=True, exist_ok=True)
            # A stable-ish name; collisions are harmless (debug-only).
            path = self._debug_audio_dir / f"chunk-{datetime.now(UTC):%Y%m%dT%H%M%S%f}.wav"
        else:
            fd, name = tempfile.mkstemp(suffix=".wav", prefix="heard-chunk-")
            Path(name).touch()
            import os

            os.close(fd)
            path = Path(name)

        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)  # 16-bit
            wav.setframerate(self._sample_rate)
            wav.writeframes(pcm16.tobytes())
        return path
