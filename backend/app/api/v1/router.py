from fastapi import APIRouter, Depends

from app.accounts.deps import get_current_session
from app.api.v1 import (
    account,
    achievements,
    auth,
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

# The only routes reachable signed out: sign-up, sign-in, and the watch's pairing calls (each of
# which guards itself — see app/api/v1/auth.py).
api_router.include_router(auth.router)

# Everything else requires a signed-in device, declared once here as well as by each route's own
# `get_current_user`: a route added later without one is still not public. FastAPI resolves the
# session once per request, so the double declaration costs nothing.
signed_in = APIRouter(dependencies=[Depends(get_current_session)])
signed_in.include_router(account.router)
signed_in.include_router(documents.router)
# Study Spaces (IMPROVEMENTS.md) — the library-first view over documents, with AI metadata,
# scoped teaching, and safe deletion. `/documents` stays for upload + the Android history screen.
signed_in.include_router(folders.router)
signed_in.include_router(study_spaces.router)
signed_in.include_router(concepts.router)
signed_in.include_router(insights.router)
signed_in.include_router(reviews.router)
signed_in.include_router(streak.router)
signed_in.include_router(achievements.router)
signed_in.include_router(expansions.router)
signed_in.include_router(notifications.router)
api_router.include_router(signed_in)
