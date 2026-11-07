"""Background worker process entrypoint.

Wires the continuous learning loop (FINAL_STEP Part 5) to actually run on a schedule, not just
be reachable via a manual API call. This closes a gap flagged in Step 1's original placeholder
comment, which was accurate when written (the orchestrator/notification engine/connection
discovery pipeline didn't exist yet) but became stale once Steps 2-4 and FINAL_STEP built all of
it — a Part 10 review finding, fixed here rather than left as inconsistent-with-reality.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import structlog
from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import get_settings
from app.db.base import SessionLocal
from app.db.models import AuthSession, Document, NotificationQueueItem, User
from app.pipeline.generation.opportunities import count_unserved_opportunities, refill_study_space_pool
from app.pipeline.knowledge_expansion.engine import run_knowledge_expansion
from app.pipeline.notification.engine import generate_notification

logger = structlog.get_logger()

# A minimal guard against unbounded queue growth — NOT the full quiet-hours/daily-cap Notification
# Engine design (docs/intelligence-layer-design.md §7), which needs real time-of-day/session
# context this scaffold doesn't track. This just stops the worker from generating a new
# notification every tick if the student hasn't looked at the last one yet.
MAX_QUEUED_NOTIFICATIONS = 3
# The continuous background enrichment is now Knowledge Expansion (FEATURES.md), not cross-document
# Connection Discovery: each pass deepens the student's understanding of concepts they're already
# learning, rather than hunting for overlap between separate documents.
KNOWLEDGE_EXPANSION_EVERY_N_TICKS = 12  # with the default 20-minute tick, a few times a day


def _active_users(db) -> list[User]:
    """Users who have used any signed-in device recently. Background work spends LLM calls, so it
    runs only for people who are actually studying — an account left alone stops costing anything,
    and picks up again the next time they open the app."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=get_settings().background_active_days)
    user_ids = {uid for (uid,) in db.query(AuthSession.user_id).filter(AuthSession.last_used_at >= cutoff).all()}
    if not user_ids:
        return []
    return db.query(User).filter(User.id.in_(user_ids)).order_by(User.id).all()


def _for_each_active_user(tick, name: str) -> None:
    """Runs one tick per active user, each in its own session, so one user's failure never skips
    the rest — and never leaves a half-finished transaction for the next user to inherit."""
    db = SessionLocal()
    try:
        users = _active_users(db)
    finally:
        db.close()
    for user in users:
        db = SessionLocal()
        try:
            tick(db, user)
        except Exception as exc:  # noqa: BLE001 - a failed tick must never kill the scheduler process
            logger.error(f"scheduler.{name}_failed", user_id=user.id, error=str(exc))
        finally:
            db.close()


def _run_notification_tick() -> None:
    _for_each_active_user(_notification_tick, "notification_tick")


def _notification_tick(db, user: User) -> None:
    queued_count = (
        db.query(NotificationQueueItem)
        .filter(NotificationQueueItem.user_id == user.id, NotificationQueueItem.status == "queued")
        .count()
    )
    if queued_count >= MAX_QUEUED_NOTIFICATIONS:
        logger.info("scheduler.notification_tick_skipped", reason="queue_full", queued_count=queued_count)
        return

    # One Study Space per tick, least-recently-studied first (NEW_STRUCTURE.MD §18).
    #
    # This used to call the orchestrator with no space at all, so the queued notification was
    # chosen across every subject the student had uploaded — the cross-subject mixing this
    # architecture removes. Generating for *every* space each tick would instead flood the
    # queue, so the tick rotates: the space the student has neglected longest gets this tick's
    # notification, and the rotation covers them all over successive ticks.
    spaces = _active_study_spaces(db, user.id)
    if not spaces:
        logger.info("scheduler.notification_tick_no_spaces")
        return
    target = min(spaces, key=lambda s: (s.last_studied_at is not None, s.last_studied_at or s.uploaded_at))

    notification = asyncio.run(generate_notification(db, user.id, target.id))
    if notification is None:
        logger.info("scheduler.notification_tick_no_candidate", study_space_id=target.id)
    else:
        logger.info(
            "scheduler.notification_tick_generated",
            notification_id=notification.id,
            study_space_id=target.id,
        )


