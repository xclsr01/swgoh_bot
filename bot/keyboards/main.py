from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton


def get_trust_master_keyboard() -> ReplyKeyboardMarkup:
    """Keyboard for user who wants to trust bot's choice."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="я доверяю твоему выбору, мастер")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def get_analysis_actions_keyboard(ally_code: str) -> InlineKeyboardMarkup:
    """Post-analysis action buttons."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Обновить данные", callback_data=f"refresh:{ally_code}"),
                InlineKeyboardButton(text="📊 Детальный отчёт", callback_data=f"detail:{ally_code}"),
            ],
            [
                InlineKeyboardButton(text="🚀 Новый анализ", callback_data="new_analysis"),
            ],
        ]
    )


def get_start_keyboard() -> InlineKeyboardMarkup:
    """Start keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎮 Начать анализ", callback_data="start_analysis")],
        ]
    )
