"""
Callback query handlers — refresh, detail, new_analysis buttons.
"""
import logging
from aiogram import Router
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.scraper import SwgohScraper
from bot.services.db_service import SwgohProfileService, UserService
from bot.states.user_states import UserFlow

logger = logging.getLogger(__name__)
router = Router(name="callbacks")


@router.callback_query(lambda c: c.data == "new_analysis")
async def cb_new_analysis(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.set_state(UserFlow.waiting_ally_code)
    await callback.message.answer("Окей! Пришли новый ally code:")


@router.callback_query(lambda c: c.data and c.data.startswith("refresh:"))
async def cb_refresh(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer("🔄 Обновляю данные...")
    ally_code = callback.data.split(":", 1)[1]

    try:
        async with SwgohScraper() as scraper:
            account_data = await scraper.get_account_data(ally_code)

        profile_svc = SwgohProfileService(session)
        _, updated = await profile_svc.upsert(account_data)
        gp_m = account_data.gp / 1_000_000
        status = "данные обновлены ✅" if updated else "данные актуальны 👌"
        await callback.message.answer(
            f"Акк <code>{ally_code}</code> — {status}\n"
            f"GP: <b>{gp_m:.2f}M</b>",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Refresh failed: {e}")
        await callback.message.answer("Не удалось обновить данные 😔")


@router.callback_query(lambda c: c.data and c.data.startswith("detail:"))
async def cb_detail(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer()
    ally_code = callback.data.split(":", 1)[1]
    svc = SwgohProfileService(session)
    profile = await svc.get_by_ally_code(ally_code)

    if not profile:
        await callback.message.answer("Профиль не найден в базе.")
        return

    top_chars = profile.top_chars.split(",")[:5] if profile.top_chars else []
    top_ships = profile.top_ships.split(",")[:5] if profile.top_ships else []
    legends = profile.legends.split(",") if profile.legends else []

    text = (
        f"📋 <b>Детали профиля</b>\n"
        f"Ally Code: <code>{ally_code}</code>\n"
        f"Игрок: {profile.player_name}\n"
        f"GP: {profile.gp / 1_000_000:.2f}M\n"
        f"Реликты R6+: {profile.relic_high}\n"
        f"Легенды: {', '.join(legends) or 'нет'}\n\n"
        f"🏆 Топ персонажи: {', '.join(top_chars)}\n"
        f"🚀 Топ корабли: {', '.join(top_ships)}"
    )
    await callback.message.answer(text, parse_mode="HTML")
