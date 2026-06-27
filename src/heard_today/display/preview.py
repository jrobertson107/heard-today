"""A development display that previews the poster on a Mac.

It copies the rendered poster to the stable `current.png` location the frame
conceptually reads, and optionally opens it in the system image viewer so you
can watch the artwork evolve as you iterate. No hardware required.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


class PreviewDisplay:
    """Shows the poster by opening the image file (or just placing it)."""

    def __init__(self, *, current_poster: Path, open_viewer: bool = True) -> None:
        self._current = current_poster
        self._open_viewer = open_viewer

    def show(self, image_path: Path) -> None:
        """Publish `image_path` as the current poster and optionally open it."""
        self._current.parent.mkdir(parents=True, exist_ok=True)
        if image_path.resolve() != self._current.resolve():
            shutil.copyfile(image_path, self._current)

        if self._open_viewer:
            self._open(self._current)

    @staticmethod
    def _open(path: Path) -> None:
        """Open `path` in the platform's default image viewer, best-effort."""
        try:
            if sys.platform == "darwin":
                subprocess.run(["open", str(path)], check=False)
            elif sys.platform.startswith("linux"):
                subprocess.run(["xdg-open", str(path)], check=False)
            # On other platforms we simply leave the file in place.
        except OSError:
            # Previewing is a convenience; never let it break a refresh.
            pass
