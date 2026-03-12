"""
Tests for bot/db/repository.py

Uses AsyncMock to mock SQLAlchemy sessions.
Covers:
- UserRepository.get_or_create
- UserRepository.update_ally_code
- UserRepository.update_preferences
- ProfileRepository.upsert (insert new)
- ProfileRepository.upsert (update on GP change)
- ProfileRepository.upsert (skip update when GP unchanged)
- ProfileRepository.save_analysis
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from bot.db.repository import (
    UserRepository,
    ProfileRepository,
    UserData,
    ProfileData,
)
from bot.db.models import TelegramUser, SwgohProfile


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

def make_user_data(**kwargs) -> UserData:
    defaults = {
        "tg_id": 12345,
        "username": "testuser",
        "first_name": "Test",
        "last_name": "User",
        "is_premium": False,
    }
    defaults.update(kwargs)
    return UserData(**defaults)


def make_profile_data(**kwargs) -> ProfileData:
    defaults = {
        "ally_code": "123456789",
        "player_name": "TestPlayer",
        "gp": 5_000_000,
        "gp_chars": 3_500_000,
        "gp_ships": 1_500_000,
        "characters": 200,
        "ships": 70,
        "zetas": 30,
        "omicrons": 8,
        "datacrons": 15,
        "total_relics": 50,
        "relic_low": 30,
        "relic_high": 20,
        "squad_rank": 200,
        "fleet_rank": 100,
        "skill_rating": 9500,
        "top_chars": "GL Rey, Darth Revan",
        "top_ships": "Executor, Millennium Falcon",
        "legends_unlocked": "GL Rey",
    }
    defaults.update(kwargs)
    return ProfileData(**defaults)


def make_mock_session() -> MagicMock:
    session = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    return session


# ------------------------------------------------------------------ #
#  UserRepository tests                                                #
# ------------------------------------------------------------------ #

class TestUserRepository:
    @pytest.mark.asyncio
    async def test_get_or_create_creates_new_user(self):
        session = make_mock_session()
        # Simulate no existing user
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        created_user = TelegramUser(
            tg_id=12345,
            username="testuser",
            first_name="Test",
            last_name="User",
            is_premium=False,
        )
        session.refresh = AsyncMock(side_effect=lambda u: None)

        repo = UserRepository(session)
        data = make_user_data()

        # Patch refresh to set id on the user object
        async def mock_refresh(obj):
            obj.id = 1

        session.refresh = AsyncMock(side_effect=mock_refresh)

        result = await repo.get_or_create(data)

        session.add.assert_called_once()
        session.commit.assert_called_once()
        assert session.add.call_args[0][0].tg_id == 12345

    @pytest.mark.asyncio
    async def test_get_or_create_returns_existing_user(self):
        session = make_mock_session()
        existing = TelegramUser(id=1, tg_id=12345, username="testuser")
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        session.execute = AsyncMock(return_value=mock_result)

        repo = UserRepository(session)
        result = await repo.get_or_create(make_user_data())

        session.add.assert_not_called()
        assert result is existing

    @pytest.mark.asyncio
    async def test_update_ally_code(self):
        session = make_mock_session()
        user = TelegramUser(id=1, tg_id=12345, ally_code=None)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = user
        session.execute = AsyncMock(return_value=mock_result)

        repo = UserRepository(session)
        await repo.update_ally_code(12345, "987654321")

        assert user.ally_code == "987654321"
        session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_ally_code_no_user(self):
        """Should not raise if user not found."""
        session = make_mock_session()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        repo = UserRepository(session)
        # Should not raise
        await repo.update_ally_code(99999, "987654321")

    @pytest.mark.asyncio
    async def test_update_preferences(self):
        session = make_mock_session()
        user = TelegramUser(id=1, tg_id=12345, preferences=None)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = user
        session.execute = AsyncMock(return_value=mock_result)

        repo = UserRepository(session)
        await repo.update_preferences(12345, "Хочу GL Rey и топ флот")

        assert user.preferences == "Хочу GL Rey и топ флот"
        session.commit.assert_called_once()


# ------------------------------------------------------------------ #
#  ProfileRepository tests                                             #
# ------------------------------------------------------------------ #

class TestProfileRepository:
    @pytest.mark.asyncio
    async def test_upsert_creates_new_profile(self):
        session = make_mock_session()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        async def mock_refresh(obj):
            obj.id = 1

        session.refresh = AsyncMock(side_effect=mock_refresh)

        repo = ProfileRepository(session)
        data = make_profile_data()
        result = await repo.upsert(data)

        session.add.assert_called_once()
        session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_upsert_updates_on_gp_change(self):
        session = make_mock_session()
        existing = SwgohProfile(id=1, ally_code="123456789", gp=4_000_000)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        session.execute = AsyncMock(return_value=mock_result)

        async def mock_refresh(obj):
            pass

        session.refresh = AsyncMock(side_effect=mock_refresh)

        repo = ProfileRepository(session)
        data = make_profile_data(gp=5_000_000)  # GP changed
        result = await repo.upsert(data)

        # Should update
        assert existing.gp == 5_000_000
        session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_upsert_skips_update_when_gp_unchanged(self):
        session = make_mock_session()
        existing = SwgohProfile(id=1, ally_code="123456789", gp=5_000_000)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        session.execute = AsyncMock(return_value=mock_result)

        repo = ProfileRepository(session)
        data = make_profile_data(gp=5_000_000)  # Same GP
        result = await repo.upsert(data)

        session.commit.assert_not_called()  # No update needed
        assert result is existing

    @pytest.mark.asyncio
    async def test_save_analysis(self):
        session = make_mock_session()
        profile = SwgohProfile(id=1, ally_code="123456789", gp=5_000_000)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = profile
        session.execute = AsyncMock(return_value=mock_result)

        repo = ProfileRepository(session)
        await repo.save_analysis("123456789", "## Анализ\nОтличный аккаунт!")

        assert profile.last_analysis == "## Анализ\nОтличный аккаунт!"
        session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_by_ally_code_returns_none_when_not_found(self):
        session = make_mock_session()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=mock_result)

        repo = ProfileRepository(session)
        result = await repo.get_by_ally_code("nonexistent")

        assert result is None
