"""SQLite-backed registry store and compatibility API."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .base import DBConfig, RecordStore
from .database import SQLiteDatabase
from .domain import RecordCreate, RecordQuery as DomainRecordQuery, RecordRead
from .repository.sqlite import SQLiteRecordRepository
from .scheme import RecordInput, RecordQuery, RecordReturn


@dataclass(frozen=True, kw_only=True)
class SQLiteConfig(DBConfig):
    filepath: Path | str

    def __post_init__(self) -> None:
        if self.timeout <= 0:
            raise ValueError("database timeout must be positive")
        if not str(self.filepath):
            raise ValueError("database filepath must not be empty")

    def connection_summary(self) -> str:
        return f"sqlite:///{self.filepath}"


class SQLiteRecordStore(RecordStore):
    """Synchronous store facade retained for the MCP server and existing callers."""

    def __init__(self, config: SQLiteConfig) -> None:
        self.path = str(config.filepath)
        self.database = SQLiteDatabase(config)
        self.repository = SQLiteRecordRepository(self.database)

    def append(self, obj: RecordInput) -> RecordReturn:
        record = self.repository.add(
            RecordCreate(
                collection=obj.collection,
                user_id=obj.user_id,
                data=obj.data,
            )
        )
        return self._to_return(record)

    def query(self, query: RecordQuery) -> list[RecordReturn]:
        domain_query = DomainRecordQuery(
            collection=query.collection,
            user_id=query.user_id,
            text=query.text if query.text else None,
            limit=max(1, min(query.limit, 200)),
        )
        return [self._to_return(record) for record in self.repository.search(domain_query)]

    def close(self) -> None:
        self.database.close()

    def __enter__(self) -> SQLiteRecordStore:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    @staticmethod
    def _to_return(record: RecordRead) -> RecordReturn:
        return RecordReturn(
            id=record.id,
            collection=record.collection,
            user_id=record.user_id,
            data=record.data,
            created_at=record.created_at.isoformat(),
        )
