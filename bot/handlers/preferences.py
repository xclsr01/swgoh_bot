"""
Preferences handler — collects user goals, then runs full analysis pipeline.
"""
import logging
import asyncio
from aiogram import Router
from aiogram.types import Message, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.user_states import UserFlow
from bot.services.scraper import SwgohScraper
from bot.services.db_service import SwgohProfileService
from bot.services.ai_analyzer import AIAnalyzer
from bot.keyboards.main import get_analysis_actions_keyboard
from bot.config import settings

logger = logging.getLogger(__name__)

async def _safe_edit(msg, fallback_msg, text: str, **kwargs) -> None:
    """Edit message if possible, otherwise send a new one.
    Telegram sometimes rejects edit_text (timeout, already edited, etc.)
    """
    try:
        await msg.edit_text(text, **kwargs)
    except Exception as e:
        logger.warning(f"Could not edit message: {e}, sending new message instead")
        await fallback_msg.answer(text, **kwargs)


router = Router(name="preferences")

THINKING_TEXT = (
    "Принято, гохер! 🧙‍♂️\n"
    "Дай мне подумать и выдать тебе максимально эффективную стратегию….\n\n"
    "⏳ <i>Анализирую данные…</i>"
)

ERROR_TEXT = (
    "⚠️ Не удалось получить данные аккаунта.\n"
    "Убедись, что ally code правильный и профиль публичный на swgoh.gg\n"
    "Попробуй ещё раз через /start"
)


def _format_profile_summary(data) -> str:
    """Short stats header shown before AI analysis."""
    stage_emoji = {"early": "🌱", "mid": "⚔️", "late": "🏆"}.get(data.game_stage, "🎮")
    gp_m = data.gp / 1_000_000

    legends_text = "\n".join(f"  ✅ {l}" for l in data.legends_unlocked) or "  Нет легенд"

    return (
        f"📊 <b>Статистика аккаунта</b> {stage_emoji}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Игрок: <b>{data.player_name}</b>\n"
        f"💪 Galactic Power: <b>{gp_m:.2f}M</b>\n"
        f"  ├ Персонажи: {data.gp_characters / 1_000_000:.2f}M\n"
        f"  └ Флот: {data.gp_ships / 1_000_000:.2f}M\n"
        f"🎮 Стадия: <b>{data.game_stage.upper()}</b>\n"
        f"👥 Персонажей: {len(data.characters)} | Кораблей: {len(data.ships)}\n"
        f"⚡ Реликты: R6+: <b>{data.relic_high}</b> | R1-R5: {data.relic_low}\n"
        f"🔮 Зеты: {data.zetas} | Омикроны: {data.omicrons}\n"
        f"🏟️ Арена: #{data.squad_rank or '?'} | Флот: #{data.fleet_rank or '?'}\n"
        f"⭐ Легенды:\n{legends_text}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
    )


@router.message(UserFlow.waiting_preferences)
async def handle_preferences(message: Message, state: FSMContext, session: AsyncSession) -> None:
    preferences = message.text.strip() if message.text else ""
    state_data = await state.get_data()
    ally_code = state_data.get("ally_code", "")

    if not ally_code:
        await message.answer("Что-то пошло не так, начни заново: /start")
        await state.clear()
        return

    await state.set_state(UserFlow.analyzing)
    thinking_msg = await message.answer(
        THINKING_TEXT,
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="HTML",
    )

    try:
        # 1. Scrape account data
        async with SwgohScraper() as scraper:
            account_data = await scraper.get_account_data(ally_code)

        # 2. Upsert into DB
        profile_svc = SwgohProfileService(session)
        profile, updated = await profile_svc.upsert(account_data)
        logger.info(f"Profile upserted: ally={ally_code}, updated={updated}")

        # 3. Build summary header
        summary = _format_profile_summary(account_data)

        # 4. Run AI analysis
        analyzer = AIAnalyzer(api_key=settings.OPENAI_API_KEY)
        analysis = await analyzer.analyze(account_data, preferences)

        # 5. Send result
        full_text = f"{summary}\n🤖 <b>Анализ и рекомендации:</b>\n\n{analysis}"

        # Telegram message limit is 4096 chars — split if needed
        if len(full_text) <= 4096:
            await _safe_edit(thinking_msg, message, full_text, parse_mode="HTML")
        else:
            await _safe_edit(thinking_msg, message, summary, parse_mode="HTML")
            for i in range(0, len(analysis), 4000):
                chunk = analysis[i : i + 4000]
                await message.answer(chunk, parse_mode="HTML")

        await message.answer(
            "Вот твой план, гохер! Удачи на полях сражений! ⚔️",
            reply_markup=get_analysis_actions_keyboard(ally_code),
        )

    except ValueError as e:
        logger.warning(f"Validation error for {ally_code}: {e}")
        await _safe_edit(thinking_msg, message, f"❌ {e}\n\nПопробуй /start")
    except Exception as e:
        logger.error(f"Analysis failed for {ally_code}: {e}", exc_info=True)
        await _safe_edit(thinking_msg, message, ERROR_TEXT, parse_mode="HTML")
    finally:
        await state.clear()