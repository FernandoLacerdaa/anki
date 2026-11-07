def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_checks_actual_db_connectivity(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_dashboard_page_served(client):
    """The progress page reads per-subject data only. It used to draw one graph of every concept
    across every subject (/dashboard/graph), which those endpoints no longer exist to serve."""
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/study-spaces" in response.text
    assert "/progress" in response.text
    assert "/achievements" in response.text
    assert "dashboard/graph" not in response.text
    # Revalidated on every load: a stale cached copy once hid a fix to this page.
    assert response.headers["cache-control"] == "no-cache"


def test_the_global_concept_graph_is_gone(client):
    """No endpoint may return every concept across every subject as one graph (NEW_STRUCTURE §22)."""
    assert client.get("/api/v1/dashboard/graph").status_code == 404
    assert client.get("/api/v1/dashboard/summary").status_code == 404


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


def test_list_documents_returns_all_uploaded_documents(client):
    client.post("/api/v1/documents", files={"file": ("first.pdf", b"%PDF-1.4 a", "application/pdf")})
    client.post("/api/v1/documents", files={"file": ("second.pdf", b"%PDF-1.4 b", "application/pdf")})

    response = client.get("/api/v1/documents")
    assert response.status_code == 200
    filenames = {d["filename"] for d in response.json()}
    assert filenames == {"first.pdf", "second.pdf"}


def test_list_documents_ordering_is_deterministic_across_repeated_calls(client):
    """Two uploads can land in the same wall-clock second (SQLite's DateTime resolution) —
    "newest first" can't be guaranteed to reflect true upload order in that case on any backend,
    but the endpoint's own ordering must still be stable/repeatable, not vary call to call."""
    client.post("/api/v1/documents", files={"file": ("first.pdf", b"%PDF-1.4 a", "application/pdf")})
    client.post("/api/v1/documents", files={"file": ("second.pdf", b"%PDF-1.4 b", "application/pdf")})

    first_call = [d["id"] for d in client.get("/api/v1/documents").json()]
    second_call = [d["id"] for d in client.get("/api/v1/documents").json()]
    assert first_call == second_call


def test_same_filename_uploaded_twice_keeps_both_blobs(client):
    """Re-uploading a file whose name was already used must not clobber the first upload.

    The storage key used to be `documents/{user_id}/{filename}`, which is not unique in a
    single-user app: the second upload overwrote the first one's object, leaving two Document
    rows pointing at one blob. Deleting either Study Space then purged the other's file too,
    because deletion removes the object by storage_key.
    """
    first = client.post("/api/v1/documents", files={"file": ("lecture.pdf", b"%PDF-1.4 first", "application/pdf")})
    second = client.post("/api/v1/documents", files={"file": ("lecture.pdf", b"%PDF-1.4 second", "application/pdf")})

    assert first.json()["id"] != second.json()["id"]
    assert len(client.fake_storage.objects) == 2
    assert sorted(client.fake_storage.objects.values()) == [b"%PDF-1.4 first", b"%PDF-1.4 second"]


def test_storage_key_is_scoped_by_document_id(client):
    response = client.post("/api/v1/documents", files={"file": ("lecture.pdf", b"%PDF-1.4 x", "application/pdf")})

    document_id = response.json()["id"]
    stored_key = next(iter(client.fake_storage.objects))
    assert document_id in stored_key
    assert stored_key.endswith("/lecture.pdf")


def test_upload_filename_cannot_escape_its_storage_prefix(client):
    """A filename is client-supplied, so a traversal-shaped one must not steer the key."""
    response = client.post(
        "/api/v1/documents",
        files={"file": ("../../etc/passwd", b"%PDF-1.4 x", "application/pdf")},
    )

    document_id = response.json()["id"]
    stored_key = next(iter(client.fake_storage.objects))
    assert stored_key.startswith("documents/")
    assert stored_key.endswith(f"/{document_id}/passwd")
    assert ".." not in stored_key
    assert response.json()["filename"] == "passwd"


def test_upload_page_served(client):
    response = client.get("/upload")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/api/v1/documents" in response.text


def test_database_lock_returns_retryable_json_not_a_plain_text_500(client, monkeypatch):
    """A busy database must not surface as an unparseable 500.

    SQLite serialises writes, so a long background write (ingestion) can push a concurrent
    upload past the busy timeout. That used to escape as Starlette's plain-text "Internal Server
    Error", and a browser client calling response.json() on it reported a JSON syntax error —
    "The string did not match the expected pattern" — instead of the real cause.
    """
    from sqlalchemy.exc import OperationalError

    def locked(*_args, **_kwargs):
        raise OperationalError("INSERT INTO documents", {}, Exception("database is locked"))

    # The first write an upload makes is counting it against the limit.
    monkeypatch.setattr("app.accounts.limits.charge", locked)

    response = client.post(
        "/api/v1/documents",
        files={"file": ("busy.pdf", b"%PDF-1.4 x", "application/pdf")},
    )

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["Retry-After"] == "5"
    assert "busy" in response.json()["detail"].lower()


def test_unexpected_errors_are_json_too(client, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    def boom(*_args, **_kwargs):
        raise RuntimeError("something internal")

    monkeypatch.setattr("app.accounts.limits.charge", boom)

    # raise_server_exceptions=False makes TestClient return the handler's response instead of
    # re-raising, which is what a real HTTP client (and the upload page) actually receives.
    # The `client` fixture has already installed the dependency overrides on this same app.
    with TestClient(app, raise_server_exceptions=False) as raw_client:
        response = raw_client.post(
            "/api/v1/documents",
            files={"file": ("boom.pdf", b"%PDF-1.4 x", "application/pdf")},
        )

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["detail"] == "Internal server error."
    # The raw exception text must not reach an unauthenticated client.
    assert "something internal" not in response.text
