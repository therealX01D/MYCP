from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class RecordBase:
    collection: str
    user_id: str


@dataclass(frozen=True, slots=True)
class RecordInput(RecordBase):
    data: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RecordReturn:
    id: str
    collection: str
    user_id: str
    data: dict[str, Any]
    created_at: str


@dataclass(frozen=True, slots=True)
class RecordQuery(RecordBase):
    text: str | None = None
    limit: int = 20
