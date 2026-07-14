import time
from contextlib import contextmanager

import structlog

logger = structlog.get_logger()


@contextmanager
def timed_stage(stage_name: str, **context):
    """Every pipeline stage should be observable: logs start/completion/failure with duration."""
    log = logger.bind(stage=stage_name, **context)
    start = time.monotonic()
    log.info("stage.started")
    try:
        yield log
    except Exception as exc:
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        log.error("stage.failed", duration_ms=duration_ms, error=str(exc))
        raise
    else:
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        log.info("stage.completed", duration_ms=duration_ms)
