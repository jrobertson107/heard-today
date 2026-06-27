"""Tests for the SQLite detection store: storage, aggregation, windowing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from heard_today.database import SqliteDetectionStore
from heard_today.domain import Detection, Species


@pytest.fixture
def store(tmp_path: Path) -> SqliteDetectionStore:
    return SqliteDetectionStore(tmp_path / "heard.sqlite3")


def _det(common: str, *, ago_hours: float, confidence: float = 0.9) -> Detection:
    species = Species(scientific_name=f"Sci {common}", common_name=common)
    return Detection(
        species=species,
        confidence=confidence,
        detected_at=datetime.now(UTC) - timedelta(hours=ago_hours),
    )


def test_records_and_aggregates_by_frequency(store: SqliteDetectionStore) -> None:
    for _ in range(3):
        store.record(_det("Robin", ago_hours=1))
    for _ in range(2):
        store.record(_det("Blue Tit", ago_hours=2))
    store.record(_det("Wren", ago_hours=3))

    tallies = store.tallies_within(window_hours=24)

    assert [(t.species.common_name, t.count) for t in tallies] == [
        ("Robin", 3),
        ("Blue Tit", 2),
        ("Wren", 1),
    ]


def test_excludes_detections_outside_window(store: SqliteDetectionStore) -> None:
    store.record(_det("Robin", ago_hours=1))
    store.record(_det("Blackbird", ago_hours=30))  # older than 24h

    tallies = store.tallies_within(window_hours=24)

    assert [t.species.common_name for t in tallies] == ["Robin"]


def test_ties_broken_deterministically_by_name(store: SqliteDetectionStore) -> None:
    store.record(_det("Zebra Finch", ago_hours=1))
    store.record(_det("Avocet", ago_hours=1))

    tallies = store.tallies_within(window_hours=24)

    # Equal counts -> alphabetical, so the poster is reproducible.
    assert [t.species.common_name for t in tallies] == ["Avocet", "Zebra Finch"]


def test_empty_store_returns_no_tallies(store: SqliteDetectionStore) -> None:
    assert store.tallies_within(window_hours=24) == []


def test_purge_removes_old_rows(store: SqliteDetectionStore) -> None:
    store.record(_det("Robin", ago_hours=1))
    store.record(_det("Blackbird", ago_hours=24 * 40))

    removed = store.purge_older_than(days=30)

    assert removed == 1
    assert [t.species.common_name for t in store.tallies_within(window_hours=24 * 365)] == [
        "Robin"
    ]
