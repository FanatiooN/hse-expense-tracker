# Expense Tracker API

REST API для учёта личных и семейных доходов и расходов: транзакции с
категориями, общие траты в группах, аналитика, экспорт в CSV и Excel,
напоминания о регулярных платежах в реальном времени и персональные
финансовые рекомендации.

Итоговый проект курса «Язык Python для разработчиков».

## Возможности

- **Регистрация и вход** по JWT: короткоживущий access-токен и refresh-токен
  с ротацией; смена пароля отзывает все сессии.
- **Категории**: системные (общие для всех) и свои; тип категории — доход
  или расход.
- **Транзакции**: CRUD, фильтры по типу, категории, датам и суммам,
  сортировка, пагинация.
- **Группы** (например, семья): общие транзакции видят все участники,
  управляет составом владелец.
- **Аналитика**: доходы, расходы, баланс и норма сбережений; доли по
  категориям; динамика по дням, неделям и месяцам; сводка по группе
  с разбивкой по участникам.
- **Экспорт** транзакций в CSV и XLSX с теми же фильтрами, что у списка.
- **Регулярные платежи** (подписки, аренда, связь): накануне платежа
  приходит уведомление — в WebSocket сразу и в список уведомлений.
- **Рекомендации**: правила (перерасход, норма сбережений, рост категорий,
  крупные траты, правило 50/30/20, доля регулярных платежей) и, по желанию,
  текстовые советы от LLM — OpenAI, OpenRouter или Anthropic.

## Стек

Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async, asyncpg), Alembic,
PostgreSQL 16, Redis 7, Docker Compose, pytest.

## Быстрый старт

Нужен Docker с Compose.

```bash
git clone https://github.com/FanatiooN/hse-expense-tracker.git
cd hse-expense-tracker
cp .env.example .env        # необязательно: без .env подставятся значения по умолчанию
docker compose up --build
```

При первом запуске создаются базы данных, применяются миграции,
добавляются системные категории и демоданные.

- Swagger UI: <http://localhost:8000/docs>
- Проверка работы: <http://localhost:8000/health>

Сервисы:

| Сервис | Назначение |
|---|---|
| `db` | PostgreSQL; при первом старте создаётся и тестовая база `expense_test` |
| `redis` | Redis |
| `app` | API; перед запуском выполняет `alembic upgrade head` и заполняет демоданные |
| `worker` | воркер напоминаний о регулярных платежах |
| `web` | тестовый веб-интерфейс на <http://localhost:3000> |

### Демоданные

Чтобы аналитику и рекомендации можно было посмотреть сразу, при первом
запуске в пустую базу добавляются два пользователя. Пароль у обоих — `demo12345`.

| Логин | Кто | Что посмотреть |
|---|---|---|
| `anna` | Анна, владелец группы «Семья» | полгода доходов и расходов, своя категория «Спорт», рекомендации (в текущем месяце выросли траты на кафе), регулярные платежи |
| `boris` | Борис, участник группы | общие траты семьи: аренда, коммунальные услуги, продукты |

Регулярный платёж «Музыка» у `anna` назначен на завтра, поэтому вскоре после
запуска воркер пришлёт напоминание: оно появится в `GET /api/v1/notifications`
и в WebSocket.

Демоданные добавляются один раз: если пользователь `anna` уже есть, скрипт
ничего не делает. Чтобы запустить проект с пустой базой, укажите в `.env`
`DEMO_DATA=false` до первого запуска. Скрипт: [`app/demo.py`](app/demo.py).

## Тестовый веб-интерфейс

Вместе со стеком поднимается сервис `web` (nginx) с веб-интерфейсом для ручной
проверки API: <http://localhost:3000>. Войдите как `anna` с паролем `demo12345`,
чтобы сразу увидеть графики, рекомендации и группу.

Интерфейс написан на HTML, CSS и JavaScript без сборки и зависимостей
(`frontend/`). nginx отдаёт статические файлы и проксирует `/api/` и
WebSocket на сервис `app`, поэтому CORS не нужен.

Что можно проверить:

- регистрацию, вход, автоматическое обновление access-токена, выход;
- обзор: доходы, расходы, баланс, норму сбережений, структуру по категориям,
  динамику по дням, неделям и месяцам, рекомендации;
- транзакции: создание, изменение, удаление, все фильтры, сортировку,
  пагинацию, экспорт в CSV и Excel;
- свои категории и ошибки API (например, 409 при дубле);
- группы: участников, общие транзакции, аналитику группы;
- регулярные платежи: если создать платёж с датой «сегодня», через несколько
  секунд воркер пришлёт напоминание — оно всплывёт в интерфейсе по WebSocket;
- уведомления и профиль, смену пароля.

Сообщения об ошибках API интерфейс переводит на русский; незнакомые показывает как есть.

## Примеры запросов

