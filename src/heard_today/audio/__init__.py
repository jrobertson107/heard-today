"""Continuous, local bird recognition.

Two implementations of the `Detector` protocol live here:

* `BirdNetDetector` — real local inference on the Pi via birdnetlib. No audio
  ever leaves the device.
* `ReplayDetector` — a deterministic fake for development on a Mac, where no
  microphone or BirdNET install is present.

The heavy BirdNET dependencies are imported lazily so this package imports
cleanly on a development machine.
"""

from .replay import ReplayDetector

__all__ = ["BirdNetDetector", "ReplayDetector"]


def __getattr__(name: str) -> object:
    # Lazy attribute access keeps `import heard_today.audio` cheap and avoids
    # importing TensorFlow Lite unless the real detector is actually used.
    if name == "BirdNetDetector":
        from .birdnet import BirdNetDetector

        return BirdNetDetector
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
