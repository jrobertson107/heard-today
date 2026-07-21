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

from ..domain import Detection, RecordedDetection, Species, SpeciesTally

_SCHEMA = """
CREATE TABLE IF NOT EXISTS detections (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    scientific_name  TEXT    NOT NULL,
    common_name      TEXT    NOT NULL,
    confidence       REAL    NOT NULL,
    detected_at_utc  TEXT    NOT NULL,  -- ISO-8601, UTC
    -- 0 = counted; 1 = the owner marked it wrong ("that wasn't that bird").
    -- Kept for the record but excluded from the poster.
    dismissed        INTEGER NOT NULL DEFAULT 0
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
            self._migrate(conn)

    @staticmethod
    def _migrate(conn: sqlite3.Connection) -> None:
        """Apply forward-only migrations to an existing database.

        Adding the `dismissed` column to databases created before per-detection
        review existed. Safe to run every startup — it checks before altering.
        """
        columns = {row[1] for row in conn.execute("PRAGMA table_info(detections)")}
        if "dismissed" not in columns:
            conn.execute(
                "ALTER TABLE detections ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0"
            )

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
                  AND dismissed = 0          -- owner-corrected rows never count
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

    def recent(self, *, limit: int = 50, window_hours: int | None = 24) -> list[RecordedDetection]:
        """Return recent detections (newest first) for review.

        Includes both counted and dismissed rows so the owner can see what has
        been corrected and undo it. `window_hours` bounds how far back to look
        (None = no bound); `limit` caps the count.
        """
        clauses = []
        params: list[object] = []
        if window_hours is not None:
            clauses.append("detected_at_utc >= ?")
            params.append((datetime.now(UTC) - timedelta(hours=window_hours)).isoformat())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with self._connect() as conn, closing(conn.cursor()) as cur:
            cur.execute(
                f"""
                SELECT id, scientific_name, common_name, confidence,
                       detected_at_utc, dismissed
                FROM detections
                {where}
                ORDER BY detected_at_utc DESC
                LIMIT ?
                """,
                params,
            )
            return [
                RecordedDetection(
                    id=int(row[0]),
                    detection=Detection(
                        species=Species(scientific_name=row[1], common_name=row[2]),
                        confidence=float(row[3]),
                        detected_at=datetime.fromisoformat(row[4]),
                    ),
                    dismissed=bool(row[5]),
                )
                for row in cur.fetchall()
            ]

    def set_dismissed(self, detection_id: int, *, dismissed: bool) -> bool:
        """Mark a detection wrong (dismissed=True) or restore it. Returns success.

        Dismissing is the owner's "no, that wasn't that bird" — the row stays
        for the record but never reaches the poster again.
        """
        with self._connect() as conn, closing(conn.cursor()) as cur:
            cur.execute(
                "UPDATE detections SET dismissed = ? WHERE id = ?",
                (1 if dismissed else 0, detection_id),
            )
            return cur.rowcount > 0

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
