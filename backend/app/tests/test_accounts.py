"""Accounts: sign-up and sign-in, one user never reaching another's data, per-user limits, signing a
watch in by a code typed on the phone, and deleting an account."""

from datetime import datetime, timedelta, timezone

import pytest

from app.accounts.claim import claim
from app.accounts.passwords import hash_password, verify_password
from app.config import get_settings
from app.db.models import AuthSession, Concept, ContentItem, Document, NotificationQueueItem, User, WatchPairing
from app.main import app
from app.tests.conftest import make_study_space

PASSWORD = "correct horse battery"


def sign_up(client, email="ada@example.com", password=PASSWORD, device="phone") -> dict:
    response = client.post("/api/v1/auth/signup", json={"email": email, "password": password, "device": device})
    assert response.status_code == 201, response.text
    return response.json()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def user_id(client, email: str) -> str:
    db = client.SessionLocal()
    try:
        return db.query(User).filter(User.email == email).one().id
    finally:
        db.close()


@pytest.fixture()
def limits(monkeypatch):
    """Set limits for one test: `limits(uploads=2)`."""

    def apply(uploads=None, lessons=None, max_mb=None):
        if uploads is not None:
            monkeypatch.setenv("UPLOADS_PER_MONTH", str(uploads))
        if lessons is not None:
            monkeypatch.setenv("LESSONS_PER_DAY", str(lessons))
        if max_mb is not None:
            monkeypatch.setenv("MAX_UPLOAD_MB", str(max_mb))
        get_settings.cache_clear()

    return apply


# --- Passwords ---------------------------------------------------------------------------------


def test_a_password_verifies_against_its_own_hash_only():
    stored = hash_password(PASSWORD)
    assert stored.startswith("scrypt$") and PASSWORD not in stored
    assert verify_password(PASSWORD, stored)
    assert not verify_password("wrong password", stored)
    assert not verify_password(PASSWORD, None)
    assert not verify_password(PASSWORD, "garbage")


def test_the_same_password_hashes_differently_each_time():
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


# --- Sign-up, sign-in, sign-out ------------------------------------------------------------------


def test_sign_up_returns_a_token_that_signs_requests_in(auth_client):
    body = sign_up(auth_client, email="  Ada@Example.COM ")
    assert body["user"]["email"] == "ada@example.com"

    account = auth_client.get("/api/v1/account", headers=bearer(body["token"]))
    assert account.status_code == 200
    assert account.json()["email"] == "ada@example.com"


def test_sign_up_rejects_a_taken_email_a_bad_email_and_a_short_password(auth_client):
    sign_up(auth_client)
    taken = auth_client.post("/api/v1/auth/signup", json={"email": "ADA@example.com", "password": PASSWORD})
    assert taken.status_code == 409
    assert auth_client.post("/api/v1/auth/signup", json={"email": "not-an-email", "password": PASSWORD}).status_code == 422
    short = auth_client.post("/api/v1/auth/signup", json={"email": "bob@example.com", "password": "short"})
    assert short.status_code == 422
    assert "8 characters" in short.json()["detail"]


def test_sign_in_with_the_right_password_works_and_case_does_not_matter(auth_client):
    sign_up(auth_client)
    response = auth_client.post("/api/v1/auth/signin", json={"email": "ADA@example.com", "password": PASSWORD})
    assert response.status_code == 200
    assert auth_client.get("/api/v1/account", headers=bearer(response.json()["token"])).status_code == 200


def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(auth_client):
    sign_up(auth_client)
    wrong = auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": "nope nope"})
    unknown = auth_client.post("/api/v1/auth/signin", json={"email": "who@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_repeated_wrong_passwords_lock_the_email_for_a_while(auth_client):
    sign_up(auth_client)
    for _ in range(10):
        auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": "nope nope"})
    locked = auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD})
    assert locked.status_code == 429


def test_sign_out_kills_only_this_devices_token(auth_client):
    phone = sign_up(auth_client)["token"]
    web = auth_client.post(
        "/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD, "device": "web"}
    ).json()["token"]

    assert auth_client.post("/api/v1/auth/signout", headers=bearer(phone)).status_code == 204
    assert auth_client.get("/api/v1/account", headers=bearer(phone)).status_code == 401
    assert auth_client.get("/api/v1/account", headers=bearer(web)).status_code == 200


