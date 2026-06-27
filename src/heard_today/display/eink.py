"""The physical e-ink panel driver (Raspberry Pi).

This presents the rendered poster on a large colour e-ink display. Colour e-ink
panels have a small native palette (commonly 6-7 colours) and a slow, full
refresh — both of which suit this project: the slow refresh *is* the point, and
the limited palette gives the print its quiet, screen-printed character.

The concrete panel library (e.g. Pimoroni ``inky`` for Inky Impression, or a
Waveshare driver) is imported lazily because it only exists on the Pi. Like the
BirdNET adapter, this is a documented stub: the panel-specific details — exact
model, resolution, colour saturation — are best finalised against the hardware,
which we do not have yet. The contract (`show`) is fully specified.
"""

from __future__ import annotations

from pathlib import Path

from ..config import RenderConfig


class EinkDisplay:
    """Drives a colour e-ink panel via its vendor library.

    Args:
        render_config: Provides the target resolution so the poster can be
            fitted to the panel without distortion.
        saturation: Colour saturation passed to the panel (0-1). Lower values
            read as a softer, more print-like image, which fits the brief.
    """

    def __init__(self, render_config: RenderConfig, *, saturation: float = 0.6) -> None:
        self._render_config = render_config
        self._saturation = saturation

    def show(self, image_path: Path) -> None:
        """Push the poster image to the panel.

        Outline of the real implementation (to be finalised against hardware):

        1. Construct the vendor display object (auto-detecting the panel).
        2. Open the rendered PNG with Pillow, fit it to the panel resolution
           (letterboxing onto the paper colour rather than stretching).
        3. Hand the image to the panel with the configured saturation and
           trigger a single full refresh.

        Until the hardware is in hand, this raises a clear error so the preview
        display is used instead.
        """
        raise NotImplementedError(
            "EinkDisplay is a hardware-bound stub. Install the 'eink' extra on "
            "the Raspberry Pi and implement panel output against the real "
            "display. For development on a Mac, use PreviewDisplay."
        )
