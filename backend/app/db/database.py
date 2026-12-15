"""Engine, migration and immutable-audit helpers for the local ledger."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = BACKEND_ROOT / "alembic.ini"
MIGRATIONS_DIR = BACKEND_ROOT / "db" / "migrations"


def make_engine(database_url: str) -> Engine:
    """Create an engine that works with PostgreSQL and deterministic SQLite tests."""
    kwargs: dict = {"future": True, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
    engine = create_engine(database_url, **kwargs)
    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def _is_postgres(connection: Connection) -> bool:
    return connection.dialect.name == "postgresql"


def install_audit_immutability(connection: Connection) -> None:
    """Reject all UPDATE and DELETE attempts against ``audit_log`` at the database layer."""
    if _is_postgres(connection):
        connection.exec_driver_sql(
            """
            CREATE OR REPLACE FUNCTION audit_log_immutable()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'audit_log is immutable';
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_mutation ON audit_log")
        connection.exec_driver_sql(
            """
            CREATE TRIGGER audit_log_no_mutation
            BEFORE UPDATE OR DELETE ON audit_log
            FOR EACH ROW EXECUTE FUNCTION audit_log_immutable();
            """
        )
    else:
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_update")
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_delete")
        connection.exec_driver_sql(
            """
            CREATE TRIGGER audit_log_no_update
            BEFORE UPDATE ON audit_log
            BEGIN
                SELECT RAISE(ABORT, 'audit_log is immutable');
            END;
            """
        )
        connection.exec_driver_sql(
            """
            CREATE TRIGGER audit_log_no_delete
            BEFORE DELETE ON audit_log
            BEGIN
                SELECT RAISE(ABORT, 'audit_log is immutable');
            END;
            """
        )


def drop_audit_immutability(connection: Connection) -> None:
    """Remove immutable-audit triggers before dropping the schema in a migration downgrade."""
    if _is_postgres(connection):
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_mutation ON audit_log")
        connection.exec_driver_sql("DROP FUNCTION IF EXISTS audit_log_immutable()")
    else:
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_update")
        connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_log_no_delete")


def alembic_config(database_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def upgrade_database(database_url: str) -> None:
    """Apply the checked-in Alembic migration chain to a database URL."""
    command.upgrade(alembic_config(database_url), "head")


def downgrade_database(database_url: str) -> None:
    """Drop all application migrations. Used by migration tests and local resets."""
    command.downgrade(alembic_config(database_url), "base")


class Database:
    """Small synchronous database façade used by FastAPI and repository tests."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine = make_engine(database_url)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)

    def migrate(self) -> None:
        upgrade_database(self.database_url)

    def create_schema_for_test(self) -> None:
        """Create the same schema as the migration for isolated unit tests."""
        Base.metadata.create_all(self.engine)
        with self.engine.begin() as connection:
            install_audit_immutability(connection)

    def drop_schema_for_test(self) -> None:
        with self.engine.begin() as connection:
            drop_audit_immutability(connection)
        Base.metadata.drop_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def ping(self) -> bool:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    def dispose(self) -> None:
        self.engine.dispose()
