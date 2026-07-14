from pathlib import Path

import structlog
from fastapi import FastAPI, Response
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.api.v1.router import api_router
from app.config import get_settings
from app.db.base import engine

logger = structlog.get_logger()

STATIC_DIR = Path(__file__).parent / "static"
APP_VERSION = "0.5.0"  # bumped for FINAL_STEP_PRODUCT_EXPERIENCE.md's Teacher Agent/notification/dashboard additions


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Anki — AI Learning Companion", version=APP_VERSION)

    @app.get("/health")
    async def health() -> dict:
        """Liveness: is the process up at all? Deliberately checks nothing external — a
        dependency outage shouldn't make an orchestrator kill and restart a healthy process."""
        return {"status": "ok", "env": settings.app_env, "version": APP_VERSION}

    @app.get("/ready")
    async def ready(response: Response) -> dict:
        """Readiness: can this instance actually serve traffic right now? Checks the one
        dependency every request needs (the DB) — distinct from /health on purpose (Part 8)."""
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return {"status": "ready"}
        except Exception as exc:  # noqa: BLE001 - readiness probes report, never crash the request
            # Logged with full detail server-side; the public response stays generic — this
            # endpoint has no auth, and raw exception text can leak internal connection details
            # (file paths, DSNs) to anyone who can reach it (Part 10 review finding).
            logger.error("readiness_check.failed", error=str(exc))
            response.status_code = 503
            return {"status": "not_ready"}

    @app.get("/dashboard")
    async def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "dashboard.html")

    app.include_router(api_router)
    return app


app = create_app()
