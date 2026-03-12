from aiogram.fsm.state import State, StatesGroup


class UserFlow(StatesGroup):
    waiting_ally_code = State()
    waiting_preferences = State()
    analyzing = State()
