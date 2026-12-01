from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Iterator

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True, slots=True)
class Op:
    """Metadata mapping a query field to a supported comparison."""

    column: str | None = None


class Eq(Op):
    """Require a stored column to equal the supplied value."""


class Contains(Op):
    """Substring match against a text/serialized JSON column."""


class Gt(Op):
    """Require a stored column to be greater than the supplied value."""


class Lt(Op):
    """Require a stored column to be less than the supplied value."""


class In(Op):
    """Require a stored column to match one of the supplied values."""


class Query(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


def criteria(query: Query) -> Iterator[tuple[str, Op, Any]]:
    """Yield only explicitly set, operator-annotated query filters."""
    for field_name, field in type(query).model_fields.items():
        if field_name in {"limit", "offset"}:
            continue
        value = getattr(query, field_name)
        if value is None:
            continue
        operator = next((item for item in field.metadata if isinstance(item, Op)), None)
        if operator is not None:
            yield operator.column or field_name, operator, value
