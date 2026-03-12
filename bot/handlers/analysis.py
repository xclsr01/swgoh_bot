import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardRemove

from bot.states.user_states import BotStates
from bot.keyboards.main import reanalyze_keyboard
from bot.db.engine import AsyncSessionFactory
from bot.db.repository import UserRepository, ProfileRepository
from bot.services.scraper import SwgohScraper
from bot.services.gpt_analyzer import GptAnalyzer, determine_game_stage

logger = logging.getLogger(__name__)
router = Router(name="analysis")

TRUST_PHRASES = {
    "я доверяю твоему выбору, мастер",
    "доверяю мастеру",
    "мастер выбирает",
    "выбери сам",
}

THINKING_TEXT = (
    "🧠 Принято, гохер! Дай мне подумать и выдать тебе максимально эффективную стратегию….\n\n"
    "_(Это займёт около 30-60 секунд)_"
)

STAGE_LABELS = {
    "early": "🌱 Early Game (< 5M GP)",
    "mid": "⚔️ Mid Game (5M+ GP)",
    "late": "🏆 Late Game (10M+ GP)",
}


@router.message(BotStates.waiting_preferences)
async def handle_preferences(message: Message, state: FSMContext) -> None:
    text = message.text.strip() if message.text else ""
    preferences: str | None = None

    if text.lower() not in TRUST_PHRASES:
        preferences = text

    data = await state.get_data()
    ally_code: str = data.get("ally_code", "")

    if not ally_code:
        await message.answer("❌ Ally code не найден. Начни заново с /start")
        await state.clear()
        return

    # Save preferences to user profile
    async with AsyncSessionFactory() as session:
        user_repo = UserRepository(session)
        if preferences:
            await user_repo.update_preferences(message.from_user.id, preferences)

    await state.set_state(BotStates.analyzing)
    thinking_msg = await message.answer(
        THINKING_TEXT,
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )

    try:
        # Re-scrape fresh data
        async with SwgohScraper() as scraper:
            profile = await scraper.scrape_profile(ally_code)

        analyzer = GptAnalyzer()
        analysis = await analyzer.analyze(profile, preferences)

        # Save analysis to DB
        async with AsyncSessionFactory() as session:
            profile_repo = ProfileRepository(session)
            await profile_repo.save_analysis(ally_code, analysis)

        stage = determine_game_stage(profile)
        stage_label = STAGE_LABELS.get(stage.value, "")

        header = (
            f"📊 <b>Анализ аккаунта</b> {profile.player_name or ally_code}\n"
            f"💫 GP: <b>{profile.gp:,}</b> | {stage_label}\n"
            f"{'━' * 35}\n\n"
        )

        await thinking_msg.delete()

        # Telegram has 4096 char limit per message — split if needed
        full_text = header + analysis
        for chunk in _split_message(full_text):
            await message.answer(chunk, parse_mode="HTML")

        await message.answer(
            "🔄 Хочешь обновить анализ или изменить пожелания?",
            reply_markup=reanalyze_keyboard(ally_code),
        )

    except Exception as exc:
        logger.error(f"Analysis failed for {ally_code}: {exc}", exc_info=True)
        await thinking_msg.edit_text(
            "😔 Что-то пошло не так при анализе. Попробуй снова через несколько минут.\n"
            "Используй /start чтобы начать заново."
        )

    await state.clear()


@router.callback_query(F.data.startswith("reanalyze:"))
async def handle_reanalyze(callback: CallbackQuery, state: FSMContext) -> None:
    ally_code = callback.data.split(":", 1)[1]
    await state.update_data(ally_code=ally_code)
    await state.set_state(BotStates.waiting_preferences)
    await callback.message.answer(
        "🔄 Отлично! Хочешь уточнить пожелания или снова доверяешь мне?\n\n"
        "Напиши свои пожелания или <i>«я доверяю твоему выбору, мастер»</i>:",
        parse_mode="HTML",
        reply_markup=__import__(
            "bot.keyboards.main", fromlist=["trust_master_keyboard"]
        ).trust_master_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "change_prefs")
async def handle_change_prefs(callback: CallbackQuery, state: FSMContext) -> None:
    # Get ally_code from DB
    async with AsyncSessionFactory() as session:
        user_repo = UserRepository(session)
        user = await user_repo.get_by_tg_id(callback.from_user.id)
        if user and user.ally_code:
            await state.update_data(ally_code=user.ally_code)
            await state.set_state(BotStates.waiting_preferences)
            await callback.message.answer(
                "✏️ Напиши новые пожелания или <i>«я доверяю твоему выбору, мастер»</i>:",
                parse_mode="HTML",
                reply_markup=__import__(
                    "bot.keyboards.main", fromlist=["trust_master_keyboard"]
                ).trust_master_keyboard(),
            )
    await callback.answer()


def _split_message(text: str, max_len: int = 4000) -> list[str]:
    """Split long message into chunks respecting Telegram limit."""
    if len(text) <= max_len:
        return [text]
    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks
