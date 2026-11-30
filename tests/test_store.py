from mycp.registry import (
    RecordCreate,
    RecordQuery,
    SQLiteConfig,
    SQLiteDatabase,
    SQLiteRecordRepository,
)


def _repository(tmp_path, name="t.db"):
    database = SQLiteDatabase(SQLiteConfig(filepath=tmp_path / name))
    return database, SQLiteRecordRepository(database)


def test_append_and_query(tmp_path):
    database, repository = _repository(tmp_path)
    try:
        repository.add(
            RecordCreate(collection="notes", user_id="default", data={"text": "I prefer dark mode"})
        )
        repository.add(
            RecordCreate(collection="notes", user_id="default", data={"text": "My cat is called Miso"})
        )

        all_notes = repository.search(RecordQuery(collection="notes", user_id="default"))
        assert [r.data["text"] for r in all_notes] == ["My cat is called Miso", "I prefer dark mode"]

        hits = repository.search(RecordQuery(collection="notes", user_id="default", text="dark"))
        assert len(hits) == 1 and "dark mode" in hits[0].data["text"]
    finally:
        database.close()


def test_users_and_collections_are_isolated(tmp_path):
    database, repository = _repository(tmp_path)
    try:
        record = repository.add(
            RecordCreate(collection="notes", user_id="alice", data={"text": "secret"})
        )
        assert record.user_id == "alice"
        assert repository.search(RecordQuery(collection="notes", user_id="alice")) == [record]
        assert repository.search(RecordQuery(collection="notes", user_id="bob")) == []
        assert repository.search(RecordQuery(collection="other", user_id="alice")) == []
    finally:
        database.close()


def test_like_wildcards_are_escaped(tmp_path):
    database, repository = _repository(tmp_path)
    try:
        repository.add(
            RecordCreate(collection="notes", user_id="default", data={"text": "100% done"})
        )
        repository.add(
            RecordCreate(collection="notes", user_id="default", data={"text": "nothing here"})
        )
        hits = repository.search(RecordQuery(collection="notes", user_id="default", text="%"))
        assert len(hits) == 1
    finally:
        database.close()


def test_concurrent_appends_from_many_threads(tmp_path):
    import threading

    database, repository = _repository(tmp_path)
    errors = []

    def worker(n):
        try:
            for i in range(25):
                repository.add(
                    RecordCreate(
                        collection="notes",
                        user_id="default",
                        data={"text": f"thread {n} note {i}"},
                    )
                )
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    try:
        assert errors == []
        records = repository.search(
            RecordQuery(collection="notes", user_id="default", limit=200)
        )
        assert len(records) == 200
        assert len({r.id for r in records}) == 200
    finally:
        database.close()


def test_data_survives_close_and_reopen(tmp_path):
    path = tmp_path / "t.db"
    database = SQLiteDatabase(SQLiteConfig(filepath=path))
    repository = SQLiteRecordRepository(database)
    repository.add(RecordCreate(collection="notes", user_id="default", data={"text": "persisted"}))
    database.close()
    database.close()  # idempotent

    reopened_database = SQLiteDatabase(SQLiteConfig(filepath=path))
    try:
        reopened = SQLiteRecordRepository(reopened_database)
        rows = reopened.search(RecordQuery(collection="notes", user_id="default"))
        assert rows[0].data["text"] == "persisted"
    finally:
        reopened_database.close()