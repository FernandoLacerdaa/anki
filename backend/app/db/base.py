from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


# How long a connection waits for SQLite's write lock before giving up. The default is 5s, which
# is both too short under real concurrency and long enough that hitting it feels like a hang.
_SQLITE_BUSY_TIMEOUT_MS = 15_000


def _make_engine():
    settings = get_settings()
    is_sqlite = settings.database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(settings.database_url, connect_args=connect_args)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _configure_sqlite(dbapi_connection, _record):
            """WAL + a real busy timeout, applied per connection.

            SQLite's default rollback journal makes readers and writers block each other: while a
            background job wrote (pool refills, ingestion), the student's read of "teach me next"
            would wait on the lock and fail with "database is locked". WAL lets readers proceed
            against a consistent snapshot while a writer works, which is exactly this app's shape —
            one writer (background generation), many short reads (the watch).

            Postgres, the documented cloud target, has neither problem, so this is scoped to SQLite.
            """
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS}")
            cursor.execute("PRAGMA synchronous=NORMAL")  # safe with WAL; avoids an fsync per commit
            cursor.close()

    return engine


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
