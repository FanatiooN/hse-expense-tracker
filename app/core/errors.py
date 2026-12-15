"""Исключения бизнес-логики, которые превращаются в HTTP-ответы."""


class AppError(Exception):
    """Базовая ошибка приложения с HTTP-кодом."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class UnauthorizedError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class BadRequestError(AppError):
    """Данные прошли схему, но нарушают бизнес-правило."""

    status_code = 422
