"""Tests for the hourly scheduling maths."""

from __future__ import annotations

from datetime import UTC, datetime

from heard_today.scheduler import seconds_until_next_hour


def test_seconds_until_next_hour_midway() -> None:
    now = datetime(2026, 6, 27, 9, 30, 0, tzinfo=UTC)
    assert seconds_until_next_hour(now) == 30 * 60


def test_seconds_until_next_hour_just_after_the_hour() -> None:
    now = datetime(2026, 6, 27, 9, 0, 1, tzinfo=UTC)
    assert seconds_until_next_hour(now) == 3600 - 1


def test_exactly_on_the_hour_waits_a_full_hour() -> None:
    now = datetime(2026, 6, 27, 9, 0, 0, tzinfo=UTC)
    assert seconds_until_next_hour(now) == 3600