def _active_study_spaces(db, user_id: str) -> list[Document]:
    """Every Study Space a background job is allowed to act on: processed and not deleted.

    Background work is per-space by construction (NEW_STRUCTURE.MD §18) — a job that doesn't know
    which space it belongs to is a job that can mix subjects. Every tick below iterates this."""
    return (
        db.query(Document)
        .filter(Document.user_id == user_id, Document.deleted_at.is_(None), Document.status == "processed")
        .order_by(Document.uploaded_at.asc(), Document.id.asc())  # stable, so ticks are reproducible
        .all()
    )


def _run_pool_warm_tick() -> None:
    """Keep every active study space's opportunity pool topped up, so the first lesson of a session
    is instant even after a long gap. The reactive refill (on serve) handles a session already in
    progress; this handles the space the student hasn't opened yet. Both funnel through the same
    idempotent `refill_study_space_pool`, which no-ops when a pool is already full — so this costs
    nothing but a COUNT per space when there's nothing to do."""
    _for_each_active_user(_pool_warm_tick, "pool_warm_tick")


def _pool_warm_tick(db, user: User) -> None:
    spaces = _active_study_spaces(db, user.id)
    settings = get_settings()
    warmed = 0
    for space in spaces:
        if count_unserved_opportunities(db, user.id, space.id) < settings.opportunity_pool_min:
            refill_study_space_pool(space.id, user.id)  # synchronous: this IS the background job
            warmed += 1
    logger.info("scheduler.pool_warm_tick", user_id=user.id, spaces=len(spaces), warmed=warmed)


def _run_knowledge_expansion_tick() -> None:
    """Deepen each Study Space separately (NEW_STRUCTURE.MD).

    This ran once per user over the whole concept pool, so whichever space happened to hold the
    highest-degree concepts absorbed every pass and the others were never enriched at all — and a
    space's expansions could be chosen against another subject's graph. One pass per space is both
    the isolation fix and the fairness fix: every space gets its own budget."""
    _for_each_active_user(_knowledge_expansion_tick, "knowledge_expansion_tick")


def _knowledge_expansion_tick(db, user: User) -> None:
    for space in _active_study_spaces(db, user.id):
        try:
            _created, metrics = asyncio.run(run_knowledge_expansion(db, user.id, space.id))
            logger.info("scheduler.knowledge_expansion_tick", study_space_id=space.id, **metrics)
        except Exception as exc:  # noqa: BLE001 - one space failing must not skip the rest
            logger.error("scheduler.knowledge_expansion_space_failed", study_space_id=space.id, error=str(exc))


def _make_expansion_countdown():
    """Runs knowledge expansion every Nth notification tick rather than on its own APScheduler
    interval — deliberately simple (one scheduler, one job, a counter) over two independently
    configured jobs, since this worker has exactly one process and no concurrency to coordinate."""
    tick_count = 0

    def tick():
        nonlocal tick_count
        tick_count += 1
        _run_notification_tick()
        # Every tick: cheap (one COUNT per space) and it's what guarantees a cold space still opens
        # instantly. Deliberately more frequent than expansion, which is an expensive LLM pass.
        _run_pool_warm_tick()
        if tick_count % KNOWLEDGE_EXPANSION_EVERY_N_TICKS == 0:
            _run_knowledge_expansion_tick()

    return tick


if __name__ == "__main__":
    settings = get_settings()
    logger.info("worker.started", interval_minutes=settings.scheduler_interval_minutes)

    scheduler = BlockingScheduler()
    first_run = datetime.now(timezone.utc) + timedelta(minutes=settings.scheduler_interval_minutes)
    scheduler.add_job(
        _make_expansion_countdown(),
        "interval",
        minutes=settings.scheduler_interval_minutes,
        start_date=first_run,  # first tick fires after one full interval, not immediately at boot
    )
    scheduler.start()