```bash
# регистрация
curl -X POST localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"first_name": "Иван", "last_name": "Петров", "login": "ivan", "password": "secret123"}'

# вход: возвращает access_token и refresh_token
curl -X POST localhost:8000/api/v1/auth/login -d 'username=ivan&password=secret123'

TOKEN=<access_token из ответа>

# категории (системные и свои)
curl localhost:8000/api/v1/categories -H "Authorization: Bearer $TOKEN"

# транзакция: тип (доход или расход) определяется категорией
curl -X POST localhost:8000/api/v1/transactions \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title": "Продукты на неделю", "amount": "2500.50", "date": "2026-12-15", "category_id": 2}'

# расходы за декабрь, самые крупные первыми
curl "localhost:8000/api/v1/transactions?kind=expense&date_from=2026-12-01&date_to=2026-12-31&sort=-amount" \
  -H "Authorization: Bearer $TOKEN"

# аналитика за текущий месяц и рекомендации
curl localhost:8000/api/v1/analytics/summary -H "Authorization: Bearer $TOKEN"
curl localhost:8000/api/v1/analytics/by-category -H "Authorization: Bearer $TOKEN"
curl localhost:8000/api/v1/analytics/recommendations -H "Authorization: Bearer $TOKEN"

# экспорт в Excel
curl "localhost:8000/api/v1/transactions/export?format=xlsx" \
  -H "Authorization: Bearer $TOKEN" -o transactions.xlsx
```

Уведомления в реальном времени: WebSocket
`ws://localhost:8000/api/v1/ws/notifications?token=<access_token>`.

## Модель данных

Семь таблиц в PostgreSQL. Схема создаётся миграциями Alembic
([`alembic/versions`](alembic/versions)).

```mermaid
erDiagram
    users ||--o{ categories : "свои категории"
    users ||--o{ transactions : "автор"
    users ||--o{ group_members : "состоит в"
    groups ||--o{ group_members : "участники"
    groups ||--o{ transactions : "общие траты"
    categories ||--o{ transactions : "категория"
    categories ||--o{ regular_payments : "категория"
    users ||--o{ regular_payments : "платит"
    users ||--o{ notifications : "получает"
    regular_payments |o--o{ notifications : "напоминание о"

    users {
        int id PK
        string first_name
        string last_name
        string login UK
        string password_hash
        datetime created_at
    }
    categories {
        int id PK
        string name
        string kind "income или expense"
        int user_id FK "NULL у системных"
    }
    groups {
        int id PK
        string name
        datetime created_at
    }
    group_members {
        int group_id PK, FK
        int user_id PK, FK
        string role "owner или member"
        datetime joined_at
    }
    transactions {
        int id PK
        int user_id FK
        int category_id FK
        int group_id FK "NULL у личных"
        string title
        numeric amount "больше 0"
        date date
        datetime created_at
    }
    regular_payments {
        int id PK
        int user_id FK
        int category_id FK
        string title
        numeric amount "больше 0"
        string period "weekly или monthly"
        date next_date
        bool is_active
        datetime created_at
    }
    notifications {
        int id PK
        int user_id FK
        int regular_payment_id FK "NULL после удаления платежа"
        string message
        bool is_read
        datetime created_at
    }
```

Схема в третьей нормальной форме: у каждой таблицы простой или составной
ключ, все остальные поля зависят только от него, транзитивных зависимостей нет.

- **Тип транзакции (доход или расход) хранится в категории**, а не в транзакции.
  Тип однозначно определяется категорией, и колонка `transactions.kind` дала бы
  транзитивную зависимость `id → category_id → kind`. В ответах API поле `kind`
  у транзакции есть, оно берётся из категории.
- **Группа и пользователи** связаны многие-ко-многим через `group_members`,
  роль участника хранится в связи, а не в группе или пользователе.
- **Личные и общие транзакции** лежат в одной таблице: `group_id IS NULL` —
  личная, иначе общая для группы.
- **Системные категории** — строки с `user_id IS NULL`. Уникальность имени
  проверяет частичный индекс, потому что `UNIQUE` не сравнивает `NULL`.
- **Деньги** хранятся в `NUMERIC(12,2)` с проверкой `amount > 0`.
- **Refresh-токены и таймеры** живут в Redis, а не в БД (см. «Зачем Redis»).

Подробнее о решениях — в [`docs/design.md`](docs/design.md).

## Основные эндпоинты

Все пути начинаются с `/api/v1`; полное описание — в Swagger.

