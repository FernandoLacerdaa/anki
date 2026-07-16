from fastapi import APIRouter

from app.api.v1 import (
    concepts,
    connections,
    dashboard,
    documents,
    expansions,
    insights,
    learning,
    notifications,
    reviews,
    study_spaces,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(documents.router)
# Study Spaces (IMPROVEMENTS.md) — the library-first view over documents, with AI metadata,
# scoped teaching, and safe deletion. `/documents` stays for upload + the Android history screen.
api_router.include_router(study_spaces.router)
api_router.include_router(concepts.router)
api_router.include_router(insights.router)
api_router.include_router(reviews.router)
api_router.include_router(learning.router)
# Superseded by /expansions (FEATURES.md), retired from the automatic loop but kept reachable for
# the rare case of a deliberately-requested cross-document connection.
api_router.include_router(connections.router)
api_router.include_router(expansions.router)
api_router.include_router(notifications.router)
api_router.include_router(dashboard.router)
