"""
Database service — CRUD for User and SwgohProfile models.
"""
import logging
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models.user import User
from bot.models.swgoh_profile import SwgohProfile
from bot.services.scraper import SwgohAccountData

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(
        self,
        tg_id: int,
        username: Optional[str],
        first_name: Optional[str],
        last_name: Optional[str],
        is_premium: bool = False,
    ) -> tuple[User, bool]:
        """Returns (user, created)."""
        result = await self.session.execute(select(User).where(User.id == tg_id))
        user = result.scalar_one_or_none()
        if user:
            return user, False

        user = User(
            id=tg_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            is_premium=is_premium,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        logger.info(f"Created new user id={tg_id}")
        return user, True

    async def set_ally_code(self, tg_id: int, ally_code: str) -> None:
        await self.session.execute(
            update(User).where(User.id == tg_id).values(ally_code=ally_code)
        )
        await self.session.commit()

    async def get_by_id(self, tg_id: int) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.id == tg_id))
        return result.scalar_one_or_none()


class SwgohProfileService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_ally_code(self, ally_code: str) -> Optional[SwgohProfile]:
        result = await self.session.execute(
            select(SwgohProfile).where(SwgohProfile.ally_code == ally_code)
        )
        return result.scalar_one_or_none()

    async def upsert(self, account_data: SwgohAccountData) -> tuple[SwgohProfile, bool]:
        """
        Create or update profile. Returns (profile, updated).
        Only updates if GP has changed.
        """
        existing = await self.get_by_ally_code(account_data.ally_code)

        profile_kwargs = {
            "ally_code": account_data.ally_code,
            "player_name": account_data.player_name,
            "gp": account_data.gp,
            "gp_characters": account_data.gp_characters,
            "gp_ships": account_data.gp_ships,
            "characters": len(account_data.characters),
            "ships": len(account_data.ships),
            "zetas": account_data.zetas,
            "omicrons": account_data.omicrons,
            "datacrons": account_data.datacrons,
            "total_relics": account_data.total_relics,
            "relic_low": account_data.relic_low,
            "relic_high": account_data.relic_high,
            "squad_rank": account_data.squad_rank,
            "fleet_rank": account_data.fleet_rank,
            "skill_rating": account_data.skill_rating,
            "top_chars": ",".join(account_data.top_chars),
            "top_ships": ",".join(account_data.top_ships),
            "game_stage": account_data.game_stage,
            "legends": ",".join(account_data.legends_unlocked),
        }

        if existing is None:
            profile = SwgohProfile(**profile_kwargs)
            self.session.add(profile)
            await self.session.commit()
            await self.session.refresh(profile)
            return profile, True

        # Update only if GP changed
        if existing.gp != account_data.gp:
            for key, value in profile_kwargs.items():
                setattr(existing, key, value)
            await self.session.commit()
            await self.session.refresh(existing)
            return existing, True

        return existing, False