def test_an_idle_session_expires(auth_client):
    token = sign_up(auth_client)["token"]
    db = auth_client.SessionLocal()
    db.query(AuthSession).update({AuthSession.expires_at: datetime.now(timezone.utc) - timedelta(minutes=1)})
    db.commit()
    db.close()
    assert auth_client.get("/api/v1/account", headers=bearer(token)).status_code == 401


def test_a_garbage_or_missing_token_is_a_401(auth_client):
    assert auth_client.get("/api/v1/account").status_code == 401
    assert auth_client.get("/api/v1/account", headers=bearer("made-up")).status_code == 401


def test_every_api_route_except_sign_in_and_pairing_requires_a_signed_in_device(auth_client):
    """Swept from the app's own route list (its OpenAPI schema), so a route added later can't
    quietly be public."""
    public = {
        "/api/v1/auth/signup",
        "/api/v1/auth/signin",
        "/api/v1/auth/watch/start",
        "/api/v1/auth/watch/poll",
        "/api/v1/auth/password/forgot",
        "/api/v1/auth/password/reset",
        "/api/v1/auth/delete-account",  # Google Play's web deletion form: email + password, no session
    }
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/v1") or path in public:
            continue
        concrete = path.replace("{", "").replace("}", "")  # any placeholder value will do
        for method in operations:
            response = auth_client.request(method.upper(), concrete, params={"study_space_id": "x"})
            assert response.status_code == 401, f"{method} {path} answered {response.status_code} signed out"
            checked += 1
    assert checked > 30


# --- One user never reaches another's data -------------------------------------------------------


def _seed_space_with_lesson(client, owner_email: str) -> dict:
    db = client.SessionLocal()
    try:
        owner = db.query(User).filter(User.email == owner_email).one()
        space = make_study_space(db, owner.id, title="Private Notes")
        concept = Concept(user_id=owner.id, document_id=space.id, name="Secret Concept", status="active")
        db.add(concept)
        db.commit()
        item = ContentItem(
            concept_id=concept.id,
            document_id=space.id,
            content_type="explanation",
            payload='{"headline": "h", "blocks": []}',
            grounding="inferred",
        )
        db.add(item)
        db.commit()
        notification = NotificationQueueItem(user_id=owner.id, content_item_id=item.id, status="queued")
        db.add(notification)
        db.commit()
        return {"space": space.id, "concept": concept.id, "notification": notification.id}
    finally:
        db.close()


def test_one_user_cannot_see_or_touch_anothers_study_space(auth_client):
    ada = sign_up(auth_client, email="ada@example.com")["token"]
    eve = sign_up(auth_client, email="eve@example.com")["token"]
    ids = _seed_space_with_lesson(auth_client, "ada@example.com")
    space, concept, notification = ids["space"], ids["concept"], ids["notification"]

    assert [s["id"] for s in auth_client.get("/api/v1/study-spaces", headers=bearer(ada)).json()] == [space]
    assert auth_client.get("/api/v1/study-spaces", headers=bearer(eve)).json() == []
    assert auth_client.get("/api/v1/documents", headers=bearer(eve)).json() == []

    as_eve = bearer(eve)
    for method, path in [
        ("GET", f"/api/v1/study-spaces/{space}"),
        ("GET", f"/api/v1/study-spaces/{space}/progress"),
        ("GET", f"/api/v1/study-spaces/{space}/learning-path"),
        ("GET", f"/api/v1/study-spaces/{space}/next-decision"),
        ("POST", f"/api/v1/study-spaces/{space}/next"),
        ("DELETE", f"/api/v1/study-spaces/{space}"),
        ("GET", f"/api/v1/documents/{space}"),
        ("GET", f"/api/v1/documents/{space}/concepts"),
        ("GET", f"/api/v1/documents/{space}/insights"),
        ("GET", f"/api/v1/documents/{space}/opportunities"),
        ("GET", f"/api/v1/notifications/{notification}"),
        ("POST", f"/api/v1/notifications/{notification}/skip"),
        ("GET", f"/api/v1/expansions/concepts/{concept}"),
        ("POST", f"/api/v1/expansions/concepts/{concept}"),
    ]:
        response = auth_client.request(method, path, headers=as_eve)
        assert response.status_code == 404, f"{method} {path} answered {response.status_code} for another user"

    interact = auth_client.post(
        f"/api/v1/notifications/{notification}/interact", json={"interaction_type": "teach_me_more"}, headers=as_eve
    )
    assert interact.status_code == 404
    review = auth_client.post(
        "/api/v1/reviews",
        json={"concept_id": concept, "content_item_id": "any", "response_type": "knew_it"},
        headers=as_eve,
    )
    assert review.status_code == 404
    for path in (f"/api/v1/notifications/generate?study_space_id={space}", f"/api/v1/expansions/run?study_space_id={space}"):
        assert auth_client.post(path, headers=as_eve).status_code == 404
    assert auth_client.get(f"/api/v1/expansions/pending?study_space_id={space}", headers=as_eve).status_code == 404

    # And the owner still has everything.
    assert auth_client.get(f"/api/v1/study-spaces/{space}", headers=bearer(ada)).status_code == 200
    assert auth_client.get(f"/api/v1/notifications/{notification}", headers=bearer(ada)).status_code == 200


