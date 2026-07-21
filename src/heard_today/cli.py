"""Command-line entry points.

A thin Typer wrapper over the composition root. Each command assembles only the
components it needs and runs one well-defined job. The commands mirror the
project's two long-running concerns (listen, refresh) plus development helpers
(seed, preview).

Nothing here contains logic beyond wiring; the behaviour lives in the components.
"""

from __future__ import annotations

import logging

import typer

from . import factory
from .audio import ReplayDetector
from .config import load_settings
from .interfaces import Detector
from .listener import run_listener
from .scheduler import run_hourly

app = typer.Typer(
    add_completion=False,
    help="Heard Today — a quiet print that reflects the birds in the garden.",
)


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%H:%M:%S",
    )


@app.command()
def listen(
    replay: bool = typer.Option(
        False,
        "--replay",
        help="Use the deterministic fake detector (for development on a Mac).",
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Listen continuously and record confirmed detections.

    On the Pi, omit --replay to use local BirdNET inference. On a Mac, pass
    --replay to populate the database with a plausible stream of garden birds.
    """
    _configure_logging(verbose)
    settings = load_settings()
    store = factory.build_store(settings)

    detector: Detector
    if replay:
        detector = ReplayDetector(interval_seconds=1.0)
    else:
        # Import the submodule directly so the concrete type is known, while
        # still deferring the heavy BirdNET import until it is needed.
        from .audio.birdnet import BirdNetDetector

        detector = BirdNetDetector(settings.audio)

    run_listener(detector, store)


@app.command()
def run(
    eink: bool = typer.Option(
        False,
        "--eink",
        help="Drive the physical e-ink panel (Pi).",
    ),
    web: bool = typer.Option(
        False,
        "--web",
        help="Publish to the local web viewer (run `heard serve` alongside).",
    ),
    once: bool = typer.Option(
        False,
        "--once",
        help="Refresh a single poster now and exit, instead of running on a schedule.",
    ),
    interval: int = typer.Option(
        0,
        "--interval",
        help="Seconds between refreshes for prototyping (e.g. 60). 0 = hourly, on the hour.",
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Run the poster refresh (the display side of the system).

    Defaults to the hourly, on-the-hour cadence and the Mac preview display.
    For prototyping, `--web` publishes to the local viewer and `--interval 60`
    refreshes far more often so you can watch the artwork change.
    """
    _configure_logging(verbose)
    settings = load_settings()
    if eink:
        display = factory.build_eink_display(settings)
    elif web:
        display = factory.build_web_display(settings)
    else:
        display = factory.build_preview_display(settings)
    refresh = factory.build_refresh(settings, display=display)

    if once:
        refresh.run_once()
        return

    if interval > 0:
        import time

        while True:
            refresh.run_once()
            time.sleep(interval)

    from datetime import datetime

    run_hourly(refresh.run_once, now=lambda: datetime.now(settings.timezone))


@app.command()
def serve(
    port: int = typer.Option(8000, help="Port for the local web viewer."),
    host: str = typer.Option("0.0.0.0", help="Bind address (default: all interfaces)."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Serve the current poster as an auto-refreshing local web page.

    Run this alongside `heard run --web`. Open http://localhost:<port>/ on this
    Mac, or http://<your-mac-ip>:<port>/ on a phone on the same network. A
    detection-review page is served at /review, where you can mark a detection
    as wrong ("not this bird") so it never appears on the poster.
    """
    _configure_logging(verbose)
    settings = load_settings()
    from .display.web import serve as serve_posters

    serve_posters(
        settings.paths.served_poster,
        host=host,
        port=port,
        store=factory.build_store(settings),
    )


@app.command()
def seed(
    count: int = typer.Option(120, help="How many fake detections to insert."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Populate the database with fake detections (development convenience).

    Lets you see a full, busy poster immediately on a Mac without waiting for
    real birds. Uses the same deterministic replay detector as `listen --replay`.
    """
    _configure_logging(verbose)
    settings = load_settings()
    store = factory.build_store(settings)

    detector = ReplayDetector(limit=count)
    inserted = 0
    for detection in detector.listen():
        store.record(detection)
        inserted += 1
    typer.echo(f"Inserted {inserted} fake detections into {settings.paths.database}.")


@app.command()
def preview(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    """Compose and render a poster from current data, then open it (Mac).

    Equivalent to `run --once` but always uses the preview display. The quickest
    way to iterate on the artwork.
    """
    _configure_logging(verbose)
    settings = load_settings()
    refresh = factory.build_refresh(settings, display=factory.build_preview_display(settings))
    poster = refresh.run_once()
    typer.echo(f"Poster written to {poster}")


if __name__ == "__main__":
    app()
