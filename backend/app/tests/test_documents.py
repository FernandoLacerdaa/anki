from typing import BinaryIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Document
from app.dependencies import get_db, get_storage_client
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


@pytest.fixture()
def client(tmp_path):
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

    with TestClient(app) as test_client:
        test_client.fake_storage = fake_storage
        yield test_client

    app.dependency_overrides.clear()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_upload_document_persists_row_and_storage_object(client):
    response = client.post(
        "/api/v1/documents",
        files={"file": ("sample.pdf", b"%PDF-1.4 fake content", "application/pdf")},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "sample.pdf"
    assert body["status"] == "uploaded"

    assert len(client.fake_storage.objects) == 1
    stored_key, stored_bytes = next(iter(client.fake_storage.objects.items()))
    assert stored_bytes == b"%PDF-1.4 fake content"

    get_response = client.get(f"/api/v1/documents/{body['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == body["id"]
