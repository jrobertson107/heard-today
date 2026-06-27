"""A tiny clock abstraction.

The composer stamps each `Composition` with the time it was generated. To keep
the composer pure and its output reproducible in tests, the clock is injected
rather than read from the global ``datetime.now``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

# A clock is simply "something that tells the current instant".
Clock = Callable[[], datetime]


def system_clock() -> datetime:
    """The real wall clock, in UTC."""
    return datetime.now(UTC)
