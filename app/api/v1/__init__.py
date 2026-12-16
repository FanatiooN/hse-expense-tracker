"""Роутеры API версии 1."""

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    auth,
    categories,
    groups,
    notifications,
    regular_payments,
    transactions,
    users,
    ws,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(groups.router)
api_router.include_router(transactions.router)
api_router.include_router(analytics.router)
api_router.include_router(regular_payments.router)
api_router.include_router(notifications.router)
api_router.include_router(ws.router)