def test_uploads_belong_to_whoever_uploaded_them(auth_client):
    ada = sign_up(auth_client, email="ada@example.com")["token"]
    eve = sign_up(auth_client, email="eve@example.com")["token"]
    uploaded = auth_client.post(
        "/api/v1/documents", files={"file": ("notes.txt", b"Gradient descent.", "text/plain")}, headers=bearer(ada)
    )
    assert uploaded.status_code == 201
    assert [d["id"] for d in auth_client.get("/api/v1/documents", headers=bearer(ada)).json()] == [uploaded.json()["id"]]
    assert auth_client.get("/api/v1/documents", headers=bearer(eve)).json() == []


# --- Per-user limits -----------------------------------------------------------------------------


def _upload(client, token: str, data: bytes = b"Some notes.", name: str = "notes.txt"):
    return client.post("/api/v1/documents", files={"file": (name, data, "text/plain")}, headers=bearer(token))


def test_uploads_stop_at_the_monthly_limit_with_a_readable_reason(auth_client, limits):
    limits(uploads=2)
    token = sign_up(auth_client)["token"]
    assert _upload(auth_client, token).status_code == 201
    assert _upload(auth_client, token).status_code == 201

    refused = _upload(auth_client, token)
    assert refused.status_code == 429
    assert "limit of 2 uploads in any 30 days" in refused.json()["detail"]
    assert int(refused.headers["Retry-After"]) > 29 * 24 * 3600

    usage = auth_client.get("/api/v1/account", headers=bearer(token)).json()["limits"]["uploads"]
    assert usage["used"] == 2 and usage["limit"] == 2 and usage["next_free_at"] is not None


def test_deleting_a_space_does_not_give_its_upload_back(auth_client, limits):
    limits(uploads=1)
    token = sign_up(auth_client)["token"]
    space_id = _upload(auth_client, token).json()["id"]
    assert auth_client.delete(f"/api/v1/study-spaces/{space_id}", headers=bearer(token)).status_code == 202
    assert _upload(auth_client, token).status_code == 429


def test_limits_are_per_user(auth_client, limits):
    limits(uploads=1)
    ada = sign_up(auth_client, email="ada@example.com")["token"]
    eve = sign_up(auth_client, email="eve@example.com")["token"]
    assert _upload(auth_client, ada).status_code == 201
    assert _upload(auth_client, ada).status_code == 429
    assert _upload(auth_client, eve).status_code == 201


def test_a_file_over_the_size_limit_is_refused_without_using_an_upload(auth_client, limits):
    limits(uploads=5, max_mb=1)
    token = sign_up(auth_client)["token"]
    too_big = _upload(auth_client, token, data=b"x" * (1024 * 1024 + 1))
    assert too_big.status_code == 413
    assert "1 MB" in too_big.json()["detail"]
    assert auth_client.get("/api/v1/account", headers=bearer(token)).json()["limits"]["uploads"]["used"] == 0


