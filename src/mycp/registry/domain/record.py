from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .query import Contains, Eq, Query


class DomainModel(BaseModel):
    """Shared immutable domain-model behavior."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class RecordRead(DomainModel):
    id: str
    collection: str
    user_id: str
    data: dict[str, Any]
    created_at: datetime


class RecordCreate(DomainModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    collection: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    data: dict[str, Any]


class RecordUpdate(DomainModel):
    data: dict[str, Any] | None = None

    @model_validator(mode="after")
    def data_must_be_an_object_when_provided(self) -> RecordUpdate:
        if "data" in self.model_fields_set and self.data is None:
            raise ValueError("record data must be a JSON object")
        return self


class RecordQuery(Query):
    id: Annotated[str | None, Eq()] = None
    collection: Annotated[str, Eq()]
    user_id: Annotated[str, Eq()]
    text: Annotated[str | None, Contains("data")] = None
