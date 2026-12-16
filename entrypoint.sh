#!/bin/sh
# Применяет миграции и запускает API. На первом запуске создаёт все таблицы.
set -e
alembic upgrade head
# демоданные для показа (python -m app.demo); в рабочей среде задайте DEMO_DATA=false
if [ "$DEMO_DATA" = "true" ]; then
    python -m app.demo
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
