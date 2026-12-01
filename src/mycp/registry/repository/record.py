from typing import Protocol

from ..domain import RecordCreate, RecordQuery, RecordRead, RecordUpdate
from .base import Creator, Deleter, Reader, Searcher, Updater


class RecordRepository(
    Reader[RecordRead, str],
    Searcher[RecordRead, RecordQuery],
    Creator[RecordRead, RecordCreate],
    Updater[RecordRead, RecordUpdate, str],
    Deleter[str],
    Protocol,
):
    """Persistence contract for records, with owner-scoped mutations/reads."""

    pass
