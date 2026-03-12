"""
Bot entry point — sets up dispatcher, middleware, routers.
"""
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from bot.config import settings
from bot.db.database import init_db, create_tables, close_db
from bot.handlers import start, ally_code, preferences, callbacks
from bot.middleware import DbSessionMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def set_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Начать анализ аккаунта"),
        BotCommand(command="help", description="Помощь"),
    ]
    await bot.set_my_commands(commands)


async def main() -> None:
    init_db(settings.DATABASE_URL)
    await create_tables()
    logger.info("Database initialized")

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Register session middleware
    from bot.db.database import get_session_factory
    dp.update.middleware(DbSessionMiddleware(get_session_factory()))

    # Register routers
    dp.include_router(start.router)
    dp.include_router(ally_code.router)
    dp.include_router(preferences.router)
    dp.include_router(callbacks.router)

    await set_commands(bot)
    logger.info("Bot starting...")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await close_db()
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
