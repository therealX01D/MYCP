"""SQLite configuration for the registry database."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .base import DBConfig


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