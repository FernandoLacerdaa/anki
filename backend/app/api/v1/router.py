from fastapi import APIRouter

from app.api.v1 import (
    achievements,
    concepts,
    documents,
    folders,
    expansions,
    insights,
    notifications,
    reviews,
    streak,
    study_spaces,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(documents.router)
# Study Spaces (IMPROVEMENTS.md) — the library-first view over documents, with AI metadata,
# scoped teaching, and safe deletion. `/documents` stays for upload + the Android history screen.
api_router.include_router(folders.router)
api_router.include_router(study_spaces.router)
api_router.include_router(concepts.router)
api_router.include_router(insights.router)
api_router.include_router(reviews.router)
api_router.include_router(streak.router)
api_router.include_router(achievements.router)
api_router.include_router(expansions.router)
api_router.include_router(notifications.router)
