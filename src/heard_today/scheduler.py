"""Slow, hourly scheduling.

The poster refreshes once per hour, on the hour. We avoid third-party schedulers
(APScheduler, cron-as-a-library) — the requirement is so simple that a clear
sleep-until-the-next-hour loop is the most maintainable thing, and it makes the
"slow computing" cadence obvious in the code.

In production this loop runs under a process supervisor (systemd) so it restarts
if it ever dies; the loop itself just keeps a steady, calm beat.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def seconds_until_next_hour(now: datetime) -> float:
    """Seconds from `now` until the next exact hour boundary.

    Pure and testable. A small constant could be added by the caller to avoid
    firing a hair before the boundary, but the renderer's own latency makes that
    unnecessary in practice.
    """
    next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    return (next_hour - now).total_seconds()


def run_hourly(
    task: Callable[[], object],
    *,
    now: Callable[[], datetime],
    sleep: Callable[[float], None] = time.sleep,
    run_immediately: bool = True,
) -> None:
    """Run `task` once per hour, on the hour, forever.

    Args:
        task: The work to perform each hour (here, a poster refresh).
        now: Returns the current local time. Injected for testability.
        sleep: Sleep function. Injected for testability.
        run_immediately: If True, refresh once on startup so the frame is never
            blank while waiting for the first hour boundary.
    """
    if run_immediately:
        _safely(task)

    while True:
        delay = seconds_until_next_hour(now())
        logger.debug("Sleeping %.0fs until the next hour.", delay)
        sleep(delay)
        _safely(task)


def _safely(task: Callable[[], object]) -> None:
    """Run a refresh, never letting one bad hour stop the calm beat.

    A failed render (e.g. a transient browser hiccup) should leave the previous
    poster untouched and simply try again next hour, rather than crash the
    object hanging on the wall.
    """
    try:
        task()
    except Exception:
        logger.exception("Poster refresh failed; keeping the previous poster.")
