def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_checks_actual_db_connectivity(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_dashboard_page_served(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/api/v1/dashboard/summary" in response.text
    assert "/api/v1/dashboard/graph" in response.text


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
