from typing import Any

from ..identity import current_user
from ..registry import RecordCreate, RecordRead, RecordRepository


def append_record(
    collection: str, json: dict[str, Any], repository: RecordRepository
) -> RecordRead:
    """Append a record owned by the current user to a collection."""
    return repository.add(
        RecordCreate(collection=collection, user_id=current_user(), data=json)
    )