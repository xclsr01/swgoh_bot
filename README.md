# 🤖 SWGOH AI Прожарка Бот

Telegram бот для анализа аккаунтов Star Wars: Galaxy of Heroes с AI-рекомендациями.

## 🏗️ Архитектура

```
swgoh_bot/
├── bot/
│   ├── config.py              # Pydantic settings
│   ├── main.py                # Точка входа, инициализация
│   ├── middleware.py          # SQLAlchemy session middleware
│   ├── handlers/
│   │   ├── start.py           # /start — приветствие, создание юзера
│   │   ├── ally_code.py       # Обработка и валидация ally code
│   │   ├── preferences.py     # Пожелания + полный пайплайн анализа
│   │   └── callbacks.py       # Inline кнопки (refresh, detail)
│   ├── services/
│   │   ├── scraper.py         # Парсинг swgoh.gg (aiohttp + BS4)
│   │   ├── db_service.py      # CRUD операции (User, SwgohProfile)
│   │   └── ai_analyzer.py     # ChatGPT анализ (OpenAI async)
│   ├── models/
│   │   ├── user.py            # SQLAlchemy: таблица users
│   │   └── swgoh_profile.py   # SQLAlchemy: таблица swgoh_profiles
│   ├── keyboards/main.py      # ReplyKeyboard и InlineKeyboard
│   ├── states/user_states.py  # FSM состояния (aiogram 3)
│   └── db/database.py         # Async engine, session factory
└── tests/
    ├── conftest.py             # Фикстуры (in-memory SQLite)
    ├── test_scraper.py         # Тесты скрапера (pytest-asyncio)
    ├── test_scraper_standalone.py  # Standalone тесты (только bs4)
    ├── test_db_service.py      # Тесты БД сервисов
    ├── test_ai_analyzer.py     # Тесты AI анализатора (mock OpenAI)
    └── test_handlers.py        # Тесты хэндлеров (mock aiogram)
```

## 🚀 Быстрый старт

### 1. Клонируй и настрой окружение

```bash
git clone <repo>
cd swgoh_bot
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Заполни .env

```bash
cp .env.example .env
# Отредактируй .env:
# BOT_TOKEN=<твой токен от @BotFather>
# OPENAI_API_KEY=<OpenAI API ключ>
# DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/swgoh_bot
```

### 3. Запуск через Docker Compose (рекомендуется)

```bash
docker-compose up -d
```

### 4. Или запуск локально (нужен PostgreSQL)

```bash
# Запусти PostgreSQL, затем:
python -m bot.main
```

## 🧪 Тесты

**Docker для тестов не нужен** — все тесты используют моки и SQLite in-memory.

```bash
# 1. Установить все зависимости
pip install -r requirements.txt

# 2. Запустить тесты — реальные токены и БД НЕ нужны
pytest tests/
pytest tests/ -v                     # verbose
pytest tests/test_scraper.py -v      # отдельный модуль

# Через make:
make install && make test
make test-cov   # с покрытием кода
```

> **Почему токены не нужны:**  
>  прописывает фейковые  и  в   
> **до** любого , поэтому  не падает.  
> Репозиторий тестируется на SQLite in-memory через .  
> Все HTTP и OpenAI вызовы замоканы через .

## 📊 База данных

### Таблица `users`
| Поле | Тип | Описание |
|------|-----|----------|
| id | BigInteger PK | Telegram user ID |
| username | String | @username |
| first_name | String | Имя |
| last_name | String | Фамилия |
| is_premium | Boolean | Telegram Premium |
| ally_code | String | SWGOH ally code |
| created_at | DateTime | Дата регистрации |

### Таблица `swgoh_profiles`
| Поле | Тип | Описание |
|------|-----|----------|
| id | BigInt PK | Auto-generated |
| ally_code | String UNIQUE | Ally code (9 цифр) |
| player_name | String | Имя в игре |
| gp | Integer | Galactic Power |
| gp_characters | Integer | GP персонажей |
| gp_ships | Integer | GP флота |
| characters | Integer | Кол-во персонажей |
| ships | Integer | Кол-во кораблей |
| zetas | Integer | Кол-во зет |
| omicrons | Integer | Кол-во омикронов |
| datacrons | Integer | Кол-во датакронов |
| total_relics | Integer | Всего реликтов |
| relic_low | Integer | R1-R5 |
| relic_high | Integer | R6+ |
| squad_rank | Integer | Ранг арены |
| fleet_rank | Integer | Ранг флота |
| skill_rating | Integer | Skill rating |
| top_chars | String | Топ-10 персонажей |
| top_ships | String | Топ-5 кораблей |
| game_stage | String | early/mid/late |
| legends | String | Открытые легенды |

## 🔄 Пайплайн анализа

```
/start → Создание User в БД → Запрос ally code
  → Валидация кода → Запрос пожеланий
  → [Параллельно] GET profile + GET characters + GET ships
  → Парсинг HTML → SwgohAccountData
  → Upsert в swgoh_profiles (только если изменился GP)
  → OpenAI GPT-4o анализ (SYSTEM prompt + детальный user prompt)
  → Форматирование и отправка (~3000 токенов анализа)
```

## ⚙️ Конфигурация

| Переменная | Описание |
|------------|----------|
| `BOT_TOKEN` | Telegram Bot Token |
| `OPENAI_API_KEY` | OpenAI API Key |
| `DATABASE_URL` | PostgreSQL connection string |
| `ADMIN_IDS` | ID администраторов через запятую |
| `LOG_LEVEL` | INFO/DEBUG/WARNING |

## 🎮 User Flow

```
Юзер: /start
Бот: "Здравствуй гохер! ... Пришли ally code:"

Юзер: "123-456-789"
Бот: "🔍 Сканирую... [анализирует] ... Пиши пожелания или нажми 'доверяю'"

Юзер: "хочу собрать Executor"  /  "я доверяю твоему выбору, мастер"
Бот: [параллельный парсинг 3 страниц] → [GPT-4o анализ] →
     📊 Статистика + 🤖 Детальные рекомендации по флоту, легендам, реликтам, модам
     [кнопки: 🔄 Обновить | 📊 Детали | 🚀 Новый анализ]
```
