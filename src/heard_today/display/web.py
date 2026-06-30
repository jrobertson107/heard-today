"""A local web viewer for the current poster.

A development/prototyping `Display` that serves the latest poster over HTTP on
the local network. Open it on a laptop, or on a phone propped in a frame, to get
the "glance at it on the wall" feel before committing to e-ink hardware.

It uses only the standard library — no web framework — so it adds no
dependencies and runs anywhere. The page quietly polls for the current image and
swaps it in when it changes; nothing flashes, in keeping with the brief.

Two cooperating pieces:

* `WebDisplay` satisfies the `Display` protocol — `show()` simply publishes the
  poster to the path the server reads. The hourly refresh treats it like any
  other display.
* `serve()` runs the HTTP server (typically in its own process via the CLI).
"""

from __future__ import annotations

import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

logger = logging.getLogger(__name__)

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Heard Today</title>
<style>
  html, body {
    margin: 0; height: 100%;
    background: #1a1714;
    display: flex; align-items: center; justify-content: center;
  }
  /* The poster fills the frame, letterboxed onto a deep mat. */
  img {
    max-width: 100vw; max-height: 100vh;
    object-fit: contain;
    /* A gentle crossfade so a refresh feels like a slow change, never a flash. */
    transition: opacity 1.2s ease;
  }
</style>
</head>
<body>
  <img id="poster" src="poster.png" alt="Heard Today" />
<script>
  // Poll for a new poster without ever flashing: only swap when the image's
  // last-modified actually changes, and crossfade it in.
  const img = document.getElementById('poster');
  let current = null;
  async function check() {
    try {
      const res = await fetch('poster.png', { method: 'HEAD', cache: 'no-store' });
      const tag = res.headers.get('last-modified') || res.headers.get('etag');
      if (tag && tag !== current) {
        current = tag;
        const next = new Image();
        next.onload = () => { img.style.opacity = 0;
          setTimeout(() => { img.src = next.src; img.style.opacity = 1; }, 600); };
        next.src = 'poster.png?t=' + Date.now();
      }
    } catch (e) { /* offline or starting up; try again next tick */ }
  }
  check();
  setInterval(check, 30000);  // a calm 30s poll; the poster only changes hourly
</script>
</body>
</html>
"""


class WebDisplay:
    """Publishes the poster to the location the local web server serves."""

    def __init__(self, *, served_poster: Path) -> None:
        self._served = served_poster

    def show(self, image_path: Path) -> None:
        """Copy the rendered poster to the served path."""
        import shutil

        self._served.parent.mkdir(parents=True, exist_ok=True)
        if image_path.resolve() != self._served.resolve():
            shutil.copyfile(image_path, self._served)
        logger.info("Published poster to web viewer: %s", self._served)


def serve(poster_path: Path, *, host: str = "0.0.0.0", port: int = 8000) -> None:
    """Run the poster web server until interrupted.

    Serves the auto-refreshing page at ``/`` and the image at ``/poster.png``.
    Binds to all interfaces by default so a phone on the same network can view
    it at ``http://<your-mac-ip>:<port>/``.
    """

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.split("?")[0] in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", _PAGE.encode("utf-8"))
            elif self.path.split("?")[0] == "/poster.png":
                if poster_path.exists():
                    self._send(200, "image/png", poster_path.read_bytes())
                else:
                    self._send(404, "text/plain", b"no poster yet")
            else:
                self._send(404, "text/plain", b"not found")

        def do_HEAD(self) -> None:
            # Used by the page's poll to detect a new poster cheaply.
            if self.path.split("?")[0] == "/poster.png" and poster_path.exists():
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header(
                    "Last-Modified", str(int(poster_path.stat().st_mtime))
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            else:
                self.send_response(404)
                self.end_headers()

        def _send(self, code: int, content_type: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            # Keep the console quiet; this is calm technology.
            return

    server = ThreadingHTTPServer((host, port), Handler)
    logger.info("Poster web viewer on http://%s:%d/ (Ctrl-C to stop)", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
