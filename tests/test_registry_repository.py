from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Annotated

from pydantic import Field

from mycp.registry.database import SQLiteDatabase
from mycp.registry.domain import RecordCreate, RecordQuery, RecordUpdate
from mycp.registry.domain.query import In
from mycp.registry.repository.sqlite import SQLiteRecordRepository
from mycp.registry.sqlite import SQLiteConfig


def make_repository(tmp_path):
    database = SQLiteDatabase(SQLiteConfig(filepath=tmp_path / "registry.db"))
    return database, SQLiteRecordRepository(database)


def test_repository_scopes_crud_by_user(tmp_path):
    database, repository = make_repository(tmp_path)
    try:
        created = repository.add(
            RecordCreate(user_id="alice", collection="notes", data={"text": "private"})
        )

        assert repository.get(created.id, user_id="alice") == created
        assert repository.get(created.id, user_id="bob") is None
        assert repository.update(
            created.id, RecordUpdate(data={"text": "updated"}), user_id="bob"
        ) is None
        assert repository.delete(created.id, user_id="bob") is False
        assert repository.get(created.id, user_id="alice") == created

        updated = repository.update(
            created.id, RecordUpdate(data={"text": "updated"}), user_id="alice"
        )
        assert updated is not None
        assert updated.data == {"text": "updated"}
        assert repository.delete(created.id, user_id="alice") is True
        assert repository.get(created.id, user_id="alice") is None
    finally:
        database.close()


def test_search_filters_escapes_like_and_paginates(tmp_path):
    database, repository = make_repository(tmp_path)
    try:
        records = [
            repository.add(RecordCreate(user_id="alice", collection="notes", data={"text": text}))
            for text in ("100% done", "1000 done", "under_score", "other")
        ]
        repository.add(RecordCreate(user_id="bob", collection="notes", data={"text": "100% done"}))

        percent = repository.search(
            RecordQuery(user_id="alice", collection="notes", text="%", limit=10)
        )
        assert [record.id for record in percent] == [records[0].id]

        page = repository.search(
            RecordQuery(user_id="alice", collection="notes", limit=2, offset=1)
        )
        assert [record.id for record in page] == [records[2].id, records[1].id]
    finally:
        database.close()


def test_empty_in_filter_returns_no_rows(tmp_path):
    class EmptyIdQuery(RecordQuery):
        ids: Annotated[list[str], In("id")] = Field(default_factory=list)

    database, repository = make_repository(tmp_path)
    try:
        repository.add(RecordCreate(user_id="alice", collection="notes", data={"text": "x"}))
        rows = repository.search(EmptyIdQuery(user_id="alice", collection="notes", ids=[]))
        assert rows == []
    finally:
        database.close()


def test_existing_integer_id_database_is_migrated_without_losing_records(tmp_path):
    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            collection TEXT NOT NULL,
            data TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_records_user_collection
            ON records (user_id, collection, id DESC);
        INSERT INTO records (user_id, collection, data, created_at)
            VALUES ('alice', 'notes', '{"text":"kept"}', '2026-01-01T00:00:00+00:00');
        """
    )
    connection.close()

    database = SQLiteDatabase(SQLiteConfig(filepath=path))
    repository = SQLiteRecordRepository(database)
    try:
        rows = repository.search(RecordQuery(user_id="alice", collection="notes"))
        assert len(rows) == 1
        assert rows[0].id == "1"
        assert rows[0].data == {"text": "kept"}
        assert rows[0].created_at == datetime(2026, 1, 1, tzinfo=timezone.utc)
    finally:
        database.close()


def test_database_transactions_rollback_on_error(tmp_path):
    database = SQLiteDatabase(SQLiteConfig(filepath=tmp_path / "registry.db"))
    try:
        try:
            with database.transaction() as connection:
                connection.execute(
                    "INSERT INTO records (id, user_id, collection, data, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    ("rolled-back", "alice", "notes", json.dumps({}), "2026-01-01T00:00:00+00:00"),
                )
                raise RuntimeError("abort")
        except RuntimeError:
            pass

        repository = SQLiteRecordRepository(database)
        assert repository.get("rolled-back", user_id="alice") is None
    finally:
        database.close()
