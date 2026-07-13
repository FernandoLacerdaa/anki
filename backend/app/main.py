from fastapi import FastAPI

from app.api.v1.router import api_router
from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Anki — AI Learning Companion", version="0.1.0")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "env": settings.app_env}

    app.include_router(api_router)
    return app


app = create_app()
