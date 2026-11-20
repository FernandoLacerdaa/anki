"""What a signed-up student can do for themselves without writing to support: confirm their email,
move the account to a new address, sign out other devices, download their data, delete the account
from the web — and the public pages a store listing links to."""

import re
from datetime import datetime, timedelta, timezone

import pytest

from app.db.models import EmailVerification, User
from app.tests.test_accounts import PASSWORD, bearer, sign_up


@pytest.fixture()
def mail(monkeypatch):
    sent: list[dict] = []

    class Capture:
        def send(self, to, subject, body):
            sent.append({"to": to, "subject": subject, "body": body})

    for module in ("app.accounts.password_reset", "app.accounts.email_verification"):
        monkeypatch.setattr(f"{module}.get_email_client", lambda: Capture())
    return sent


def code_in(message: dict) -> str:
    return re.search(r"\b(\d{6})\b", message["body"]).group(1)


def test_sign_up_sends_a_confirmation_code_and_the_code_confirms_the_email(auth_client, mail):
    session = sign_up(auth_client)
    assert session["user"]["email_verified"] is False
    assert mail[-1]["to"] == "ada@example.com" and "Confirm your email" in mail[-1]["subject"]

    headers = bearer(session["token"])
    assert auth_client.get("/api/v1/account", headers=headers).json()["email_verified"] is False
    done = auth_client.post("/api/v1/account/email/verify", json={"code": code_in(mail[-1])}, headers=headers)
    assert done.status_code == 200 and done.json() == {"status": "verified", "email": "ada@example.com"}
    assert auth_client.get("/api/v1/account", headers=headers).json()["email_verified"] is True
    # Nothing left to confirm.
    assert auth_client.post("/api/v1/account/email/send-code", headers=headers).status_code == 409


def test_a_wrong_or_expired_confirmation_code_is_refused(auth_client, mail):
    headers = bearer(sign_up(auth_client)["token"])
    code = code_in(mail[-1])
    wrong = "000000" if code != "000000" else "111111"
    assert auth_client.post("/api/v1/account/email/verify", json={"code": wrong}, headers=headers).status_code == 400

    db = auth_client.SessionLocal()
    db.query(EmailVerification).update({EmailVerification.expires_at: datetime.now(timezone.utc) - timedelta(minutes=1)})
    db.commit()
    db.close()
    assert auth_client.post("/api/v1/account/email/verify", json={"code": code}, headers=headers).status_code == 400


def test_resending_replaces_the_old_code(auth_client, mail):
    headers = bearer(sign_up(auth_client)["token"])
    first = code_in(mail[-1])
    assert auth_client.post("/api/v1/account/email/send-code", headers=headers).status_code == 202
    second = code_in(mail[-1])
    if first != second:
        assert auth_client.post("/api/v1/account/email/verify", json={"code": first}, headers=headers).status_code == 400
    assert auth_client.post("/api/v1/account/email/verify", json={"code": second}, headers=headers).status_code == 200


def test_changing_email_only_happens_once_the_new_inbox_proves_itself(auth_client, mail):
    headers = bearer(sign_up(auth_client)["token"])
    bad = auth_client.post(
        "/api/v1/account/email/change", json={"new_email": "new@example.com", "password": "wrong one"}, headers=headers
    )
    assert bad.status_code == 403

    asked = auth_client.post(
        "/api/v1/account/email/change", json={"new_email": "New@Example.com", "password": PASSWORD}, headers=headers
    )
    assert asked.status_code == 202 and mail[-1]["to"] == "new@example.com"
    # Not moved yet.
    assert auth_client.get("/api/v1/account", headers=headers).json()["email"] == "ada@example.com"

    done = auth_client.post("/api/v1/account/email/verify", json={"code": code_in(mail[-1])}, headers=headers)
    assert done.json() == {"status": "changed", "email": "new@example.com"}
    account = auth_client.get("/api/v1/account", headers=headers).json()
    assert account["email"] == "new@example.com" and account["email_verified"] is True
    # The old address is told, so a hijack doesn't go unnoticed.
    assert mail[-1]["to"] == "ada@example.com" and "changed" in mail[-1]["subject"]
    assert auth_client.post("/api/v1/auth/signin", json={"email": "new@example.com", "password": PASSWORD}).status_code == 200


