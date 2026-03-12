"""
Ally code handler — validates input, triggers scraping, asks for preferences.
"""
import logging
import re
from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.user_states import UserFlow
from bot.keyboards.main import get_trust_master_keyboard

logger = logging.getLogger(__name__)
router = Router(name="ally_code")

ALLY_CODE_PATTERN = re.compile(r"^\d{3}[-\s]?\d{3}[-\s]?\d{3}$")

SCAN_TEXT = (
    "🔍 Сканирую твой аккаунт…. Агаа, что тут у нас….\n"
    "Фууу!! ой, я это вслух сказал?? Кхе кхе….\n\n"
    "Отлично! Твой акк просканирован, я знаю твоё гохерское прошлое — заглянем в будущее. 🔮\n\n"
    "Желаешь рассказать мне свои планы? Желательно в подробностях: "
    "кого хочешь открыть, какой флот желаешь собрать и т.п.\n\n"
    "Если же хочешь предоставить выбор мне — я самостоятельно подберу стратегию "
    "развития, основываясь на твоём ростере и мете 2026 года.\n\n"
    "Итак, погнали! Пиши в чат свои пожелания или просто нажми кнопку:"
)

INVALID_CODE_TEXT = (
    "🚫 Хм, это не похоже на ally code...\n"
    "Ally code — это 9 цифр (например: <code>123-456-789</code> или <code>123456789</code>).\n"
    "Попробуй ещё раз:"
)


@router.message(UserFlow.waiting_ally_code)
async def handle_ally_code(message: Message, state: FSMContext, session: AsyncSession) -> None:
    raw = message.text.strip() if message.text else ""
    clean = re.sub(r"[\s\-]", "", raw)

    if not ALLY_CODE_PATTERN.match(raw) and not re.match(r"^\d{9}$", clean):
        await message.answer(INVALID_CODE_TEXT, parse_mode="HTML")
        return

    # Save ally code to state for next step
    await state.update_data(ally_code=clean)

    # Also persist to DB
    from bot.services.db_service import UserService
    svc = UserService(session)
    await svc.set_ally_code(message.from_user.id, clean)

    await state.set_state(UserFlow.waiting_preferences)
    await message.answer(
        SCAN_TEXT,
        reply_markup=get_trust_master_keyboard(),
        parse_mode="HTML",
    )
