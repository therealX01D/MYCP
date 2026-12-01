"""SQLite repository mapping record-domain operations to parameterized SQL."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Sequence

from ..database import SQLiteDatabase
from ..domain import Contains, Eq, Gt, In, Lt, RecordCreate, RecordQuery, RecordRead, RecordUpdate
from ..domain.query import Op, criteria

_RECORD_COLUMNS = frozenset({"id", "user_id", "collection", "data", "created_at"})
_SELECT_COLUMNS = "id, user_id, collection, data, created_at"


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _encode_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _bind(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return _encode_json(value)
    return value


def _to_record(row: sqlite3.Row) -> RecordRead:
    return RecordRead(
        id=str(row["id"]),
        user_id=row["user_id"],
        collection=row["collection"],
        data=json.loads(row["data"]),
        created_at=row["created_at"],
    )


class SQLiteRecordRepository:
    """Owner-scoped synchronous CRUD/search repository for registry records."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    def get(self, id: str, *, user_id: str) -> RecordRead | None:
        with self._database.connection() as connection:
            row = connection.execute(
                f"SELECT {_SELECT_COLUMNS} FROM records WHERE id = ? AND user_id = ?",
                (id, user_id),
            ).fetchone()
        return _to_record(row) if row is not None else None

    def search(self, query: RecordQuery) -> list[RecordRead]:
        clauses: list[str] = []
        parameters: list[Any] = []
        for column, operator, value in criteria(query):
            if column not in _RECORD_COLUMNS:
                raise ValueError(f"unsupported record query column: {column}")
            sql_column = f'"{column}"'
            expression, values = self._criterion(sql_column, operator, value)
            clauses.append(expression)
            parameters.extend(values)

        where = " AND ".join(clauses)
        sql = (
            f"SELECT {_SELECT_COLUMNS} FROM records WHERE {where} "
            "ORDER BY sequence DESC LIMIT ? OFFSET ?"
        )
        parameters.extend((query.limit, query.offset))
        with self._database.connection() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [_to_record(row) for row in rows]

    def add(self, data: RecordCreate) -> RecordRead:
        created_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with self._database.transaction() as connection:
            connection.execute(
                "INSERT INTO records (id, user_id, collection, data, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (data.id, data.user_id, data.collection, _encode_json(data.data), created_at),
            )
            row = connection.execute(
                f"SELECT {_SELECT_COLUMNS} FROM records WHERE id = ? AND user_id = ?",
                (data.id, data.user_id),
            ).fetchone()
        if row is None:  # Defensive: the insert and read share one transaction.
            raise RuntimeError("inserted record could not be read back")
        return _to_record(row)

    def update(self, id: str, patch: RecordUpdate, *, user_id: str) -> RecordRead | None:
        changes = patch.model_dump(exclude_unset=True)
        if not changes:
            return self.get(id, user_id=user_id)
        if "data" in changes:
            if changes["data"] is None:
                raise ValueError("record data cannot be null")
            changes["data"] = _encode_json(changes["data"])

        # Keep SQL identifiers constrained to fields intentionally writable here.
        writable = {"data"}
        if not changes.keys() <= writable:
            raise ValueError("record update contains unsupported fields")
        assignments = ", ".join(f'"{column}" = ?' for column in changes)
        with self._database.transaction() as connection:
            cursor = connection.execute(
                f"UPDATE records SET {assignments} WHERE id = ? AND user_id = ?",
                (*changes.values(), id, user_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                f"SELECT {_SELECT_COLUMNS} FROM records WHERE id = ? AND user_id = ?",
                (id, user_id),
            ).fetchone()
        return _to_record(row) if row is not None else None

    def delete(self, id: str, *, user_id: str) -> bool:
        with self._database.transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM records WHERE id = ? AND user_id = ?", (id, user_id)
            )
        return cursor.rowcount > 0

    @staticmethod
    def _criterion(column: str, operator: Op, value: Any) -> tuple[str, list[Any]]:
        if isinstance(operator, Eq):
            return f"{column} = ?", [_bind(value)]
        if isinstance(operator, Contains):
            if not isinstance(value, str):
                raise TypeError("contains filters require a string")
            return (
                f"CAST({column} AS TEXT) LIKE ? ESCAPE '\\'",
                [f"%{_escape_like(value)}%"],
            )
        if isinstance(operator, Gt):
            return f"{column} > ?", [_bind(value)]
        if isinstance(operator, Lt):
            return f"{column} < ?", [_bind(value)]
        if isinstance(operator, In):
            if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
                raise TypeError("in filters require a sequence of values")
            if not value:
                return "0 = 1", []
            placeholders = ", ".join("?" for _ in value)
            return f"{column} IN ({placeholders})", [_bind(item) for item in value]
        raise TypeError(f"unsupported query operator: {type(operator).__name__}")
