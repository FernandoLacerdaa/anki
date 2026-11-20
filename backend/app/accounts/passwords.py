"""Password hashing with scrypt from the standard library — memory-hard, so a stolen hash is slow to
brute-force on GPUs, and no extra dependency to keep patched.

Stored as `scrypt$n$r$p$salt$hash` (base64), so the cost can be raised later without breaking
existing hashes: each one carries the parameters it was made with.
"""

import base64
import hashlib
import hmac
import secrets

_N, _R, _P = 2**14, 8, 1  # ~16 MB and ~50 ms per hash: noticeable to an attacker, not to a person
_KEY_LEN = 32

MIN_LENGTH = 8
MAX_LENGTH = 128  # scrypt is happy with more; a ceiling stops a megabyte "password" being hashed


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=_KEY_LEN)
    return "$".join(["scrypt", str(_N), str(_R), str(_P), _b64(salt), _b64(digest)])


def verify_password(password: str, stored: str | None) -> bool:
    """Constant-time check. With no stored hash it still does the full work and returns False, so a
    login for an unknown email takes as long as a wrong password and can't be used to find accounts."""
    if not stored:
        hashlib.scrypt(password.encode(), salt=b"0" * 16, n=_N, r=_R, p=_P, dklen=_KEY_LEN)
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(
            password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


# The passwords that top every breach list. Length alone lets "password1" and "12345678" through;
# these are the first guesses of any attacker, so they are refused outright.
_COMMON = frozenset(
    """
    12345678 123456789 1234567890 12345678910 87654321 11111111 00000000 88888888 123123123
    password password1 password12 password123 passw0rd p@ssw0rd p@ssword qwerty123 qwertyuiop
    qwerty12 1q2w3e4r 1q2w3e4r5t 1qaz2wsx zaq12wsx abc12345 abcd1234 iloveyou iloveyou1
    sunshine princess football baseball welcome1 welcome123 letmein1 admin123 administrator
    superman starwars trustno1 whatever dragon123 monkey123 computer internet 123qweasd
    asdfghjkl asdf1234 aa123456 a1234567 changeme
    """.split()
)


def weakness(password: str, email: str | None = None) -> str | None:
    """A sentence saying why this password is too easy to guess, or None if it's fine."""
    lowered = password.lower()
    if lowered in _COMMON:
        return "That password is one of the most common — pick something less guessable."
    if len(set(password)) <= 2:
        return "That password repeats the same characters — pick something less guessable."
    if email:
        local = email.split("@", 1)[0].lower()
        if len(local) >= 4 and local in lowered:
            return "Don't use your email address in your password."
    return None
