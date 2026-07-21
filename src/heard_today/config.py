"""Application configuration.

A single, immutable, strongly typed settings object assembled once at startup
and then injected into every component. No component reaches for global state or
environment variables on its own — they receive exactly the slice of config
they need. This keeps components testable and replaceable.

Values may be overridden by environment variables prefixed with ``HEARD_`` so
the same code runs unchanged on a Mac and on the Pi.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from platformdirs import user_data_path

_APP_NAME = "heard-today"


def _data_root() -> Path:
    """The base directory for runtime artefacts (database, posters).

    On a Mac this lands under ~/Library/Application Support; on the Pi under
    ~/.local/share. Overridable with HEARD_DATA_DIR for development.
    """
    override = os.environ.get("HEARD_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return user_data_path(_APP_NAME)


@dataclass(frozen=True, slots=True)
class AudioConfig:
    """Settings for continuous local bird recognition."""

    min_confidence: float = 0.7
    """Detections below this confidence are discarded, never stored."""

    latitude: float | None = 51.615
    longitude: float | None = -0.135
    """Garden location (default: N11, North London), used by BirdNET to weight
    plausible species and cut exotic false positives. Coarse by nature, and it
    never leaves the device. Override with HEARD_LAT / HEARD_LON."""

    retain_audio_for_debug: bool = False
    """When False (the default) no raw audio is ever written to disk."""


@dataclass(frozen=True, slots=True)
class CompositionConfig:
    """Settings governing how a poster is composed from detections."""

    observation_window_hours: int = 24
    """How far back detections are aggregated. The brief's "previous 24 hours".
    Combined with the midnight reset, this is what makes the poster feel like
    "today"."""

    max_visible_species: int = 9
    """Cap on distinct birds shown (~8-10 in the brief). Beyond this, the
    composition changes rather than growing cluttered."""

    layout_seed: int = 1
    """Seed for the deterministic placement jitter. The same detections always
    produce the same poster; changing the seed reshuffles the art direction."""

    birds_face_right: bool = True
    """Which way the illustrations naturally face. The composer mirrors birds so
    they look *into* the composition; set this to match how the art is drawn."""


@dataclass(frozen=True, slots=True)
class RenderConfig:
    """Settings for turning a Composition into an image."""

    width_px: int = 1404
    height_px: int = 1872
    """Output resolution. Defaults match a common A-size colour e-ink panel at
    a portrait aspect; the renderer scales the layout to fit, so any panel
    works."""

    background_hex: str = "#f4f1ea"
    """The warm paper tone of an editorial print."""


@dataclass(frozen=True, slots=True)
class DisplayConfig:
    """Settings for the physical (or simulated) display."""

    open_preview: bool = True
    """On the Mac, whether the preview display opens the rendered poster."""


@dataclass(frozen=True, slots=True)
class Paths:
    """Filesystem locations, all derived from a single data root."""

    data_root: Path
    assets_dir: Path
    fonts_dir: Path

    @property
    def database(self) -> Path:
        """The SQLite database of detections."""
        return self.data_root / "heard.sqlite3"

    @property
    def posters_dir(self) -> Path:
        """Directory holding rendered poster images."""
        return self.data_root / "posters"

    @property
    def current_poster(self) -> Path:
        """The single, stable path the display reads. Always the latest poster.

        The frame shows one image; we overwrite it rather than accumulating, in
        keeping with "today".
        """
        return self.posters_dir / "current.png"

    @property
    def served_poster(self) -> Path:
        """The poster the local web viewer serves (the prototyping display)."""
        return self.posters_dir / "served.png"


@dataclass(frozen=True, slots=True)
class Settings:
    """The complete application configuration."""

    timezone: ZoneInfo
    paths: Paths
    audio: AudioConfig = field(default_factory=AudioConfig)
    composition: CompositionConfig = field(default_factory=CompositionConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)


def load_settings() -> Settings:
    """Assemble settings from defaults and environment overrides.

    This is the one place environment variables are read. Components receive a
    fully resolved `Settings` and never touch `os.environ` themselves.
    """
    tz_name = os.environ.get("HEARD_TZ", "Europe/London")
    project_root = Path(__file__).resolve().parent.parent.parent

    paths = Paths(
        data_root=_data_root(),
        # Assets and fonts are shipped with the repo, not user data.
        assets_dir=project_root / "assets",
        fonts_dir=project_root / "fonts",
    )

    audio = AudioConfig(
        min_confidence=float(os.environ.get("HEARD_MIN_CONFIDENCE", "0.7")),
        latitude=float(os.environ.get("HEARD_LAT", "51.615")),
        longitude=float(os.environ.get("HEARD_LON", "-0.135")),
        retain_audio_for_debug=os.environ.get("HEARD_RETAIN_AUDIO", "") == "1",
    )

    return Settings(timezone=ZoneInfo(tz_name), paths=paths, audio=audio)
