"""
Tests for UserService and SwgohProfileService.
Uses in-memory SQLite via conftest.db_session fixture.
"""
import pytest
from tests.conftest import make_account_data
from bot.services.db_service import UserService, SwgohProfileService


@pytest.mark.asyncio
class TestUserService:
    async def test_create_new_user(self, db_session):
        svc = UserService(db_session)
        user, created = await svc.get_or_create(
            tg_id=111,
            username="test_user",
            first_name="Test",
            last_name="User",
        )
        assert created is True
        assert user.id == 111
        assert user.username == "test_user"

    async def test_get_existing_user(self, db_session):
        svc = UserService(db_session)
        await svc.get_or_create(tg_id=222, username="user2", first_name="A", last_name="B")
        user, created = await svc.get_or_create(tg_id=222, username="user2", first_name="A", last_name="B")
        assert created is False
        assert user.id == 222

    async def test_set_ally_code(self, db_session):
        svc = UserService(db_session)
        await svc.get_or_create(tg_id=333, username="u3", first_name="C", last_name="D")
        await svc.set_ally_code(333, "123456789")
        user = await svc.get_by_id(333)
        assert user.ally_code == "123456789"

    async def test_premium_default_false(self, db_session):
        svc = UserService(db_session)
        user, _ = await svc.get_or_create(tg_id=444, username="u4", first_name="E", last_name="F")
        assert user.is_premium is False

    async def test_get_nonexistent_user_returns_none(self, db_session):
        svc = UserService(db_session)
        user = await svc.get_by_id(999999)
        assert user is None


@pytest.mark.asyncio
class TestSwgohProfileService:
    async def test_create_new_profile(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="111111111", gp=3_000_000)
        profile, updated = await svc.upsert(data)
        assert updated is True
        assert profile.ally_code == "111111111"
        assert profile.gp == 3_000_000

    async def test_no_update_when_gp_unchanged(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="222222222", gp=5_000_000)
        await svc.upsert(data)
        _, updated = await svc.upsert(data)  # Same GP
        assert updated is False

    async def test_updates_when_gp_changes(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="333333333", gp=4_000_000)
        await svc.upsert(data)
        data.gp = 5_000_000
        profile, updated = await svc.upsert(data)
        assert updated is True
        assert profile.gp == 5_000_000

    async def test_get_by_ally_code_not_found(self, db_session):
        svc = SwgohProfileService(db_session)
        result = await svc.get_by_ally_code("000000000")
        assert result is None

    async def test_profile_stores_game_stage(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="444444444", gp=3_000_000)
        profile, _ = await svc.upsert(data)
        assert profile.game_stage in ("early", "mid", "late")

    async def test_profile_stores_relic_counts(self, db_session):
        from bot.services.scraper import CharacterData
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="555555555")
        data.characters = [
            CharacterData(name="A", relic_tier=7),
            CharacterData(name="B", relic_tier=6),
            CharacterData(name="C", relic_tier=4),
            CharacterData(name="D", relic_tier=0),
        ]
        profile, _ = await svc.upsert(data)
        assert profile.relic_high == 2
        assert profile.relic_low == 1
        assert profile.total_relics == 3

    async def test_profile_stores_top_chars(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="666666666")
        profile, _ = await svc.upsert(data)
        assert profile.top_chars is not None
        assert len(profile.top_chars) > 0

    async def test_ally_code_uniqueness(self, db_session):
        svc = SwgohProfileService(db_session)
        data = make_account_data(ally_code="777777777", gp=2_000_000)
        await svc.upsert(data)
        # Second upsert — should update, not raise
        data.gp = 3_000_000
        profile, updated = await svc.upsert(data)
        assert updated is True
        assert profile.gp == 3_000_000