def test_cannot_change_to_an_email_another_account_uses(auth_client, mail):
    sign_up(auth_client, email="bob@example.com")
    headers = bearer(sign_up(auth_client)["token"])
    taken = auth_client.post(
        "/api/v1/account/email/change", json={"new_email": "bob@example.com", "password": PASSWORD}, headers=headers
    )
    assert taken.status_code == 409


def test_an_address_claimed_while_the_code_was_in_flight_is_refused(auth_client, mail):
    headers = bearer(sign_up(auth_client)["token"])
    auth_client.post(
        "/api/v1/account/email/change", json={"new_email": "new@example.com", "password": PASSWORD}, headers=headers
    )
    code = code_in(mail[-1])
    sign_up(auth_client, email="new@example.com")
    r = auth_client.post("/api/v1/account/email/verify", json={"code": code}, headers=headers)
    assert r.status_code == 409


def test_a_password_reset_also_confirms_the_email(auth_client, mail):
    sign_up(auth_client)
    auth_client.post("/api/v1/auth/password/forgot", json={"email": "ada@example.com"})
    reset = auth_client.post(
        "/api/v1/auth/password/reset",
        json={"email": "ada@example.com", "code": code_in(mail[-1]), "new_password": "brand new password"},
    )
    assert reset.json()["user"]["email_verified"] is True


def test_common_and_email_based_passwords_are_refused(auth_client):
    for weak in ("password123", "12345678", "aaaaaaaaaa", "ada.lovelace2026"):
        r = auth_client.post("/api/v1/auth/signup", json={"email": "ada.lovelace@example.com", "password": weak})
        assert r.status_code == 422, weak
        assert r.json()["detail"]


def test_sign_out_everywhere_else_keeps_this_device(auth_client):
    phone = sign_up(auth_client)["token"]
    other = auth_client.post("/api/v1/auth/signin", json={"email": "ada@example.com", "password": PASSWORD}).json()["token"]
    assert auth_client.post("/api/v1/account/devices/sign-out-others", headers=bearer(phone)).status_code == 204
    assert auth_client.get("/api/v1/account", headers=bearer(phone)).status_code == 200
    assert auth_client.get("/api/v1/account", headers=bearer(other)).status_code == 401


def test_password_change_emails_a_notice(auth_client, mail):
    headers = bearer(sign_up(auth_client)["token"])
    r = auth_client.post(
        "/api/v1/account/password", json={"current_password": PASSWORD, "new_password": "brand new password"}, headers=headers
    )
    assert r.status_code == 204
    assert "password was changed" in mail[-1]["subject"]


def test_the_name_can_be_changed(auth_client):
    headers = bearer(sign_up(auth_client)["token"])
    assert auth_client.patch("/api/v1/account", json={"display_name": "  Ada  "}, headers=headers).status_code == 204
    assert auth_client.get("/api/v1/account", headers=headers).json()["display_name"] == "Ada"


def test_export_contains_only_this_users_data(auth_client):
    sign_up(auth_client, email="bob@example.com")
    headers = bearer(sign_up(auth_client)["token"])
    r = auth_client.get("/api/v1/account/export", headers=headers)
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["account"]["email"] == "ada@example.com"
    assert data["study_spaces"] == [] and data["answers"] == []


def test_an_account_can_be_deleted_from_the_web_without_the_app(auth_client, mail):
    token = sign_up(auth_client)["token"]
    wrong = auth_client.post("/api/v1/auth/delete-account", json={"email": "ada@example.com", "password": "nope nope"})
    assert wrong.status_code == 401

    r = auth_client.post("/api/v1/auth/delete-account", json={"email": "ADA@example.com", "password": PASSWORD})
    assert r.status_code == 202
    assert auth_client.get("/api/v1/account", headers=bearer(token)).status_code == 401
    assert mail[-1]["to"] == "ada@example.com" and "deleted" in mail[-1]["subject"]
    db = auth_client.SessionLocal()
    try:
        assert db.query(User).filter(User.email == "ada@example.com").first() is None
    finally:
        db.close()


@pytest.mark.parametrize("path", ["/support", "/privacy", "/terms", "/delete-account"])
def test_public_pages_load_without_signing_in(auth_client, path):
    r = auth_client.get(path)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "<script src=" not in r.text  # no third-party scripts on the public pages
