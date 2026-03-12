# 🚀 Запуск SWGOH Bot локально в Docker

## Что понадобится
- Docker Desktop (запущен)
- Telegram Bot Token — получить у [@BotFather](https://t.me/BotFather)
- OpenAI API Key — [platform.openai.com](https://platform.openai.com/api-keys)

---

## Шаг 1 — Создай `.env` файл

В корне проекта (рядом с `docker-compose.yml`):

```bash
cp .env.example .env
```

Открой `.env` и заполни два обязательных поля:

```env
BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
OPENAI_API_KEY=sk-proj-...

# Остальное можно не трогать — значения по умолчанию подойдут
DATABASE_URL=postgresql+asyncpg://postgres:password@db:5432/swgoh_bot
LOG_LEVEL=INFO
```

> ⚠️ `DATABASE_URL` в `.env` должен содержать `@db:` (имя сервиса Docker),
> а не `@localhost:` — это важно для связи контейнеров между собой.

---

## Шаг 2 — Собери и запусти

```bash
docker-compose up --build
```

Что происходит при первом запуске:
1. Docker скачивает образ `postgres:16-alpine`
2. Docker собирает образ бота (`pip install -r requirements.txt`)
3. Поднимается контейнер `db` (PostgreSQL)
4. Бот ждёт пока БД будет готова (healthcheck)
5. Бот стартует и **автоматически создаёт таблицы** (`create_tables()` в `main.py`)
6. В логах появится: `Database initialized` → `Bot starting...`

---

## Шаг 3 — Проверь что всё работает

В отдельном терминале:

```bash
# Посмотреть статус контейнеров
docker-compose ps

# Должно быть примерно так:
# NAME             STATUS          PORTS
# swgoh_bot-db-1   Up (healthy)    0.0.0.0:5432->5432/tcp
# swgoh_bot-bot-1  Up              
```

Открой Telegram, найди своего бота и нажми `/start` — должно прийти приветствие.

---

## Шаг 4 — Проверь таблицы в БД (опционально)

```bash
# Подключиться к PostgreSQL внутри контейнера
docker-compose exec db psql -U postgres -d swgoh_bot

# Внутри psql:
\dt                          # список таблиц
SELECT * FROM users;         # пользователи
SELECT ally_code, gp, game_stage FROM swgoh_profiles;  # профили
\q                           # выйти
```

---

## Полезные команды

```bash
# Запустить в фоне (detached)
docker-compose up --build -d

# Смотреть логи бота в реальном времени
docker-compose logs -f bot

# Смотреть логи БД
docker-compose logs -f db

# Остановить всё
docker-compose down

# Остановить и удалить данные БД (полный сброс)
docker-compose down -v

# Пересобрать только бота (после изменений в коде)
docker-compose up --build bot
```

---

## Если что-то пошло не так

**Бот не стартует — ошибка подключения к БД:**
```
connection refused / could not connect to server
```
Подожди 10-15 секунд — PostgreSQL стартует дольше бота. Docker healthcheck должен это решить автоматически, но иногда нужно перезапустить:
```bash
docker-compose restart bot
```

**`BOT_TOKEN` не найден:**
```
ValidationError: BOT_TOKEN field required
```
Проверь что файл `.env` существует и токен в нём без кавычек и пробелов.

**Порт 5432 уже занят:**
```
Bind for 0.0.0.0:5432 failed: port is already allocated
```
Значит на Mac уже запущен локальный PostgreSQL. Измени проброс порта в `docker-compose.yml`:
```yaml
ports:
  - "5433:5432"   # меняем только внешний порт
```

**После изменений в коде бот не обновился:**
```bash
docker-compose up --build bot   # пересборка образа
```