def test_lessons_stop_at_the_daily_limit(auth_client, limits):
    limits(lessons=2)
    token = sign_up(auth_client)["token"]
    space = _seed_space_with_lesson(auth_client, "ada@example.com")["space"]
    for _ in range(2):
        assert auth_client.post(f"/api/v1/study-spaces/{space}/next", headers=bearer(token)).status_code != 429
    refused = auth_client.post(f"/api/v1/study-spaces/{space}/next", headers=bearer(token))
    assert refused.status_code == 429
    assert "2 lessons a day" in refused.json()["detail"]


def test_zero_means_unlimited(auth_client, limits):
    limits(uploads=0)
    token = sign_up(auth_client)["token"]
    for _ in range(3):
        assert _upload(auth_client, token).status_code == 201
    assert auth_client.get("/api/v1/account", headers=bearer(token)).json()["limits"]["uploads"]["limit"] == 0


# --- Signing a watch in without typing on it -----------------------------------------------------


def test_a_watch_signs_in_with_a_code_typed_on_the_phone(auth_client):
    phone = sign_up(auth_client)["token"]
    started = auth_client.post("/api/v1/auth/watch/start").json()
    code, secret = started["code"], started["poll_secret"]
    assert len(code) == 6 and started["interval_seconds"] > 0

    assert auth_client.post("/api/v1/auth/watch/poll", json={"poll_secret": secret}).json()["status"] == "pending"

    typed = f"{code[:3].lower()} {code[3:].lower()}"  # how a person might type it
    assert auth_client.post("/api/v1/auth/watch/confirm", json={"code": typed}, headers=bearer(phone)).status_code == 204

    paired = auth_client.post("/api/v1/auth/watch/poll", json={"poll_secret": secret}).json()
    assert paired["status"] == "paired" and paired["user"]["email"] == "ada@example.com"
    assert auth_client.get("/api/v1/account", headers=bearer(paired["token"])).status_code == 200

    devices = auth_client.get("/api/v1/account/devices", headers=bearer(phone)).json()
    assert sorted(d["device"] for d in devices) == ["phone", "watch"]

    # The pairing hands out exactly one session.
    assert auth_client.post("/api/v1/auth/watch/poll", json={"poll_secret": secret}).json()["status"] == "expired"


def test_a_wrong_code_attaches_nothing(auth_client):
    phone = sign_up(auth_client)["token"]
    secret = auth_client.post("/api/v1/auth/watch/start").json()["poll_secret"]
    wrong = auth_client.post("/api/v1/auth/watch/confirm", json={"code": "ZZZZZZ"}, headers=bearer(phone))
    assert wrong.status_code == 404
    assert auth_client.post("/api/v1/auth/watch/poll", json={"poll_secret": secret}).json()["status"] == "pending"


def test_an_expired_code_cannot_be_confirmed(auth_client):
    phone = sign_up(auth_client)["token"]
    started = auth_client.post("/api/v1/auth/watch/start").json()
    db = auth_client.SessionLocal()
    db.query(WatchPairing).update({WatchPairing.expires_at: datetime.now(timezone.utc) - timedelta(seconds=1)})
    db.commit()
    db.close()
    assert auth_client.post(
        "/api/v1/auth/watch/confirm", json={"code": started["code"]}, headers=bearer(phone)
    ).status_code == 404
    assert auth_client.post("/api/v1/auth/watch/poll", json={"poll_secret": started["poll_secret"]}).json()["status"] == "expired"


def test_confirming_a_code_requires_a_signed_in_phone(auth_client):
    code = auth_client.post("/api/v1/auth/watch/start").json()["code"]
    assert auth_client.post("/api/v1/auth/watch/confirm", json={"code": code}).status_code == 401


# --- Devices, password, deletion -----------------------------------------------------------------


