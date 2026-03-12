"""
Shared pytest fixtures.

Тесты не требуют ни Docker, ни реальной БД, ни токенов:
- Env-переменные подставляются здесь до любых импортов бота
- БД = SQLite в памяти через aiosqlite
- Внешние HTTP/OpenAI вызовы замокированы в каждом тест-файле
"""
import os

# ── Подставляем фейковые env-переменные ДО импорта bot.config ──────────────
# settings = Settings() вызывается на уровне модуля, поэтому переменные
# должны быть в os.environ до первого import чего-либо из bot.*
os.environ.setdefault("BOT_TOKEN", "1234567890:test_token_placeholder")
os.environ.setdefault("OPENAI_API_KEY", "sk-test-placeholder")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
# ────────────────────────────────────────────────────────────────────────────

import pytest
from unittest.mock import AsyncMock


@pytest.fixture
async def db_session():
    """In-memory SQLite сессия — без Postgres, без Docker."""
    # Ленивый импорт: SQLAlchemy нужен только тестам репозитория,
    # остальные тест-файлы грузят conftest без этой зависимости
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy.pool import StaticPool
    from bot.db.models import Base

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def mock_http_session():
    """Мок httpx.AsyncClient — чтобы тесты не делали реальных HTTP запросов."""
    return AsyncMock()


# ── Вспомогательная фабрика данных аккаунта для тестов ─────────────────────

def make_scraped_profile(ally_code="123456789", gp=3_000_000, **kwargs):
    """Создаёт ScrapedProfile с разумными дефолтами для тестов."""
    from bot.services.scraper import ScrapedProfile

    profile = ScrapedProfile(ally_code=ally_code)
    profile.player_name = kwargs.get("player_name", "TestPlayer")
    profile.gp = gp
    profile.gp_chars = kwargs.get("gp_chars", int(gp * 0.7))
    profile.gp_ships = kwargs.get("gp_ships", int(gp * 0.3))
    profile.characters = kwargs.get("characters", 150)
    profile.ships = kwargs.get("ships", 50)
    profile.zetas = kwargs.get("zetas", 20)
    profile.omicrons = kwargs.get("omicrons", 5)
    profile.datacrons = kwargs.get("datacrons", 10)
    profile.total_relics = kwargs.get("total_relics", 30)
    profile.relic_low = kwargs.get("relic_low", 20)
    profile.relic_high = kwargs.get("relic_high", 10)
    profile.squad_rank = kwargs.get("squad_rank", 100)
    profile.fleet_rank = kwargs.get("fleet_rank", 50)
    profile.skill_rating = kwargs.get("skill_rating", 8000)
    profile.top_chars = kwargs.get("top_chars", ["GL Rey", "Darth Revan"])
    profile.top_ships = kwargs.get("top_ships", ["Executor"])
    profile.legends_unlocked = kwargs.get("legends_unlocked", [])
    profile.char_details = kwargs.get("char_details", [])
    profile.ship_details = kwargs.get("ship_details", [])
    return profile

# ── Фабрика SwgohAccountData (используется в test_ai_analyzer, test_db_service) ─

def make_account_data(ally_code="123456789", gp=3_000_000, **kwargs):
    """Создаёт SwgohAccountData с разумными дефолтами для тестов."""
    from bot.services.scraper import SwgohAccountData, CharacterData, ShipData

    data = SwgohAccountData(
        ally_code=ally_code,
        player_name=kwargs.get("player_name", "TestPlayer"),
        gp=gp,
        gp_characters=kwargs.get("gp_characters", int(gp * 0.7)),
        gp_ships=kwargs.get("gp_ships", int(gp * 0.3)),
        squad_rank=kwargs.get("squad_rank", 100),
        fleet_rank=kwargs.get("fleet_rank", 50),
        skill_rating=kwargs.get("skill_rating", 8000),
    )
    data.characters = kwargs.get("characters", [
        CharacterData(name="Darth Vader", gear_level=13, relic_tier=7, power=50_000, stars=7),
        CharacterData(name="Emperor Palpatine", gear_level=13, relic_tier=5, power=45_000, stars=7),
        CharacterData(name="Moff Gideon", gear_level=12, relic_tier=3, power=30_000, stars=7),
    ])
    data.ships = kwargs.get("ships", [
        ShipData(name="Executor", stars=5, power=100_000),
        ShipData(name="Tie Fighter", stars=7, power=20_000),
    ])
    data.zetas = kwargs.get("zetas", 20)
    data.omicrons = kwargs.get("omicrons", 5)
    data.datacrons = kwargs.get("datacrons", 10)
    data.legends_unlocked = kwargs.get("legends_unlocked", [])
    return data