from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from bot.db.models import TelegramUser, SwgohProfile
from dataclasses import dataclass
from typing import Optional


@dataclass
class UserData:
    tg_id: int
    username: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    is_premium: bool


@dataclass
class ProfileData:
    ally_code: str
    player_name: Optional[str]
    gp: int
    gp_chars: int
    gp_ships: int
    characters: int
    ships: int
    zetas: int
    omicrons: int
    datacrons: int
    total_relics: int
    relic_low: int
    relic_high: int
    squad_rank: Optional[int]
    fleet_rank: Optional[int]
    skill_rating: Optional[int]
    top_chars: Optional[str]
    top_ships: Optional[str]
    legends_unlocked: Optional[str]


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(self, data: UserData) -> TelegramUser:
        result = await self.session.execute(
            select(TelegramUser).where(TelegramUser.tg_id == data.tg_id)
        )
        user = result.scalar_one_or_none()

        if user is None:
            user = TelegramUser(
                tg_id=data.tg_id,
                username=data.username,
                first_name=data.first_name,
                last_name=data.last_name,
                is_premium=data.is_premium,
            )
            self.session.add(user)
            await self.session.commit()
            await self.session.refresh(user)
        return user

    async def get_by_tg_id(self, tg_id: int) -> Optional[TelegramUser]:
        result = await self.session.execute(
            select(TelegramUser).where(TelegramUser.tg_id == tg_id)
        )
        return result.scalar_one_or_none()

    async def update_ally_code(self, tg_id: int, ally_code: str) -> None:
        user = await self.get_by_tg_id(tg_id)
        if user:
            user.ally_code = ally_code
            await self.session.commit()

    async def update_preferences(self, tg_id: int, preferences: str) -> None:
        user = await self.get_by_tg_id(tg_id)
        if user:
            user.preferences = preferences
            await self.session.commit()


class ProfileRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_ally_code(self, ally_code: str) -> Optional[SwgohProfile]:
        result = await self.session.execute(
            select(SwgohProfile).where(SwgohProfile.ally_code == ally_code)
        )
        return result.scalar_one_or_none()

    async def upsert(self, data: ProfileData) -> SwgohProfile:
        """Insert or update profile. Updates only if GP changed."""
        existing = await self.get_by_ally_code(data.ally_code)

        if existing is None:
            profile = SwgohProfile(**data.__dict__)
            self.session.add(profile)
            await self.session.commit()
            await self.session.refresh(profile)
            return profile

        # Update only if GP changed (data refresh signal)
        if existing.gp != data.gp:
            for field, value in data.__dict__.items():
                setattr(existing, field, value)
            await self.session.commit()
            await self.session.refresh(existing)

        return existing

    async def save_analysis(self, ally_code: str, analysis: str) -> None:
        profile = await self.get_by_ally_code(ally_code)
        if profile:
            profile.last_analysis = analysis
            await self.session.commit()
