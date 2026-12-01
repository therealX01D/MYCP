from typing import Protocol, TypeVar

T = TypeVar("T", covariant=True)
CreateT = TypeVar("CreateT", contravariant=True)
UpdateT = TypeVar("UpdateT", contravariant=True)
QueryT = TypeVar("QueryT", contravariant=True)
ID = TypeVar("ID", contravariant=True)


class Reader(Protocol[T, ID]):
    def get(self, id: ID, *, user_id: str) -> T | None: ...


class Searcher(Protocol[T, QueryT]):
    def search(self, query: QueryT) -> list[T]: ...


class Creator(Protocol[T, CreateT]):
    def add(self, data: CreateT) -> T: ...


class Updater(Protocol[T, UpdateT, ID]):
    def update(self, id: ID, patch: UpdateT, *, user_id: str) -> T | None: ...


class Deleter(Protocol[ID]):
    def delete(self, id: ID, *, user_id: str) -> bool: ...
