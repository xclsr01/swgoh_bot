from datetime import datetime
from sqlalchemy import (
    BigInteger, String, Integer, Float, Boolean,
    DateTime, func, UniqueConstraint, Text
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TelegramUser(Base):
    """Telegram user info collected on /start"""
    __tablename__ = "telegram_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    last_name: Mapped[str | None] = mapped_column(String(128))
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False)
    ally_code: Mapped[str | None] = mapped_column(String(20))
    preferences: Mapped[str | None] = mapped_column(Text, comment="Player strategy preferences")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SwgohProfile(Base):
    """SWGOH account profile data scraped from swgoh.gg"""
    __tablename__ = "swgoh_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ally_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    player_name: Mapped[str | None] = mapped_column(String(128))

    # Galactic Power
    gp: Mapped[int] = mapped_column(BigInteger, default=0, comment="Total Galactic Power")
    gp_chars: Mapped[int] = mapped_column(BigInteger, default=0, comment="Characters GP")
    gp_ships: Mapped[int] = mapped_column(BigInteger, default=0, comment="Ships GP")

    # Roster counts
    characters: Mapped[int] = mapped_column(Integer, default=0, comment="Total characters unlocked")
    ships: Mapped[int] = mapped_column(Integer, default=0, comment="Total ships unlocked")

    # Upgrades
    zetas: Mapped[int] = mapped_column(Integer, default=0)
    omicrons: Mapped[int] = mapped_column(Integer, default=0)
    datacrons: Mapped[int] = mapped_column(Integer, default=0)

    # Relics
    total_relics: Mapped[int] = mapped_column(
        Integer, default=0, comment="Total relic upgrades applied"
    )
    relic_low: Mapped[int] = mapped_column(
        Integer, default=0, comment="Characters with relic 1-5"
    )
    relic_high: Mapped[int] = mapped_column(
        Integer, default=0, comment="Characters with relic 6+"
    )

    # Arena standings
    squad_rank: Mapped[int | None] = mapped_column(Integer, comment="Squad arena rank")
    fleet_rank: Mapped[int | None] = mapped_column(Integer, comment="Fleet arena rank")
    skill_rating: Mapped[int | None] = mapped_column(Integer, comment="Skill/WAT rating")

    # Top chars & ships (stored as comma-separated names for simplicity)
    top_chars: Mapped[str | None] = mapped_column(Text, comment="Top characters by GP")
    top_ships: Mapped[str | None] = mapped_column(Text, comment="Top ships by GP")

    # Legends & journey events unlocked (JSON-like text)
    legends_unlocked: Mapped[str | None] = mapped_column(
        Text, comment="Comma-separated list of unlocked legends"
    )

    # Cached raw HTML/analysis
    last_analysis: Mapped[str | None] = mapped_column(Text, comment="Last GPT analysis result")

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
