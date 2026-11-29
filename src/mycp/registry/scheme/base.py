from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BaseModel:
    """Base type for immutable registry transfer objects."""


@dataclass(frozen=True, slots=True)
class IdModel(BaseModel):
    id: str
