"""Thread-safe SQLite connection lifecycle, transactions, and schema migration."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .base import DBConfig

SCHEMA_VERSION = 1

_CREATE_RECORDS = """
CREATE TABLE records (
    sequence   INTEGER PRIMARY KEY AUTOINCREMENT,
    id         TEXT NOT NULL UNIQUE,
    user_id    TEXT NOT NULL,
    collection TEXT NOT NULL,
    data       TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""

_CREATE_RECORDS_INDEX = """
CREATE INDEX IF NOT EXISTS idx_records_owner_collection_sequence
    ON records (user_id, collection, sequence DESC)
"""


class SQLiteDatabase:
    """Own one SQLite connection and serialize its use across server threads."""

    def __init__(self, config: DBConfig) -> None:
        self.path = str(getattr(config, "filepath"))
        if config.timeout <= 0:
            raise ValueError("database timeout must be positive")
        if self.path != ":memory:" and not self.path.startswith("file:"):
            Path(self.path).expanduser().parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._local = threading.local()
        self._closed = False
        self._connection = sqlite3.connect(
            self.path,
            timeout=config.timeout,
            check_same_thread=False,
            isolation_level=None,
        )
        self._connection.row_factory = sqlite3.Row
        try:
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._connection.execute(f"PRAGMA busy_timeout = {int(config.timeout * 1000)}")
            if self.path != ":memory:":
                self._connection.execute("PRAGMA journal_mode = WAL")
                self._connection.execute("PRAGMA synchronous = NORMAL")
            self._migrate()
        except BaseException:
            self._connection.close()
            self._closed = True
            raise

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Provide serialized access for a short, non-transactional operation."""
        with self._lock:
            self._ensure_open()
            yield self._connection

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run an atomic write transaction; nested calls use savepoints."""
        with self._lock:
            self._ensure_open()
            depth = getattr(self._local, "transaction_depth", 0)
            savepoint = f"mycp_sp_{depth}"
            if depth == 0:
                self._connection.execute("BEGIN IMMEDIATE")
            else:
                self._connection.execute(f"SAVEPOINT {savepoint}")
            self._local.transaction_depth = depth + 1
            try:
                yield self._connection
            except BaseException:
                if depth == 0:
                    self._connection.rollback()
                else:
                    self._connection.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                    self._connection.execute(f"RELEASE SAVEPOINT {savepoint}")
                raise
            else:
                try:
                    if depth == 0:
                        self._connection.commit()
                    else:
                        self._connection.execute(f"RELEASE SAVEPOINT {savepoint}")
                except BaseException:
                    if depth == 0:
                        self._connection.rollback()
                    else:
                        self._connection.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                        self._connection.execute(f"RELEASE SAVEPOINT {savepoint}")
                    raise
            finally:
                self._local.transaction_depth = depth

    def close(self) -> None:
        """Checkpoint and close the connection. Safe to call repeatedly."""
        with self._lock:
            if self._closed:
                return
            if getattr(self._local, "transaction_depth", 0):
                raise RuntimeError("cannot close the database inside a transaction")
            try:
                if self.path != ":memory:":
                    self._connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                self._connection.close()
                self._closed = True

    def __enter__(self) -> SQLiteDatabase:
        self._ensure_open()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("database is closed")

    def _migrate(self) -> None:
        with self._lock:
            current_version = int(self._connection.execute("PRAGMA user_version").fetchone()[0])
            if current_version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema version {current_version} is newer than supported "
                    f"version {SCHEMA_VERSION}"
                )
            if current_version == SCHEMA_VERSION:
                return
            with self.transaction() as connection:
                self._migrate_to_v1(connection)
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @staticmethod
    def _migrate_to_v1(connection: sqlite3.Connection) -> None:
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'records'"
        ).fetchone()
        if table is None:
            connection.execute(_CREATE_RECORDS)
        else:
            columns = {
                row["name"]: row
                for row in connection.execute("PRAGMA table_info(records)").fetchall()
            }
            required = {"id", "user_id", "collection", "data", "created_at"}
            if not required.issubset(columns):
                raise RuntimeError("existing records table has an unsupported schema")
            if "sequence" not in columns:
                connection.execute("ALTER TABLE records RENAME TO records_legacy_v0")
                connection.execute(_CREATE_RECORDS)
                connection.execute(
                    "INSERT INTO records (id, user_id, collection, data, created_at) "
                    "SELECT CAST(id AS TEXT), user_id, collection, data, created_at "
                    "FROM records_legacy_v0 ORDER BY id"
                )
                connection.execute("DROP TABLE records_legacy_v0")
        connection.execute(_CREATE_RECORDS_INDEX)
