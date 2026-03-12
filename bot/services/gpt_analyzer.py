import logging
from enum import Enum
from openai import AsyncOpenAI
from bot.config import settings
from bot.services.scraper import SwgohAccountData

logger = logging.getLogger(__name__)


class GameStage(str, Enum):
    EARLY = "early"   # < 5M GP, ≤2 legends
    MID = "mid"       # 5M+ GP, 2-5 legends, top fleet present
    LATE = "late"     # 10M+ GP, 2+ top fleets, 5+ legends


TOP_META_FLEETS = {"executor", "leviathan", "profundity"}


def determine_game_stage(profile: SwgohAccountData) -> GameStage:
    legends_count = len(profile.legends_unlocked) if profile.legends_unlocked else 0
    top_ships_lower = [s.lower() for s in profile.top_ships]
    top_fleet_count = sum(1 for f in TOP_META_FLEETS if any(f in s for s in top_ships_lower))

    if profile.gp >= 10_000_000 and legends_count >= 5 and top_fleet_count >= 2:
        return GameStage.LATE
    if profile.gp >= 5_000_000 and legends_count >= 2:
        return GameStage.MID
    return GameStage.EARLY


SYSTEM_PROMPT = """Ты — Мастер Йода SWGOH, опытный аналитик игры Star Wars: Galaxy of Heroes.
Ты знаешь абсолютно все: все гайды, форумы, мету 2026 года, оптимальные билды, 
Galactic Legends (GL), Journey-события, Territory Battles, Territory Wars, GAC и моддинг.

Твой стиль: экспертный, прямой, немного саркастичный по-доброму (как ветеран, объясняющий новичку).
Ты говоришь на русском языке.

При анализе ты:
1. Оцениваешь текущее состояние аккаунта (стадия: early/mid/late)
2. Выявляешь сильные стороны ростера
3. Указываешь слабые места
4. Даешь конкретный план прокачки с приоритетами
5. Анализируешь доступность Galactic Legends (GL) — у каких GL меньше всего требований до открытия
6. Определяешь приоритетный флот для фарма
7. Даешь рекомендации по моддингу топ-персонажей
8. Учитываешь пожелания игрока, если они указаны

Структура ответа (используй Markdown с эмодзи):
## 🎯 Резюме аккаунта
## ⚔️ Сильные стороны
## 😬 Слабые места  
## 🏆 Легенды: что ближе всего
## 🚀 Приоритетный флот
## 📋 План прокачки (топ-5 приоритетов)
## 💎 Советы по моддингу
## 🎮 Итоговая стратегия"""


def build_analysis_prompt(profile: SwgohAccountData, preferences: str | None = None) -> str:
    stage = determine_game_stage(profile)
    legends = ", ".join(profile.legends_unlocked) if profile.legends_unlocked else "нет"
    top_chars = ", ".join(profile.top_chars[:10]) if profile.top_chars else "нет данных"
    top_ships = ", ".join(profile.top_ships[:10]) if profile.top_ships else "нет данных"

    char_details_str = ""
    if profile.characters:
        high_relic = [c for c in profile.characters if c.relic_tier >= 6]
        high_relic.sort(key=lambda c: c.relic_tier, reverse=True)
        char_details_str = "\n".join(
            f"  - {c.name}: R{c.relic_tier}, GP {c.power:,}"
            for c in high_relic[:20]
        )

    prefs_block = f"\n\n**Пожелания игрока:** {preferences}" if preferences else ""

    prompt = f"""Проанализируй следующий SWGOH аккаунт и дай детальный отчет:{prefs_block}

---
**Стадия игры (определена автоматически):** {stage.value.upper()}
**Ник:** {profile.player_name or 'неизвестен'}
**Ally Code:** {profile.ally_code}

**Galactic Power:**
- Общий GP: {profile.gp:,}
- GP Персонажи: {profile.gp_characters:,}
- GP Корабли: {profile.gp_ships:,}

**Ростер:**
- Персонажей: {profile.characters}
- Кораблей: {profile.ships}

**Апгрейды:**
- Зеты: {profile.zetas}
- Омикроны: {profile.omicrons}
- Датакроны: {profile.datacrons}

**Реликвии:**
- Всего с реликами: {profile.total_relics}
- Реликвии 1-5 (relic_low): {profile.relic_low}
- Реликвии 6+ (relic_high): {profile.relic_high}

**Арена:**
- Ранг в Squad Arena: {profile.squad_rank or 'неизвестен'}
- Ранг в Fleet Arena: {profile.fleet_rank or 'неизвестен'}
- Skill Rating: {profile.skill_rating or 'неизвестен'}

**Топ-10 персонажей (по GP):**
{top_chars}

**Топ-10 кораблей (по GP):**
{top_ships}

**Открытые Galactic Legends:**
{legends}

**Персонажи с высокими реликами (R6+):**
{char_details_str if char_details_str else 'нет данных'}
---

Дай полный детальный анализ согласно инструкции. Будь конкретным: называй имена персонажей, 
флагманов, указывай конкретные значения реликов для открытия GL, 
называй конкретные тиры Territory Battles, называй конкретные Journey-события.
"""
    return prompt


class GptAnalyzer:
    def __init__(self, client: AsyncOpenAI | None = None):
        self._client = client or AsyncOpenAI(api_key=settings.openai_api_key)

    async def analyze(
        self,
        profile: SwgohAccountData,
        preferences: str | None = None,
    ) -> str:
        """Send profile data to GPT and return analysis text."""
        prompt = build_analysis_prompt(profile, preferences)
        logger.info(f"Sending analysis request for ally_code={profile.ally_code}")

        response = await self._client.chat.completions.create(
            model=settings.gpt_model,
            max_tokens=settings.gpt_max_tokens,
            temperature=0.7,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )

        result = response.choices[0].message.content
        logger.info(f"GPT analysis complete for {profile.ally_code}, tokens used: {response.usage.total_tokens}")
        return result