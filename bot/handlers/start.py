"""
/start handler — greets user and saves their profile.
"""
import logging
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.user_states import UserFlow
from bot.services.db_service import UserService
from bot.keyboards.main import get_start_keyboard

logger = logging.getLogger(__name__)
router = Router(name="start")

WELCOME_TEXT = (
    "Здравствуй гохер! 👋\n\n"
    "Я изучил многие аккаунты на swgoh и знаю кто крут, а кто нет. "
    "Я прочитал и посмотрел все гайды, форумы, являясь мудрым джедаем, "
    "готовым поделиться с тобой знаниями.\n\n"
    "Я предлагаю тебе сделку: ты присылаешь мне свой <b>ally code</b>, "
    "а после тщательного анализа я выдам тебе резюме твоего акка "
    "и составлю план дальнейшей прокачки — отталкиваясь от сырых данных, "
    "либо ты можешь дополнить стратегию своими пожеланиями. 🤝\n\n"
    "Для начала пришли <b>ally code</b>:"
)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    user = message.from_user
    svc = UserService(session)
    _, created = await svc.get_or_create(
        tg_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        is_premium=bool(user.is_premium),
    )
    action = "New user registered" if created else "Returning user"
    logger.info(f"{action}: id={user.id} username={user.username}")

    await state.set_state(UserFlow.waiting_ally_code)
    await message.answer(WELCOME_TEXT, parse_mode="HTML")
