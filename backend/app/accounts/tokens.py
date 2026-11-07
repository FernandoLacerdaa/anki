import hashlib
import secrets


def new_token() -> str:
    """256 bits of randomness, URL-safe — unguessable, so it needs no signature."""
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    """What the database keeps. SHA-256 is right here, unlike for passwords: the input is already
    random and long, so there is nothing for a slow hash to protect."""
    return hashlib.sha256(token.encode()).hexdigest()
