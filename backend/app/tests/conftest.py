from concurrent.futures import ThreadPoolExecutor
from typing import Any, BinaryIO, Callable

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.accounts import throttle
from app.accounts.deps import get_current_session, get_current_user
from app.config import get_settings
from app.core.embeddings.factory import get_embedding_client
from app.core.llm.factory import get_llm_client
from app.db.base import Base
from app.db.models import AuthSession, User
from app.dependencies import get_db, get_storage_client, get_task_queue
from app.main import app


@pytest.fixture(autouse=True)
def never_call_a_real_provider(monkeypatch):
    """Hard guarantee that the test suite cannot reach a real LLM or embedding API.

    This used to be a convention — each test patched `get_llm_client` in whichever modules it
    knew called it — and a convention is exactly the wrong mechanism here, because it fails
    silently and in the most expensive direction: adding a NEW call site (the opportunities stage
    did precisely this) leaves the old tests passing while quietly issuing real, billed API calls
    against whatever provider the developer's .env happens to name.

    Forcing the provider to `mock` at the settings layer closes that hole for good. It works no
    matter how a module imported the factory, because the factory resolves the provider from
    settings on every call rather than at import time. Individual tests still override
    `get_llm_client` when they need a specific fake response — this is the floor, not a ceiling.
    """
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    # An unusable key: if any code path bypasses the guard and tries a real HTTP call anyway, it
    # must fail loudly and immediately rather than succeed and bill the user.
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-a-real-credential")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-credential")

    # These are @lru_cache'd, so a client built under the developer's real .env would otherwise
    # survive into the tests.
    get_settings.cache_clear()
    get_llm_client.cache_clear()
    get_embedding_client.cache_clear()
    yield
    get_settings.cache_clear()
    get_llm_client.cache_clear()
    get_embedding_client.cache_clear()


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


def get_or_create_default_user(db) -> User:
    """The user every pre-accounts test acts as. Tests seed `default@local` rows directly, so the
    `client` fixture signs requests in as that same user rather than making each test register."""
    user = db.query(User).filter(User.email == "default@local").first()
    if user is None:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def mark_active(db, user: User) -> None:
    """Gives `user` a recently used device — background jobs only run for users seen lately."""
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    db.add(AuthSession(user_id=user.id, token_hash=f"test-{user.id}", device="phone", expires_at=now + timedelta(days=1)))
    db.commit()


def _make_client(tmp_path, monkeypatch, *, signed_in_as_default: bool):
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

    if signed_in_as_default:
        # Resolved through the request's own session, exactly as the real dependency is — so a route
        # that changes the user (the daily goal) saves the change.
        def as_default_user(db=Depends(get_db)):
            return get_or_create_default_user(db)

        def as_default_session(db=Depends(get_db)):
            return AuthSession(id="test-session", user_id=get_or_create_default_user(db).id, device="phone")

        app.dependency_overrides[get_current_user] = as_default_user
        app.dependency_overrides[get_current_session] = as_default_session

    # The ingestion pipeline calls these factories directly (it doesn't run inside a FastAPI
    # request, so app.dependency_overrides above doesn't reach it) — redirect both to the same
    # isolated test DB/storage the request-side overrides use, or pipeline runs would hit the
    # real dev SQLite file and a real (unreachable, in tests) MinIO endpoint.
    monkeypatch.setattr("app.pipeline.ingest.SessionLocal", TestSession)
    monkeypatch.setattr("app.pipeline.ingest.get_storage_client", lambda: fake_storage)
    # Study-space deletion purges on a worker thread too, resolving its own session and storage
    # client the same way — redirect them for the same reason. Account deletion runs the same purge.
    monkeypatch.setattr("app.pipeline.study_space.deletion.SessionLocal", TestSession)
    monkeypatch.setattr("app.pipeline.study_space.deletion.get_storage_client", lambda: fake_storage)
    monkeypatch.setattr("app.accounts.deletion.SessionLocal", TestSession)
    # Sign-in throttles are per process; each test starts with none of the last one's failures.
    throttle.reset_all()

    test_client = TestClient(app)
    test_client.fake_storage = fake_storage
    test_client.SessionLocal = TestSession  # lets tests seed fixture rows directly
    return test_client


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Every request is signed in as `default@local`, the user the pre-accounts tests seed."""
    with _make_client(tmp_path, monkeypatch, signed_in_as_default=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_client(tmp_path, monkeypatch):
    """No sign-in shortcut: requests carry real tokens from the real sign-up and sign-in routes."""
    with _make_client(tmp_path, monkeypatch, signed_in_as_default=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_study_space(db, user_id: str, title: str = "Test Space", **overrides):
    """Create a Study Space (a Document row) to hang concepts off.

    Since NEW_STRUCTURE.MD made the Study Space the learning boundary, a concept that belongs to no
    space is invisible to the orchestrator by construction — `generate_candidates` requires a space
    and filters on `Concept.document_id`. Tests therefore have to build a space explicitly, which
    is the point: the same requirement that stops production code from reasoning across subjects
    stops a test from accidentally asserting on an unscoped concept.
    """
    from app.db.models import Document

    document = Document(
        user_id=user_id,
        filename=overrides.pop("filename", f"{title.lower().replace(' ', '_')}.pdf"),
        storage_key=overrides.pop("storage_key", f"documents/{user_id}/{title}.pdf"),
        content_type="application/pdf",
        status=overrides.pop("status", "processed"),
        title=title,
        **overrides,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document
