from concurrent.futures import ThreadPoolExecutor
from typing import Any, BinaryIO, Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.dependencies import get_db, get_storage_client, get_task_queue
from app.main import app


class FakeStorageClient:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key: str, data: BinaryIO, content_type: str | None = None) -> None:
        self.objects[key] = data.read()

    def get(self, key: str) -> bytes:
        return self.objects[key]

    def delete(self, key: str) -> None:
        del self.objects[key]

    def exists(self, key: str) -> bool:
        return key in self.objects


class SynchronousTaskQueue:
    """Runs the job on a real worker thread (like InlineTaskQueue) but blocks until it
    finishes, so test assertions don't need to poll/wait. Running on a genuine separate thread
    matters, not just convenience: the job calls asyncio.run() internally, which raises if
    invoked from a thread that already has an event loop running (as TestClient's does) —
    only a real separate thread avoids that. Exceptions are swallowed after waiting, matching
    InlineTaskQueue's real behavior where a background failure never reaches the caller."""

    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1)

    def enqueue(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        future = self._executor.submit(func, *args, **kwargs)
        try:
            future.result()
        except Exception:
            pass


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)

    fake_storage = FakeStorageClient()

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage_client] = lambda: fake_storage
    app.dependency_overrides[get_task_queue] = lambda: SynchronousTaskQueue()

    # The ingestion pipeline calls these factories directly (it doesn't run inside a FastAPI
    # request, so app.dependency_overrides above doesn't reach it) — redirect both to the same
    # isolated test DB/storage the request-side overrides use, or pipeline runs would hit the
    # real dev SQLite file and a real (unreachable, in tests) MinIO endpoint.
    monkeypatch.setattr("app.pipeline.ingest.SessionLocal", TestSession)
    monkeypatch.setattr("app.pipeline.ingest.get_storage_client", lambda: fake_storage)

    with TestClient(app) as test_client:
        test_client.fake_storage = fake_storage
        test_client.SessionLocal = TestSession  # lets tests seed fixture rows directly
        yield test_client

    app.dependency_overrides.clear()
