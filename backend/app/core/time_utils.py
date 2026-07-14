from datetime import datetime, timezone


def ensure_aware(value: datetime | None) -> datetime | None:
    """SQLite doesn't preserve tzinfo across a commit/expire/reload cycle (unlike Postgres), so
    a DateTime(timezone=True) column can come back naive even though it was written aware —
    which then breaks any `datetime - datetime` or comparison arithmetic downstream. Assume UTC
    for anything that comes back naive rather than relying on storage to round-trip it."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value
