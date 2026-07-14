from fastapi import APIRouter

from app.api.v1 import concepts, connections, dashboard, documents, insights, learning, notifications, reviews

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(documents.router)
api_router.include_router(concepts.router)
api_router.include_router(insights.router)
api_router.include_router(reviews.router)
api_router.include_router(learning.router)
api_router.include_router(connections.router)
api_router.include_router(notifications.router)
api_router.include_router(dashboard.router)