def test_a_lost_watch_can_be_signed_out_from_the_phone(auth_client):
    phone = sign_up(auth_client)["token"]
    watch = auth_client.post(
        "/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD, "device": "watch"}
    ).json()["token"]
    devices = auth_client.get("/api/v1/account/devices", headers=bearer(phone)).json()
    watch_id = next(d["id"] for d in devices if d["device"] == "watch")
    assert next(d for d in devices if d["device"] == "phone")["current"] is True

    assert auth_client.delete(f"/api/v1/account/devices/{watch_id}", headers=bearer(phone)).status_code == 204
    assert auth_client.get("/api/v1/account", headers=bearer(watch)).status_code == 401
    assert auth_client.get("/api/v1/account", headers=bearer(phone)).status_code == 200


def test_nobody_can_sign_out_someone_elses_device(auth_client):
    sign_up(auth_client, email="ada@example.com")
    eve = sign_up(auth_client, email="eve@example.com")["token"]
    db = auth_client.SessionLocal()
    ada_session = db.query(AuthSession).filter(AuthSession.user_id == user_id(auth_client, "ada@example.com")).one().id
    db.close()
    assert auth_client.delete(f"/api/v1/account/devices/{ada_session}", headers=bearer(eve)).status_code == 404


def test_changing_the_password_signs_other_devices_out(auth_client):
    phone = sign_up(auth_client)["token"]
    other = auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD}).json()["token"]

    wrong = auth_client.post(
        "/api/v1/account/password", json={"current_password": "nope nope", "new_password": "a new password"},
        headers=bearer(phone),
    )
    assert wrong.status_code == 403
    changed = auth_client.post(
        "/api/v1/account/password", json={"current_password": PASSWORD, "new_password": "a new password"},
        headers=bearer(phone),
    )
    assert changed.status_code == 204
    assert auth_client.get("/api/v1/account", headers=bearer(phone)).status_code == 200
    assert auth_client.get("/api/v1/account", headers=bearer(other)).status_code == 401
    assert auth_client.post(
        "/api/v1/auth/signin", json={"email": "ada@example.com", "password": "a new password"}
    ).status_code == 200


def test_deleting_an_account_removes_everything_and_frees_the_email(auth_client):
    token = sign_up(auth_client)["token"]
    _seed_space_with_lesson(auth_client, "ada@example.com")
    uploaded = _upload(auth_client, token)
    assert uploaded.status_code == 201
    ada_id = user_id(auth_client, "ada@example.com")

    assert auth_client.post("/api/v1/account/delete", json={"password": "nope nope"}, headers=bearer(token)).status_code == 403
    assert auth_client.post("/api/v1/account/delete", json={"password": PASSWORD}, headers=bearer(token)).status_code == 202

    assert auth_client.get("/api/v1/account", headers=bearer(token)).status_code == 401
    db = auth_client.SessionLocal()
    try:
        assert db.get(User, ada_id) is None
        assert db.query(Document).count() == 0
        assert db.query(Concept).count() == 0
        assert db.query(AuthSession).count() == 0
    finally:
        db.close()
    assert auth_client.fake_storage.objects == {}
    sign_up(auth_client)  # the email can be used again


# --- Claiming the pre-accounts library -----------------------------------------------------------


def test_the_local_library_moves_into_a_real_account(auth_client):
    sign_up(auth_client)
    db = auth_client.SessionLocal()
    legacy = User(email="default@local", display_name="Default User", daily_goal=5)
    db.add(legacy)
    db.commit()
    make_study_space(db, legacy.id, title="Old Notes")

    moved = claim(db, "Ada@example.com")
    assert moved >= 1
    ada = db.query(User).filter(User.email == "ada@example.com").one()
    assert ada.daily_goal == 5
    assert db.query(User).filter(User.email == "default@local").first() is None
    assert db.query(Document).filter(Document.user_id == ada.id).count() == 1
    assert claim(db, "ada@example.com") == 0  # running it again is harmless
    db.close()


