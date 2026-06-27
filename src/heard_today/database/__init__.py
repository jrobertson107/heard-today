"""SQLite-backed durable storage for confirmed detections."""

from .store import SqliteDetectionStore

__all__ = ["SqliteDetectionStore"]
