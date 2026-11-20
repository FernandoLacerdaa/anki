from pathlib import Path

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.v1.router import api_router
from app.web.pages import router as pages_router
from app.config import get_settings
from app.db.base import engine

logger = structlog.get_logger()

STATIC_DIR = Path(__file__).parent / "static"
APP_VERSION = "0.5.0"  # bumped for FINAL_STEP_PRODUCT_EXPERIENCE.md's Teacher Agent/notification/dashboard additions


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Palmful — AI Learning Companion", version=APP_VERSION)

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

    # `no-cache` makes the browser revalidate on every load (a cheap 304 when nothing changed)
    # instead of heuristically reusing a stale copy. Without it, an updated page could keep showing
    # its previous version — a fix to the dashboard went unseen for exactly this reason.
    _REVALIDATE = {"Cache-Control": "no-cache"}

    @app.get("/dashboard")
    async def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "dashboard.html", headers=_REVALIDATE)

    @app.get("/upload")
    async def upload_page() -> FileResponse:
        """Drag-and-drop upload UI over POST /api/v1/documents. The only way into the system
        was a hand-written multipart request: the Android companion app owns this job in the
        design, but it has never been built, which left no usable upload path at all."""
        return FileResponse(STATIC_DIR / "upload.html", headers=_REVALIDATE)

    @app.get("/auth.js")
    async def auth_script() -> FileResponse:
        """Sign-in for the two pages above: adds the saved token to their API calls and shows a
        sign-in card when there isn't one (see static/auth.js)."""
        return FileResponse(STATIC_DIR / "auth.js", media_type="text/javascript", headers=_REVALIDATE)

    @app.exception_handler(OperationalError)
    async def operational_error_handler(_request: Request, exc: OperationalError) -> JSONResponse:
        """Database contention is a retry-able condition, not a bug in the caller's request.

        SQLite serialises writes, so a long-running background write (ingestion) can push a
        concurrent request past the busy timeout. That surfaced as an unhandled 500 whose body
        was Starlette's plain-text "Internal Server Error" — which any client calling
        `response.json()` then failed to parse, reporting a JSON syntax error instead of the
        real problem. 503 + Retry-After says what actually happened and that retrying is sane.
        """
        message = str(exc.orig) if exc.orig else str(exc)
        is_locked = "locked" in message.lower() or "busy" in message.lower()
        logger.error("db.operational_error", error=message, locked=is_locked)
        if is_locked:
            return JSONResponse(
                status_code=503,
                content={"detail": "The database is busy processing another document. Please retry shortly."},
                headers={"Retry-After": "5"},
            )
        return JSONResponse(status_code=500, content={"detail": "A database error prevented this request."})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        """Guarantees every error from this API is JSON. Starlette's default 500 is plain text,
        so a browser client doing `response.json()` reports a parse error rather than the
        failure. The detail stays generic — exception text can leak
        connection strings and file paths (the same reasoning as /ready)."""
        logger.error("request.unhandled_exception", error=str(exc), error_type=type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    app.include_router(api_router)
    app.include_router(pages_router)
    return app


app = create_app()
