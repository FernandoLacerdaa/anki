"""Brute-force brakes for the endpoints that take a guess: sign-in, and typing a watch's code.

In memory, per process. That is enough for one API instance, which is what this deploys as; behind
several instances each would keep its own count, and this should move to Redis (CACHE_BACKEND).
"""

import threading
import time
from collections import defaultdict, deque


class SlidingWindow:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key)) >= self.limit

    def hit(self, key: str) -> None:
        with self._lock:
            self._recent(key).append(time.monotonic())

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _recent(self, key: str) -> deque[float]:
        hits = self._hits[key]
        cutoff = time.monotonic() - self.window
        while hits and hits[0] < cutoff:
            hits.popleft()
        return hits


# Failed sign-ins per email, and per client address — 10 wrong passwords in 15 minutes locks that
# email out for the rest of the window; per-address catches one client trying many emails.
failed_logins_by_email = SlidingWindow(limit=10, window_seconds=15 * 60)
failed_logins_by_ip = SlidingWindow(limit=30, window_seconds=15 * 60)
# Sign-ups per address, so a script can't mint accounts to dodge per-user limits.
signups_by_ip = SlidingWindow(limit=5, window_seconds=60 * 60)
# Wrong pairing codes per account, and new pairings per address.
pairing_guesses_by_user = SlidingWindow(limit=10, window_seconds=10 * 60)
pairings_by_ip = SlidingWindow(limit=20, window_seconds=10 * 60)

# Password-reset emails per address and per client, so the form can't be used to flood an inbox.
reset_requests_by_email = SlidingWindow(limit=3, window_seconds=15 * 60)
reset_requests_by_ip = SlidingWindow(limit=10, window_seconds=15 * 60)

# Confirmation emails (verify / change address) and wrong codes typed, per account.
email_codes_by_user = SlidingWindow(limit=5, window_seconds=60 * 60)
email_code_guesses_by_user = SlidingWindow(limit=10, window_seconds=15 * 60)
# Web deletion requests per client address — each one runs a full password check.
web_deletions_by_ip = SlidingWindow(limit=10, window_seconds=15 * 60)

ALL = (
    email_codes_by_user,
    email_code_guesses_by_user,
    web_deletions_by_ip,
    failed_logins_by_email,
    failed_logins_by_ip,
    signups_by_ip,
    pairing_guesses_by_user,
    pairings_by_ip,
    reset_requests_by_email,
    reset_requests_by_ip,
)


def reset_all() -> None:
    """Tests start from a clean slate; nothing in the app calls this."""
    for window in ALL:
        window.reset()
