import statistics

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.models import ConceptEdge, ContentItem, Misconception, ReviewLog

# deep_question/why_question approximate "transfer" until dedicated Application/Challenge
# content types ship (Step1 roadmap V1) — docs/intelligence-layer-design.md §1
TRANSFER_PROXY_CONTENT_TYPES = {"deep_question", "why_question"}
RECALL_CONTENT_TYPES = {"recall"}
CORRECT_RESPONSE_TYPES = {"knew_it"}
GRADED_RESPONSE_TYPES = {"knew_it", "didnt_know"}


def _logs_with_content_type(db: Session, user_id: str, concept_id: str) -> list[tuple[ReviewLog, str]]:
    rows = (
        db.query(ReviewLog, ContentItem.content_type)
        .join(ContentItem, ReviewLog.content_item_id == ContentItem.id)
        .filter(ReviewLog.user_id == user_id, ReviewLog.concept_id == concept_id)
        .all()
    )
    return list(rows)


def compute_mental_model_maturity(db: Session, user_id: str, concept_id: str) -> float:
    """Distinct content_types answered correctly ÷ distinct content_types attempted."""
    logs = _logs_with_content_type(db, user_id, concept_id)
    attempted = {content_type for log, content_type in logs if log.response_type in GRADED_RESPONSE_TYPES}
    if not attempted:
        return 0.0
    correct = {content_type for log, content_type in logs if log.response_type in CORRECT_RESPONSE_TYPES}
    return len(correct) / len(attempted)


def compute_transfer_ability(db: Session, user_id: str, concept_id: str) -> float:
    logs = _logs_with_content_type(db, user_id, concept_id)
    transfer_attempts = [
        log for log, content_type in logs if content_type in TRANSFER_PROXY_CONTENT_TYPES and log.response_type in GRADED_RESPONSE_TYPES
    ]
    if not transfer_attempts:
        return 0.0
    correct = sum(1 for log in transfer_attempts if log.response_type in CORRECT_RESPONSE_TYPES)
    return correct / len(transfer_attempts)


def compute_confidence(db: Session, user_id: str, concept_id: str) -> float:
    """Inverse-normalized latency variance on graded recall-type responses. 0.5 neutral prior
    under 2 samples — not enough data to say anything either way."""
    logs = _logs_with_content_type(db, user_id, concept_id)
    latencies = [
        log.response_time_ms
        for log, content_type in logs
        if content_type in RECALL_CONTENT_TYPES and log.response_type in GRADED_RESPONSE_TYPES and log.response_time_ms is not None
    ]
    if len(latencies) < 2:
        return 0.5
    mean = statistics.mean(latencies)
    if mean == 0:
        return 0.5
    stdev = statistics.stdev(latencies)
    return max(0.0, min(1.0, 1 - (stdev / mean)))


def compute_curiosity(db: Session, user_id: str, concept_id: str) -> float:
    logs = _logs_with_content_type(db, user_id, concept_id)
    if not logs:
        return 0.0
    interesting = sum(1 for log, _ in logs if log.response_type == "interesting")
    return interesting / len(logs)


def compute_concept_confusion(db: Session, user_id: str, concept_id: str) -> float:
    """Co-occurrence of wrong answers across this concept's `contrasts`-linked neighbors."""
    edges = (
        db.query(ConceptEdge)
        .filter(
            ConceptEdge.relation_type == "contrasts",
            or_(ConceptEdge.from_concept_id == concept_id, ConceptEdge.to_concept_id == concept_id),
        )
        .all()
    )
    if not edges:
        return 0.0

    neighbor_ids = [
        edge.to_concept_id if edge.from_concept_id == concept_id else edge.from_concept_id for edge in edges
    ]

    this_wrong = (
        db.query(ReviewLog)
        .filter(ReviewLog.user_id == user_id, ReviewLog.concept_id == concept_id, ReviewLog.response_type == "didnt_know")
        .count()
    )
    if this_wrong == 0:
        return 0.0

    neighbors_with_wrong = (
        db.query(ReviewLog.concept_id)
        .filter(
            ReviewLog.user_id == user_id,
            ReviewLog.concept_id.in_(neighbor_ids),
            ReviewLog.response_type == "didnt_know",
        )
        .distinct()
        .count()
    )
    return neighbors_with_wrong / len(neighbor_ids)


def compute_misconception_pressure(db: Session, user_id: str, concept_id: str) -> int:
    return (
        db.query(Misconception)
        .filter(Misconception.user_id == user_id, Misconception.concept_id == concept_id, Misconception.resolved_at.is_(None))
        .count()
    )


def compute_mastery(retrievability: float, mental_model_maturity: float, transfer_ability: float) -> float:
    return 0.4 * retrievability + 0.3 * mental_model_maturity + 0.3 * transfer_ability


def compute_cognitive_load(db: Session, user_id: str, window: int = 10) -> float:
    """Per-user, session-free approximation (docs/intelligence-layer-design.md §1 defers a full
    session-tracked cognitive_load — this is a first, honest approximation rather than a
    hardcoded neutral value): recent error rate over the last `window` graded responses across
    ALL concepts. 0.0 with fewer than 2 samples — not enough signal to say load is elevated."""
    recent_logs = (
        db.query(ReviewLog)
        .filter(ReviewLog.user_id == user_id, ReviewLog.response_type.in_(GRADED_RESPONSE_TYPES))
        .order_by(ReviewLog.created_at.desc())
        .limit(window)
        .all()
    )
    if len(recent_logs) < 2:
        return 0.0
    wrong = sum(1 for log in recent_logs if log.response_type == "didnt_know")
    return wrong / len(recent_logs)
