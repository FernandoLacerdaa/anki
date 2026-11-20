"""Deleting an account and everything in it — required by Google Play for any app with sign-up.

Split like Study Space deletion: the request signs every device out and frees the email at once,
then this purge runs in the background. Each Study Space goes through the existing, atomic
`purge_study_space`; what is left (concepts outside any space, reviews, notifications, folders,
achievements, sessions, usage) is removed in one transaction with the user row. A failure leaves the
account signed-out and unreachable, and safe to purge again.
"""

import structlog
from sqlalchemy.orm import Session

from app.accounts.email_verification import send_quietly
from app.config import get_settings
from app.core.queue.base import TaskQueue
from app.db.base import Base, SessionLocal
from app.db.models import (
    AuthSession,
    Concept,
    ConceptDimension,
    ConceptEdge,
    ContentItem,
    Document,
    ExpansionOpportunity,
    Misconception,
    NotificationQueueItem,
    ReviewLog,
    ReviewState,
    User,
)
from app.pipeline.study_space.deletion import purge_study_space

logger = structlog.get_logger()


def begin_deletion(db: Session, task_queue: TaskQueue, user: User) -> None:
    """Signs every device out and frees the email now; the purge runs in the background. Shared by
    the in-app button and the public web form (/delete-account) Google Play requires."""
    address = user.email
    db.query(AuthSession).filter(AuthSession.user_id == user.id).delete(synchronize_session=False)
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.password_hash = None
    user.email_verified_at = None
    db.commit()
    task_queue.enqueue(delete_account, user.id)
    app = get_settings().app_name
    send_quietly(
        address,
        f"Your {app} account was deleted",
        f"Your {app} account and everything in it — uploads, Study Spaces, progress — is being deleted. "
        "This can't be undone. You can sign up again with this email whenever you like.",
    )


def delete_account(user_id: str) -> None:
    log = logger.bind(user_id=user_id)
    db = SessionLocal()
    try:
        space_ids = [doc_id for (doc_id,) in db.query(Document.id).filter(Document.user_id == user_id).all()]
    finally:
        db.close()

    for space_id in space_ids:
        purge_study_space(space_id)  # its own atomic transaction per space

    db = SessionLocal()
    try:
        _delete_remaining(db, user_id)
        db.commit()
        log.info("account.deleted", spaces_purged=len(space_ids))
    except Exception as exc:  # noqa: BLE001 - roll back so the purge can simply be run again
        db.rollback()
        log.error("account.delete_failed", error=str(exc))
        raise
    finally:
        db.close()


def _delete_remaining(db: Session, user_id: str) -> None:
    concept_ids = [cid for (cid,) in db.query(Concept.id).filter(Concept.user_id == user_id).all()]
    if concept_ids:
        item_ids = [iid for (iid,) in db.query(ContentItem.id).filter(ContentItem.concept_id.in_(concept_ids)).all()]
        if item_ids:
            db.query(NotificationQueueItem).filter(NotificationQueueItem.content_item_id.in_(item_ids)).delete(
                synchronize_session=False
            )
        db.query(ContentItem).filter(ContentItem.concept_id.in_(concept_ids)).delete(synchronize_session=False)
        db.query(ExpansionOpportunity).filter(ExpansionOpportunity.concept_id.in_(concept_ids)).delete(
            synchronize_session=False
        )
        db.query(ConceptEdge).filter(
            ConceptEdge.from_concept_id.in_(concept_ids) | ConceptEdge.to_concept_id.in_(concept_ids)
        ).delete(synchronize_session=False)
        for model in (ReviewState, ReviewLog, Misconception, ConceptDimension):
            db.query(model).filter(model.concept_id.in_(concept_ids)).delete(synchronize_session=False)

    # Every other table that hangs off a user, children before parents — found from the schema
    # rather than listed, so a table added later can't be forgotten here.
    for table in reversed(Base.metadata.sorted_tables):
        if table.name != "users" and "user_id" in table.c:
            db.execute(table.delete().where(table.c.user_id == user_id))
    db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
