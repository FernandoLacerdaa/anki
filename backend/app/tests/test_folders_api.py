"""Folders: organizing the library without touching the learning architecture.

The single most important test here is `test_a_folder_never_widens_the_learning_boundary`. A
folder is a shelf, and shelving two subjects together must not make the orchestrator treat them as
one — that is exactly the cross-subject mixing NEW_STRUCTURE.MD removed, and a grouping feature is
the most natural place for it to creep back in.
"""

from app.db.models import Concept, Document, User
from app.tests.conftest import make_study_space


def _user(client):
    db = client.SessionLocal()
    user = db.query(User).filter(User.email == "default@local").first()
    if user is None:
        user = User(email="default@local", display_name="Default User")
        db.add(user)
        db.commit()
        db.refresh(user)
    user_id = user.id
    db.close()
    return user_id


def _space(client, title):
    db = client.SessionLocal()
    space = make_study_space(db, _user(client), title=title)
    space_id = space.id
    db.close()
    return space_id


def test_create_list_and_rename_a_folder(client):
    created = client.post("/api/v1/folders", json={"name": "Semester 1"})
    assert created.status_code == 201
    folder = created.json()
    assert folder["name"] == "Semester 1"
    assert folder["study_space_count"] == 0

    listed = client.get("/api/v1/folders").json()
    assert [f["name"] for f in listed] == ["Semester 1"]

    renamed = client.patch(f"/api/v1/folders/{folder['id']}", json={"name": "Semester 2"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Semester 2"


def test_a_folder_needs_a_real_name(client):
    assert client.post("/api/v1/folders", json={"name": "   "}).status_code == 422
    assert client.post("/api/v1/folders", json={"name": ""}).status_code == 422


def test_moving_a_space_in_and_out_of_a_folder(client):
    folder_id = client.post("/api/v1/folders", json={"name": "Statistics"}).json()["id"]
    space_id = _space(client, "Probability")

    moved = client.put(f"/api/v1/study-spaces/{space_id}/folder", json={"folder_id": folder_id})
    assert moved.status_code == 200
    assert moved.json()["folder_id"] == folder_id
    assert client.get("/api/v1/folders").json()[0]["study_space_count"] == 1

    unfiled = client.put(f"/api/v1/study-spaces/{space_id}/folder", json={"folder_id": None})
    assert unfiled.status_code == 200
    assert unfiled.json()["folder_id"] is None
    assert client.get("/api/v1/folders").json()[0]["study_space_count"] == 0


def test_moving_to_an_unknown_folder_is_rejected(client):
    space_id = _space(client, "Probability")
    assert client.put(f"/api/v1/study-spaces/{space_id}/folder", json={"folder_id": "nope"}).status_code == 404


def test_deleting_a_folder_keeps_its_study_spaces(client):
    """Destructive-by-association is a trap: tidying shelves must never destroy a term's work."""
    folder_id = client.post("/api/v1/folders", json={"name": "Semester 1"}).json()["id"]
    space_id = _space(client, "Probability")
    client.put(f"/api/v1/study-spaces/{space_id}/folder", json={"folder_id": folder_id})

    assert client.delete(f"/api/v1/folders/{folder_id}").status_code == 204
    assert client.get("/api/v1/folders").json() == []

    # The space survives, simply unfiled.
    cards = client.get("/api/v1/study-spaces").json()
    assert [c["id"] for c in cards] == [space_id]
    assert cards[0]["folder_id"] is None


def test_a_folder_never_widens_the_learning_boundary(client):
    """Two subjects on one shelf are still two subjects.

    If a folder ever reached the orchestrator, shelving Probability next to Linear Algebra would
    start teaching one inside the other. The Study Space is the learning boundary; a folder is a
    label on the library view.
    """
    folder_id = client.post("/api/v1/folders", json={"name": "Maths"}).json()["id"]
    user_id = _user(client)

    db = client.SessionLocal()
    probability = make_study_space(db, user_id, title="Probability")
    algebra = make_study_space(db, user_id, title="Linear Algebra")
    db.add(Concept(user_id=user_id, document_id=probability.id, name="Random Variables"))
    db.add(Concept(user_id=user_id, document_id=algebra.id, name="Eigenvectors"))
    db.commit()
    probability_id, algebra_id = probability.id, algebra.id
    db.close()

    # Put BOTH on the same shelf.
    client.put(f"/api/v1/study-spaces/{probability_id}/folder", json={"folder_id": folder_id})
    client.put(f"/api/v1/study-spaces/{algebra_id}/folder", json={"folder_id": folder_id})

    probability_path = client.get(f"/api/v1/study-spaces/{probability_id}/learning-path").json()
    algebra_path = client.get(f"/api/v1/study-spaces/{algebra_id}/learning-path").json()

    assert [b["candidate"]["concept_name"] for b in probability_path] == ["Random Variables"]
    assert [b["candidate"]["concept_name"] for b in algebra_path] == ["Eigenvectors"]


def test_no_pipeline_module_reads_the_folder_table(client):
    """Enforced structurally, not by reviewer memory: the learning pipeline must not import or
    query folders. If this fails, folders have become a learning concept."""
    import pathlib

    pipeline = pathlib.Path(__file__).resolve().parents[1] / "pipeline"
    offenders = [
        str(path.relative_to(pipeline))
        for path in pipeline.rglob("*.py")
        if "folder" in path.read_text().lower()
    ]
    assert offenders == [], f"the learning pipeline references folders: {offenders}"


def test_uploading_into_a_folder_files_it_there_in_one_request(client):
    """Adding a document from inside a folder must land it in that folder atomically — never as
    upload-then-move, which leaves a window where it shows up unfiled."""
    folder_id = client.post("/api/v1/folders", json={"name": "Statistics"}).json()["id"]

    response = client.post(
        "/api/v1/documents",
        files={"file": ("lecture.pdf", b"%PDF-1.4 x", "application/pdf")},
        data={"folder_id": folder_id},
    )
    assert response.status_code == 201

    cards = client.get("/api/v1/study-spaces").json()
    assert [c["folder_id"] for c in cards] == [folder_id]
    assert client.get("/api/v1/folders").json()[0]["study_space_count"] == 1


def test_uploading_without_a_folder_leaves_it_unfiled(client):
    client.post("/api/v1/documents", files={"file": ("lecture.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert client.get("/api/v1/study-spaces").json()[0]["folder_id"] is None


def test_uploading_into_an_unknown_folder_writes_nothing(client):
    """The folder is checked before storage is touched, so a bad id costs no blob and no row."""
    response = client.post(
        "/api/v1/documents",
        files={"file": ("lecture.pdf", b"%PDF-1.4 x", "application/pdf")},
        data={"folder_id": "does-not-exist"},
    )
    assert response.status_code == 404
    assert client.fake_storage.objects == {}
    assert client.get("/api/v1/documents").json() == []
