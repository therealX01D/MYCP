"""Storage contracts and shared database configuration.

Everything else in MYCP depends on these protocols, never on SQLite directly,
so the hosted edition can swap in Postgres without touching the server or builder.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class DBConfig(ABC):
    """Abstract base config shared by all databases."""

    timeout: float = 10.0

    @abstractmethod
    def connection_summary(self) -> str:
        """Return a safe, human-readable description of the database target."""
        raise NotImplementedError