def test_the_learning_pipeline_never_depends_on_accounts():
    """Accounts decide WHOSE data a request may touch; they must never shape what is taught. The
    pipeline takes a user id like any other argument and knows nothing about sign-in or limits."""
    import pathlib
    import re

    forbidden = re.compile(r"^\s*(from|import)\s+app\.accounts\b", re.MULTILINE)
    pipeline = pathlib.Path(__file__).resolve().parents[1] / "pipeline"
    offenders = [str(p.relative_to(pipeline)) for p in pipeline.rglob("*.py") if forbidden.search(p.read_text())]
    assert offenders == [], f"the learning pipeline imports accounts: {offenders}"



# --- Forgot password -----------------------------------------------------------------------------


@pytest.fixture()
def outbox(monkeypatch):
    """Emails the app sends, captured instead of delivered."""
    sent: list[dict] = []

    class Capture:
        def send(self, to, subject, body):
            sent.append({"to": to, "subject": subject, "body": body})

    monkeypatch.setattr("app.accounts.password_reset.get_email_client", lambda: Capture())
    return sent


def _code_from(email: dict) -> str:
    import re

    return re.search(r"\b(\d{6})\b", email["body"]).group(1)


def test_a_forgotten_password_is_reset_with_an_emailed_code(auth_client, outbox):
    old_token = sign_up(auth_client)["token"]
    assert auth_client.post("/api/v1/auth/password/forgot", json={"email": "ADA@example.com"}).status_code == 202
    assert len(outbox) == 1 and outbox[0]["to"] == "ada@example.com"
    code = _code_from(outbox[0])

    reset = auth_client.post(
        "/api/v1/auth/password/reset",
        json={"email": "ada@example.com", "code": f"{code[:3]} {code[3:]}", "new_password": "brand new password"},
    )
    assert reset.status_code == 200
    assert auth_client.get("/api/v1/account", headers=bearer(reset.json()["token"])).status_code == 200
    # Everything signed in with the old password is out.
    assert auth_client.get("/api/v1/account", headers=bearer(old_token)).status_code == 401
    assert auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD}).status_code == 401
    assert auth_client.post(
        "/api/v1/auth/signin", json={"email": "ada@example.com", "password": "brand new password"}
    ).status_code == 200


def test_a_reset_code_works_once(auth_client, outbox):
    sign_up(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    code = _code_from(outbox[0])
    body = {"email": "ada@example.com", "code": code, "new_password": "brand new password"}
    assert auth_client.post("/api/v1/auth/password/reset", json=body).status_code == 200
    assert auth_client.post("/api/v1/auth/password/reset", json=body).status_code == 400


def test_five_wrong_codes_kill_the_reset(auth_client, outbox):
    sign_up(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    code = _code_from(outbox[0])
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = auth_client.post(
            "/api/v1/auth/password/reset", json={"email": "ada@example.com", "code": wrong, "new_password": "brand new password"}
        )
        assert r.status_code == 400
    right = auth_client.post(
        "/api/v1/auth/password/reset", json={"email": "ada@example.com", "code": code, "new_password": "brand new password"}
    )
    assert right.status_code == 400


def test_an_expired_code_is_refused(auth_client, outbox):
    from app.db.models import PasswordReset

    sign_up(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    db = auth_client.SessionLocal()
    db.query(PasswordReset).update({PasswordReset.expires_at: datetime.now(timezone.utc) - timedelta(minutes=1)})
    db.commit()
    db.close()
    r = auth_client.post(
        "/api/v1/auth/password/reset",
        json={"email": "ada@example.com", "code": _code_from(outbox[0]), "new_password": "brand new password"},
    )
    assert r.status_code == 400


def test_asking_for_a_code_does_not_reveal_who_has_an_account(auth_client, outbox):
    sign_up(auth_client)
    known = auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    unknown = auth_client.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert [m["to"] for m in outbox] == ["ada@example.com"]


def test_a_new_password_must_be_long_enough(auth_client, outbox):
    sign_up(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    r = auth_client.post(
        "/api/v1/auth/password/reset", json={"email": "ada@example.com", "code": _code_from(outbox[0]), "new_password": "short"}
    )
    assert r.status_code == 422


def test_reset_emails_are_rate_limited(auth_client, outbox):
    sign_up(auth_client)
    for _ in range(3):
        assert auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"}).status_code == 202
    assert auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"}).status_code == 429
