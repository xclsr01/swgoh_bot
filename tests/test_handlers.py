"""
Tests for Telegram bot handlers.
Uses aiogram test helpers and mocked services.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram import Bot, Dispatcher
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, User as TgUser, Chat

from bot.states.user_states import UserFlow


def make_message(text: str, user_id: int = 1, username: str = "tester") -> MagicMock:
    """Create a mock Message object."""
    msg = AsyncMock(spec=Message)
    msg.text = text
    msg.answer = AsyncMock()
    msg.from_user = MagicMock(spec=TgUser)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = "Test"
    msg.from_user.last_name = "User"
    msg.from_user.is_premium = False
    return msg


@pytest.mark.asyncio
class TestStartHandler:
    async def test_start_sets_waiting_ally_code_state(self, db_session):
        from bot.handlers.start import cmd_start

        msg = make_message("/start")
        state = AsyncMock(spec=FSMContext)
        state.set_state = AsyncMock()
        state.get_data = AsyncMock(return_value={})

        await cmd_start(msg, state, db_session)

        state.set_state.assert_called_once_with(UserFlow.waiting_ally_code)

    async def test_start_sends_welcome_message(self, db_session):
        from bot.handlers.start import cmd_start

        msg = make_message("/start")
        state = AsyncMock(spec=FSMContext)
        state.set_state = AsyncMock()

        await cmd_start(msg, state, db_session)

        msg.answer.assert_called_once()
        call_args = msg.answer.call_args[0][0]
        assert "гохер" in call_args.lower() or "ally code" in call_args.lower()

    async def test_start_creates_user_in_db(self, db_session):
        from bot.handlers.start import cmd_start
        from bot.services.db_service import UserService

        msg = make_message("/start", user_id=9001)
        state = AsyncMock(spec=FSMContext)
        state.set_state = AsyncMock()

        await cmd_start(msg, state, db_session)

        svc = UserService(db_session)
        user = await svc.get_by_id(9001)
        assert user is not None
        assert user.id == 9001


@pytest.mark.asyncio
class TestAllyCodeHandler:
    async def test_valid_code_transitions_to_preferences(self, db_session):
        from bot.handlers.ally_code import handle_ally_code
        from bot.services.db_service import UserService

        # First create the user
        svc = UserService(db_session)
        await svc.get_or_create(9002, "u", "F", "L")

        msg = make_message("123456789", user_id=9002)
        state = AsyncMock(spec=FSMContext)
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()

        await handle_ally_code(msg, state, db_session)

        state.set_state.assert_called_once_with(UserFlow.waiting_preferences)

    async def test_valid_code_with_dashes(self, db_session):
        from bot.handlers.ally_code import handle_ally_code
        from bot.services.db_service import UserService

        svc = UserService(db_session)
        await svc.get_or_create(9003, "u2", "F", "L")

        msg = make_message("123-456-789", user_id=9003)
        state = AsyncMock(spec=FSMContext)
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()

        await handle_ally_code(msg, state, db_session)

        state.set_state.assert_called_once_with(UserFlow.waiting_preferences)

    async def test_invalid_code_stays_in_same_state(self, db_session):
        from bot.handlers.ally_code import handle_ally_code

        msg = make_message("notacode", user_id=9004)
        state = AsyncMock(spec=FSMContext)
        state.set_state = AsyncMock()

        await handle_ally_code(msg, state, db_session)

        # Should NOT transition state
        state.set_state.assert_not_called()

    async def test_invalid_code_sends_error_message(self, db_session):
        from bot.handlers.ally_code import handle_ally_code

        msg = make_message("abc", user_id=9005)
        state = AsyncMock(spec=FSMContext)
        state.set_state = AsyncMock()

        await handle_ally_code(msg, state, db_session)

        msg.answer.assert_called_once()
        call_text = msg.answer.call_args[0][0]
        assert "ally code" in call_text.lower() or "цифр" in call_text.lower()

    async def test_saves_ally_code_to_state(self, db_session):
        from bot.handlers.ally_code import handle_ally_code
        from bot.services.db_service import UserService

        svc = UserService(db_session)
        await svc.get_or_create(9006, "u5", "F", "L")

        msg = make_message("987654321", user_id=9006)
        state = AsyncMock(spec=FSMContext)
        state.update_data = AsyncMock()
        state.set_state = AsyncMock()

        await handle_ally_code(msg, state, db_session)

        state.update_data.assert_called_once_with(ally_code="987654321")


@pytest.mark.asyncio
class TestKeyboards:
    def test_trust_master_keyboard_has_correct_text(self):
        from bot.keyboards.main import get_trust_master_keyboard
        kb = get_trust_master_keyboard()
        buttons = [btn.text for row in kb.keyboard for btn in row]
        assert any("мастер" in b.lower() for b in buttons)

    def test_analysis_keyboard_has_refresh_button(self):
        from bot.keyboards.main import get_analysis_actions_keyboard
        kb = get_analysis_actions_keyboard("123456789")
        callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        assert any("refresh:123456789" in (c or "") for c in callbacks)

    def test_analysis_keyboard_has_new_analysis_button(self):
        from bot.keyboards.main import get_analysis_actions_keyboard
        kb = get_analysis_actions_keyboard("123456789")
        callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        assert "new_analysis" in callbacks
