from mycp.handler import current_actions
from mycp.handler.methods import append_record
from mycp.registry import SQLiteConfig, SQLiteDatabase, SQLiteRecordRepository


def test_append_record_action_uses_supplied_repository(tmp_path):
    database = SQLiteDatabase(SQLiteConfig(filepath=tmp_path / "actions.db"))
    repository = SQLiteRecordRepository(database)
    try:
        action = current_actions["append_record"]
        assert action is append_record
        record = action("workouts", {"minutes": 30}, repository)
        assert record.collection == "workouts"
        assert record.user_id == "default"
        assert record.data == {"minutes": 30}
        assert repository.get(record.id, user_id="default") == record
    finally:
        database.close()