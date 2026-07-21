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

import html
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs

if TYPE_CHECKING:
    from ..interfaces import DetectionStore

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


def serve(
    poster_path: Path,
    *,
    host: str = "0.0.0.0",
    port: int = 8000,
    store: DetectionStore | None = None,
) -> None:
    """Run the poster web server until interrupted.

    Serves the auto-refreshing poster at ``/`` and the image at ``/poster.png``.
    If a `store` is provided, also serves a review page at ``/review`` where the
    owner can mark detections as wrong ("no, that wasn't that bird"); those are
    excluded from future posters. Binds to all interfaces so a phone on the same
    network can reach it at ``http://<your-mac-ip>:<port>/``.
    """

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            route = self.path.split("?")[0]
            if route in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", _PAGE.encode("utf-8"))
            elif route == "/poster.png":
                if poster_path.exists():
                    self._send(200, "image/png", poster_path.read_bytes())
                else:
                    self._send(404, "text/plain", b"no poster yet")
            elif route == "/review":
                if store is None:
                    self._send(404, "text/plain", b"review not available")
                else:
                    self._send(200, "text/html; charset=utf-8", _review_page(store))
            else:
                self._send(404, "text/plain", b"not found")

        def do_POST(self) -> None:
            # Review actions: dismiss (mark wrong) or restore a detection.
            route = self.path.split("?")[0]
            if store is None or route not in ("/review/dismiss", "/review/restore"):
                self._send(404, "text/plain", b"not found")
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            params = parse_qs(body)
            try:
                detection_id = int(params["id"][0])
            except (KeyError, ValueError, IndexError):
                self._send(400, "text/plain", b"bad request")
                return
            store.set_dismissed(detection_id, dismissed=route.endswith("dismiss"))
            # Redirect back to the review page (Post/Redirect/Get).
            self.send_response(303)
            self.send_header("Location", "/review")
            self.end_headers()

        def do_HEAD(self) -> None:
            # Used by the page's poll to detect a new poster cheaply.
            if self.path.split("?")[0] == "/poster.png" and poster_path.exists():
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Last-Modified", str(int(poster_path.stat().st_mtime)))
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
    if store is not None:
        logger.info("Review detections at http://%s:%d/review", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


def _review_page(store: DetectionStore) -> bytes:
    """Render the detection-review page: recent detections with correct/wrong.

    Kept deliberately plain — this is a maintenance view, not the artwork. Birds
    marked wrong are struck through with an "undo"; counted ones offer "not a
    bird?". Non-bird sounds already filtered from the poster are still shown so
    the owner can see what was heard.
    """
    rows = store.recent(limit=100, window_hours=48)
    items: list[str] = []
    for r in rows:
        d = r.detection
        when = d.detected_at.astimezone().strftime("%a %H:%M")
        name = html.escape(d.species.common_name)
        conf = f"{d.confidence:.0%}"
        if r.dismissed:
            action = (
                f'<form method="post" action="/review/restore">'
                f'<input type="hidden" name="id" value="{r.id}">'
                f'<button class="undo">undo</button></form>'
            )
            row_cls = "row dismissed"
        else:
            action = (
                f'<form method="post" action="/review/dismiss">'
                f'<input type="hidden" name="id" value="{r.id}">'
                f'<button class="wrong">not this bird</button></form>'
            )
            row_cls = "row"
        items.append(
            f'<li class="{row_cls}">'
            f'<span class="when">{when}</span>'
            f'<span class="name">{name}</span>'
            f'<span class="conf">{conf}</span>'
            f"{action}</li>"
        )

    body = "\n".join(items) or '<li class="row"><span class="name">nothing heard yet</span></li>'
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Heard Today — review</title>
<style>
  body {{ font-family: -apple-system, system-ui, sans-serif; background: #f4f1ea;
         color: #2b2622; margin: 0; padding: 24px; }}
  h1 {{ font-weight: 500; font-size: 20px; letter-spacing: 0.02em; }}
  p.hint {{ color: #6f675e; font-size: 14px; margin-top: -8px; }}
  ul {{ list-style: none; padding: 0; max-width: 560px; }}
  .row {{ display: flex; align-items: center; gap: 12px; padding: 10px 4px;
          border-bottom: 1px solid #e0d9cc; }}
  .when {{ color: #9b9384; font-size: 13px; width: 84px; flex: none; }}
  .name {{ flex: 1; }}
  .conf {{ color: #9b9384; font-size: 13px; width: 48px; text-align: right; }}
  .dismissed .name, .dismissed .when {{ text-decoration: line-through; color: #b8b0a1; }}
  button {{ border: 1px solid #cfc7b8; background: transparent; color: #6f675e;
            border-radius: 999px; padding: 5px 12px; font-size: 13px; cursor: pointer; }}
  button.wrong:hover {{ border-color: #c4543a; color: #c4543a; }}
  form {{ margin: 0; }}
  a {{ color: #6f675e; }}
</style>
</head>
<body>
  <h1>Heard — review</h1>
  <p class="hint">Marked a bird wrong? It stays for the record but won't appear
  on the poster. <a href="/">← back to poster</a></p>
  <ul>
{body}
  </ul>
</body>
</html>
"""
    return page.encode("utf-8")
