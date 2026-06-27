"""SQLite implementation of `DetectionStore`.

A deliberately small, dependency-free store built on the standard library's
``sqlite3``. We avoid an ORM: the schema is one table, the queries are two, and
explicit SQL keeps the privacy guarantees obvious — you can read this file and
confirm that no audio is ever stored.

Time handling: all instants are stored as UTC ISO-8601 strings. The "previous
24 hours" window is computed relative to *now*, which is what the brief asks the
hourly refresh to read. The midnight reset is an emergent property — by the time
the clock passes midnight, yesterday's detections naturally age out of the
rolling 24h window — but we also expose an explicit purge for housekeeping.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..domain import Detection, Species, SpeciesTally

_SCHEMA = """
CREATE TABLE IF NOT EXISTS detections (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    scientific_name  TEXT    NOT NULL,
    common_name      TEXT    NOT NULL,
    confidence       REAL    NOT NULL,
    detected_at_utc  TEXT    NOT NULL  -- ISO-8601, UTC
);

-- The hourly refresh only ever queries by recency, so index the timestamp.
CREATE INDEX IF NOT EXISTS idx_detections_time
    ON detections (detected_at_utc);
"""


class SqliteDetectionStore:
    """Persists detections and aggregates them for the composer.

    The store opens a fresh connection per operation. Detection writes are
    infrequent (a handful per minute at most) and the hourly read is a single
    query, so connection pooling would be premature complexity. This also makes
    the store safe to share across the listener thread and the scheduler.
    """

    def __init__(self, database_path: Path) -> None:
        self._path = database_path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path, isolation_level=None)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=5000")
            yield conn
        finally:
            conn.close()

    def _initialise(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def record(self, detection: Detection) -> None:
        """Persist a single confirmed detection."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO detections
                    (scientific_name, common_name, confidence, detected_at_utc)
                VALUES (?, ?, ?, ?)
                """,
                (
                    detection.species.scientific_name,
                    detection.species.common_name,
                    detection.confidence,
                    detection.detected_at.astimezone(UTC).isoformat(),
                ),
            )

    def tallies_within(self, *, window_hours: int) -> list[SpeciesTally]:
        """Aggregate the last `window_hours` of detections by species.

        Returns one tally per species, most-heard first. Ties are broken by
        common name so the ordering — and therefore the resulting poster — is
        fully deterministic.
        """
        cutoff = (datetime.now(UTC) - timedelta(hours=window_hours)).isoformat()
        with self._connect() as conn, closing(conn.cursor()) as cur:
            cur.execute(
                """
                SELECT scientific_name,
                       common_name,
                       COUNT(*) AS heard_count
                FROM detections
                WHERE detected_at_utc >= ?
                GROUP BY scientific_name, common_name
                ORDER BY heard_count DESC, common_name ASC
                """,
                (cutoff,),
            )
            return [
                SpeciesTally(
                    species=Species(
                        scientific_name=row[0],
                        common_name=row[1],
                    ),
                    count=int(row[2]),
                )
                for row in cur.fetchall()
            ]

    def purge_older_than(self, *, days: int) -> int:
        """Delete detections older than `days`. Returns rows removed.

        Housekeeping only — the rolling window already excludes old detections
        from posters. Keeps the database from growing without bound on a device
        meant to run untouched for years.
        """
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self._connect() as conn, closing(conn.cursor()) as cur:
            cur.execute("DELETE FROM detections WHERE detected_at_utc < ?", (cutoff,))
            return cur.rowcount
