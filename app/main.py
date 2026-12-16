"""Точка входа API."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import AppError, UnauthorizedError
from app.core.redis import create_redis
from app.services.llm.factory import get_llm_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Открывает подключение к Redis и создаёт клиента LLM на время работы приложения."""
    settings = get_settings()
    app.state.redis = create_redis(settings.redis_url)
    app.state.llm = get_llm_client(settings)
    yield
    await app.state.redis.aclose()


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Превращает ошибку бизнес-логики в ответ того же формата, что у FastAPI."""
    headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, UnauthorizedError) else None
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)


async def data_error_handler(request: Request, exc: DataError) -> JSONResponse:
    """Значение прошло схему, но не подошло базе (например, вышло за пределы колонки).

    Это ошибка входных данных, а не сервера, поэтому отвечаем 422 вместо 500.
    """
    return JSONResponse({"detail": "Invalid input data"}, status_code=422)


def create_app() -> FastAPI:
    """Собирает приложение: роутеры, обработчики ошибок, жизненный цикл."""
    app = FastAPI(
        title="Expense Tracker API",
        description="Учёт личных и семейных доходов и расходов",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(DataError, data_error_handler)
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["service"])
    async def health() -> dict[str, str]:
        """Проверка, что сервис запущен."""
        return {"status": "ok"}

    return app


app = create_app()
