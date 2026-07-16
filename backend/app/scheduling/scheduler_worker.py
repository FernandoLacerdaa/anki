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
from app.core.default_user import get_or_create_default_user
from app.db.base import SessionLocal
from app.db.models import NotificationQueueItem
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


def _run_notification_tick() -> None:
    db = SessionLocal()
    try:
        user = get_or_create_default_user(db)
        queued_count = (
            db.query(NotificationQueueItem)
            .filter(NotificationQueueItem.user_id == user.id, NotificationQueueItem.status == "queued")
            .count()
        )
        if queued_count >= MAX_QUEUED_NOTIFICATIONS:
            logger.info("scheduler.notification_tick_skipped", reason="queue_full", queued_count=queued_count)
            return

        notification = asyncio.run(generate_notification(db, user.id))
        if notification is None:
            logger.info("scheduler.notification_tick_no_candidate")
        else:
            logger.info("scheduler.notification_tick_generated", notification_id=notification.id)
    except Exception as exc:  # noqa: BLE001 - a failed tick must never kill the scheduler process
        logger.error("scheduler.notification_tick_failed", error=str(exc))
    finally:
        db.close()


def _run_knowledge_expansion_tick() -> None:
    db = SessionLocal()
    try:
        user = get_or_create_default_user(db)
        _created, metrics = asyncio.run(run_knowledge_expansion(db, user.id))
        logger.info("scheduler.knowledge_expansion_tick", **metrics)
    except Exception as exc:  # noqa: BLE001 - same rationale as above
        logger.error("scheduler.knowledge_expansion_tick_failed", error=str(exc))
    finally:
        db.close()


def _make_expansion_countdown():
    """Runs knowledge expansion every Nth notification tick rather than on its own APScheduler
    interval — deliberately simple (one scheduler, one job, a counter) over two independently
    configured jobs, since this worker has exactly one process and no concurrency to coordinate."""
    tick_count = 0

    def tick():
        nonlocal tick_count
        tick_count += 1
        _run_notification_tick()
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
