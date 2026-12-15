#!/bin/sh
# Применяет миграции и запускает API. На первом запуске создаёт все таблицы.
set -e
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
