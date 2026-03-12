from sqlalchemy import BigInteger, String, Integer, Float, DateTime, func, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from bot.db.database import Base


class SwgohProfile(Base):
    __tablename__ = "swgoh_profiles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ally_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    player_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # Galactic Power
    gp: Mapped[int] = mapped_column(Integer, default=0)
    gp_characters: Mapped[int] = mapped_column(Integer, default=0)
    gp_ships: Mapped[int] = mapped_column(Integer, default=0)

    # Roster counts
    characters: Mapped[int] = mapped_column(Integer, default=0)
    ships: Mapped[int] = mapped_column(Integer, default=0)

    # Special abilities
    zetas: Mapped[int] = mapped_column(Integer, default=0)
    omicrons: Mapped[int] = mapped_column(Integer, default=0)
    datacrons: Mapped[int] = mapped_column(Integer, default=0)

    # Relic tiers
    total_relics: Mapped[int] = mapped_column(Integer, default=0)
    relic_low: Mapped[int] = mapped_column(Integer, default=0)   # R0-R5
    relic_high: Mapped[int] = mapped_column(Integer, default=0)  # R6+

    # Arena rankings
    squad_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fleet_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    skill_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Top chars/ships as comma-separated strings
    top_chars: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    top_ships: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Game stage: early / mid / late
    game_stage: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # Legend heroes (comma-separated)
    legends: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<SwgohProfile ally_code={self.ally_code} gp={self.gp}>"
