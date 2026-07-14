from datetime import datetime, timezone
from functools import lru_cache

import fsrs

from app.core.time_utils import ensure_aware
from app.db.models import ReviewState

SLOW_RESPONSE_MS = 8000  # "knew_it" slower than this maps to Hard rather than Good — Step2 §9


@lru_cache
def get_scheduler() -> fsrs.Scheduler:
    return fsrs.Scheduler()


def rating_for_response(response_type: str, response_time_ms: int | None) -> "fsrs.Rating | None":
    """`interesting`/`explain_more` are engagement signals, not recall grades — they never
    touch FSRS state (docs/intelligence-layer-design.md §1, Step2 §9)."""
    if response_type == "didnt_know":
        return fsrs.Rating.Again
    if response_type == "knew_it":
        if response_time_ms is not None and response_time_ms > SLOW_RESPONSE_MS:
            return fsrs.Rating.Hard
        return fsrs.Rating.Good
    return None


def load_card(review_state: ReviewState) -> fsrs.Card:
    """Reconstructs a py-fsrs Card from the denormalized columns on ReviewState. A brand new
    ReviewState (fsrs_state defaults to Learning, stability/difficulty default to 0) round-trips
    to a fresh fsrs.Card() equivalent."""
    return fsrs.Card(
        state=fsrs.State(review_state.fsrs_state or fsrs.State.Learning),
        step=review_state.fsrs_step,
        stability=review_state.stability or None,
        difficulty=review_state.difficulty or None,
        due=ensure_aware(review_state.due_at),
        last_review=ensure_aware(review_state.last_reviewed_at),
    )


def save_card_to_state(review_state: ReviewState, card: fsrs.Card) -> None:
    review_state.stability = card.stability or 0.0
    review_state.difficulty = card.difficulty or 0.0
    review_state.fsrs_state = int(card.state)
    review_state.fsrs_step = card.step
    review_state.due_at = card.due
    review_state.last_reviewed_at = card.last_review


def get_current_retrievability(review_state: ReviewState, now: datetime | None = None) -> float:
    """Retrievability as of right now, from the card's state BEFORE any new review is applied —
    i.e. "how much has actually been forgotten by the time this response happened." Using the
    post-review value for a forgetting check is wrong: a correct answer after a long gap
    immediately resets retrievability near 1.0, which would mask the very decay it should
    reveal (docs/intelligence-layer-design.md §2)."""
    now = now or datetime.now(timezone.utc)
    card = load_card(review_state)
    return get_scheduler().get_card_retrievability(card, now)


def apply_review(review_state: ReviewState, response_type: str, response_time_ms: int | None, now: datetime | None = None) -> bool:
    """Mutates review_state's FSRS fields in place for a graded response. Returns False (no-op)
    for engagement-only response types, matching rating_for_response's contract."""
    rating = rating_for_response(response_type, response_time_ms)
    if rating is None:
        return False

    now = now or datetime.now(timezone.utc)
    scheduler = get_scheduler()
    card = load_card(review_state)
    new_card, _log = scheduler.review_card(card, rating, now)

    save_card_to_state(review_state, new_card)
    review_state.retrievability = scheduler.get_card_retrievability(new_card, now)
    review_state.reps = (review_state.reps or 0) + 1
    if rating == fsrs.Rating.Again:
        review_state.lapses = (review_state.lapses or 0) + 1
    return True
