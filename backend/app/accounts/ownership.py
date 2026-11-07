"""Every id in a URL is checked against the signed-in user.

Before accounts there was one user, so an id was enough. With many, an id is a guess someone could
make: each lookup below answers 404 — never 403 — for a row that exists but belongs to someone else,
so a probe can't even learn that the id is real.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import Concept, Document, ExpansionOpportunity, NotificationQueueItem, User


def owned_space(db: Session, study_space_id: str, user: User, *, include_deleted: bool = False) -> Document:
    document = db.get(Document, study_space_id)
    if document is None or document.user_id != user.id or (document.deleted_at is not None and not include_deleted):
        raise HTTPException(status_code=404, detail="Study space not found")
    return document


def owned_concept(db: Session, concept_id: str, user: User) -> Concept:
    concept = db.get(Concept, concept_id)
    if concept is None or concept.user_id != user.id:
        raise HTTPException(status_code=404, detail="Concept not found")
    return concept


def owned_notification(db: Session, notification_id: str, user: User) -> NotificationQueueItem:
    notification = db.get(NotificationQueueItem, notification_id)
    if notification is None or notification.user_id != user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    return notification


def owned_expansion(db: Session, expansion_id: str, user: User) -> ExpansionOpportunity:
    opportunity = db.get(ExpansionOpportunity, expansion_id)
    if opportunity is not None:
        concept = db.get(Concept, opportunity.concept_id)
        if concept is not None and concept.user_id == user.id:
            return opportunity
    raise HTTPException(status_code=404, detail="Expansion opportunity not found")