| Раздел | Эндпоинты |
|---|---|
| Аутентификация | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/change-password` |
| Профиль | `GET`, `PATCH /users/me` |
| Категории | `GET`, `POST /categories`; `PATCH`, `DELETE /categories/{id}` |
| Группы | `/groups`, `/groups/{id}`, `/groups/{id}/members`, `/groups/{id}/analytics` |
| Транзакции | `/transactions`, `/transactions/{id}`, `GET /transactions/export?format=csv\|xlsx` |
| Аналитика | `GET /analytics/summary`, `/analytics/by-category`, `/analytics/by-period`, `/analytics/recommendations` |
| Регулярные платежи | `/regular-payments`, `/regular-payments/{id}` |
| Уведомления | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, WS `/ws/notifications` |

Ошибки возвращаются в формате FastAPI `{"detail": ...}`: 401 — нет или
неверный токен, 403 — действие доступно только владельцу, 404 — ресурс не
найден или чужой, 409 — конфликт (логин занят, категория используется),
422 — неверные входные данные.

## Зачем Redis

- **Refresh-токены**: белый список с TTL. Каждый refresh-токен одноразовый,
  при смене пароля отзываются все токены пользователя.
- **Таймеры**: напоминания хранятся в отсортированном множестве `reminders`
  (score — время срабатывания). Воркер забирает наступившие элементы через
  атомарный `ZREM`, поэтому даже несколько воркеров не отправят одно
  напоминание дважды. При старте воркер восстанавливает таймеры из БД.
- **Pub/sub**: воркер публикует уведомление в канал `notifications:{user_id}`,
  WebSocket-эндпоинт пересылает его клиенту. Уведомление сохраняется и в БД,
  так что офлайн-клиент увидит его в `GET /notifications`.
- **Кэш** ответов LLM на час, чтобы не платить за одинаковые запросы.

## Рекомендации и LLM

Рекомендации по правилам работают всегда. Текстовые советы от модели
включаются переменными окружения в `.env`:

| `LLM_PROVIDER` | Что нужно указать |
|---|---|
| `none` (по умолчанию) | ничего, советы собираются из правил |
| `openai` | `LLM_API_KEY`, `LLM_MODEL`; `LLM_BASE_URL` — для совместимых API (Ollama, LM Studio) |
| `openrouter` | `LLM_API_KEY`, `LLM_MODEL` в формате `провайдер/модель` |
| `anthropic` | `LLM_API_KEY`; `LLM_MODEL` необязателен (по умолчанию `claude-opus-5-5`) |

В модель передаются только агрегированные суммы, без логинов и названий
транзакций. Если LLM недоступен, не отвечает за `LLM_TIMEOUT_SECONDS` или
отказывается отвечать, API возвращает советы по правилам (`source: "rules"`).

## Тесты

```bash
# функциональные и модульные тесты с отчётом о покрытии (порог 90%)
docker compose --profile test run --rm tests

# сквозной тест против запущенного стека (сначала docker compose up -d)
docker compose --profile test run --rm e2e

# линтер и форматирование (PEP 8: строки до 79 символов)
docker compose --profile test run --rm --no-deps tests ruff check .
docker compose --profile test run --rm --no-deps tests ruff format --check .
```

Тесты работают с настоящими PostgreSQL (отдельная база `expense_test`) и
Redis (база 15). Покрытие — около 99%. E2E-тест проходит основной сценарий
по HTTP и WebSocket: регистрация, группа, транзакции, аналитика,
напоминание от воркера, экспорт, обновление токена и смена пароля.

На каждый push и pull request GitHub Actions запускает те же команды:
линтер, тесты с покрытием и E2E-тест против поднятого стека
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Структура проекта

```
app/
├── api/            # роутеры и зависимости (текущий пользователь, сессия БД, Redis)
├── core/           # настройки, безопасность (JWT, bcrypt), ошибки
├── db/             # движок и сессии SQLAlchemy
├── models/         # ORM-модели
├── schemas/        # Pydantic-схемы запросов и ответов
├── services/       # бизнес-логика, правила доступа, аналитика, рекомендации, LLM
├── demo.py         # демоданные для первого запуска
├── main.py         # сборка приложения
└── worker.py       # воркер напоминаний
alembic/            # миграции: схема и системные категории
tests/              # функциональные и модульные тесты
examples/           # E2E-тест
frontend/           # тестовый веб-интерфейс (HTML, CSS, JS) и конфиг nginx
docs/design.md      # проектная документация: модель данных, API, решения
.github/workflows/  # CI: линтер, тесты, E2E
```

## Безопасность

- Пароли хранятся как bcrypt-хеш.
- Все запросы к БД строятся через SQLAlchemy с параметрами — SQL-инъекции
  исключены; сортировка выбирается только из фиксированного списка полей.
- Входные данные проверяются Pydantic: суммы положительные, с двумя знаками
  после запятой, даты и диапазоны корректные. Идентификаторы и границы сумм
  не выходят за пределы колонок БД: такие значения дают 422, а не 500.
- Чужие ресурсы недоступны: на них API отвечает 404, не раскрывая, что
  ресурс существует.
