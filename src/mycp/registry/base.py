"""Public storage contracts and shared database configuration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol

from .scheme import RecordInput, RecordQuery, RecordReturn


@dataclass(frozen=True, kw_only=True)
class DBConfig(ABC):
    timeout: float = 10.0

    @abstractmethod
    def connection_summary(self) -> str:
        """Return a safe, human-readable description of the database target."""
        raise NotImplementedError


class RecordStore(Protocol):
    def append(self, obj: RecordInput) -> RecordReturn:
        """Add a record and return its persisted representation."""
        ...

    def query(self, query: RecordQuery) -> list[RecordReturn]:
        """Return newest-first records matching a collection and owner."""
        ...

    def close(self) -> None:
        """Release resources; repeated calls should be safe."""
        ...
