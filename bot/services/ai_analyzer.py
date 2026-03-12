"""
AI Analyzer — sends account data to ChatGPT and returns detailed analysis.
"""
import logging
from openai import AsyncOpenAI

from bot.services.scraper import SwgohAccountData

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты — опытный аналитик и стратег по игре Star Wars: Galaxy of Heroes (SWGOH).
Ты изучил все гайды, форумы, тир-листы, мету 2025-2026 года.
Ты говоришь на русском языке с юмором и харизмой, но при этом даёшь конкретные и полезные советы.
Обращаешься к игроку неформально — "гохер", используешь игровые термины.
Твой стиль — Мудрый Джедай с чувством юмора."""


def _build_analysis_prompt(data: SwgohAccountData, user_preferences: str) -> str:
    gp_m = data.gp / 1_000_000
    chars_summary = "\n".join(
        f"  - {c.name}: Gear {c.gear_level}, Relic {c.relic_tier}, Power {c.power:,}, Stars {c.stars}"
        for c in sorted(data.characters, key=lambda x: x.power, reverse=True)[:30]
    ) or "  Нет данных"

    ships_summary = "\n".join(
        f"  - {s.name}: Stars {s.stars}, Power {s.power:,}"
        for s in sorted(data.ships, key=lambda x: x.power, reverse=True)[:15]
    ) or "  Нет данных"

    legends_text = ", ".join(data.legends_unlocked) if data.legends_unlocked else "Нет легенд"

    preferences_text = (
        user_preferences.strip()
        if user_preferences.strip() and user_preferences.strip().lower() != "я доверяю твоему выбору, мастер"
        else "Игрок доверяет твоему выбору — подбери оптимальную стратегию сам на основе ростера и меты 2026."
    )

    return f"""
Проанализируй аккаунт SWGOH игрока и дай детальные рекомендации.

=== ДАННЫЕ АККАУНТА ===
Ally Code: {data.ally_code}
Имя игрока: {data.player_name}
Galactic Power: {gp_m:.2f}M ({data.gp:,})
  - Персонажи GP: {data.gp_characters:,}
  - Флот GP: {data.gp_ships:,}
Стадия игры: {data.game_stage.upper()}
Количество персонажей: {len(data.characters)}
Количество кораблей: {len(data.ships)}
Реликты всего: {data.total_relics} (R1-R5: {data.relic_low}, R6+: {data.relic_high})
Зеты: {data.zetas}
Омикроны: {data.omicrons}
Датакроны: {data.datacrons}
Ранг Арены (персонажи): {data.squad_rank or 'неизвестно'}
Ранг Флота: {data.fleet_rank or 'неизвестно'}
Skill Rating: {data.skill_rating or 'неизвестно'}
Легенды разблокированы: {legends_text}

=== ТОП ПЕРСОНАЖЕЙ (по силе) ===
{chars_summary}

=== ТОП КОРАБЛЕЙ (по силе) ===
{ships_summary}

=== ПОЖЕЛАНИЯ ИГРОКА ===
{preferences_text}

=== ЗАДАНИЕ ===
Составь детальное резюме и план развития, включая:

1. **САММАРИ АККАУНТА** — кратко опиши текущее состояние, сильные и слабые стороны, стадию игры.

2. **АНАЛИЗ ФЛОТА** — какой флот есть сейчас, какой собрать приоритетнее (Executor/Leviathan/Profundity), какие корабли нужны под флагман.

3. **ЛЕГЕНДЫ И JOURNEY ГИРОЕИ** — какие Galactic Legends уже открыты, до каких ближе всего, что нужно прокачать для открытия следующей.

4. **РЕКОМЕНДАЦИИ ПО РЕЛИКТАМ** — кому поднять реликты в первую очередь (какие персонажи приоритетны для меты).

5. **ПРИОРИТЕТЫ ПРОКАЧКИ** — топ-5 персонажей/отрядов для развития с объяснением почему.

6. **МОДИНГ** — рекомендации по модам для ключевых персонажей.

7. **ИТОГОВЫЙ ПЛАН** — конкретный пошаговый план действий на ближайшие 1-3 месяца.

Будь конкретным, давай реальные советы на основе меты 2026 года. Пиши живо, с огоньком!
""".strip()


class AIAnalyzer:
    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def analyze(self, account_data: SwgohAccountData, user_preferences: str = "") -> str:
        """Run GPT analysis on account data. Returns formatted analysis string."""
        prompt = _build_analysis_prompt(account_data, user_preferences)

        logger.info(f"Sending analysis request for ally_code={account_data.ally_code}")
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=3000,
            temperature=0.7,
        )

        result = response.choices[0].message.content
        logger.info(f"Analysis complete for ally_code={account_data.ally_code}, tokens={response.usage.total_tokens}")
        return result

    async def analyze_with_streaming(self, account_data: SwgohAccountData, user_preferences: str = ""):
        """Generator — yields text chunks for streaming output."""
        prompt = _build_analysis_prompt(account_data, user_preferences)

        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=3000,
            temperature=0.7,
            stream=True,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content
