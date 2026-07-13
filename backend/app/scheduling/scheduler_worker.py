"""Background worker process entrypoint.

Placeholder for the MVP scaffold: the ingestion pipeline and the "what's most valuable right
now" scorer (see docs/design-doc.md §7-9) aren't implemented yet, so this just keeps the
worker container alive and logs a heartbeat. Real job scheduling (APScheduler) gets wired in
once the pipeline modules exist.
"""

import time

import structlog

logger = structlog.get_logger()

if __name__ == "__main__":
    logger.info("worker.started", note="pipeline/scoring not yet implemented")
    while True:
        time.sleep(60)
        logger.info("worker.heartbeat")
