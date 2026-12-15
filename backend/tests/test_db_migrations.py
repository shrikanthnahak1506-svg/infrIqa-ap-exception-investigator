from datetime import UTC, datetime

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DatabaseError, IntegrityError

from app.db.database import Database, downgrade_database, upgrade_database

EXPECTED_TABLES = {"triplets", "exception_tickets", "telemetry_logs", "audit_log", "vendors"}


def test_migration_upgrade_and_downgrade(tmp_path):
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    upgrade_database(url)
    database = Database(url)
    try:
        assert EXPECTED_TABLES <= set(inspect(database.engine).get_table_names())
        triplet_indexes = inspect(database.engine).get_indexes("triplets")
        assert {"invoice_id"} <= {index["column_names"][0] for index in triplet_indexes}
    finally:
        database.dispose()

    downgrade_database(url)
    database = Database(url)
    try:
        assert not (EXPECTED_TABLES & set(inspect(database.engine).get_table_names()))
    finally:
        database.dispose()


def test_audit_log_rejects_update_and_delete(tmp_path):
    database = Database(f"sqlite:///{tmp_path / 'audit.db'}")
    database.migrate()
    with database.engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO audit_log
                    (audit_id, ticket_id, triplet_id, actor, action, before_state, after_state, note, created_at)
                VALUES
                    (:audit_id, NULL, NULL, :actor, :action, NULL, NULL, NULL, :created_at)
                """
            ),
            {
                "audit_id": "AUD-test",
                "actor": "test",
                "action": "TEST",
                "created_at": datetime.now(UTC).isoformat(),
            },
        )

    with pytest.raises((IntegrityError, DatabaseError), match="immutable"):
        with database.engine.begin() as connection:
            connection.execute(text("UPDATE audit_log SET action = 'CHANGED' WHERE audit_id = 'AUD-test'"))
    with pytest.raises((IntegrityError, DatabaseError), match="immutable"):
        with database.engine.begin() as connection:
            connection.execute(text("DELETE FROM audit_log WHERE audit_id = 'AUD-test'"))
    database.dispose()
