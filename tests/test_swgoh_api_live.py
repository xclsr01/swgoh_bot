"""
Live network test — проверяет реальную доступность swgoh.gg JSON API.
Запускать: pytest tests/test_swgoh_api_live.py -v -s

Если тесты падают (403/404/timeout) — API недоступен, удали:
  - этот файл
  - метод _get_via_api() и _parse_api_response() из bot/services/scraper.py
"""
import pytest
import aiohttp

ALLY_CODE = "896861466"
API_URL = f"https://swgoh.gg/api/players/{ALLY_CODE}/"
PROFILE_URL = f"https://swgoh.gg/p/{ALLY_CODE}/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


@pytest.mark.asyncio
async def test_api_returns_200():
    """API должен вернуть 200 и JSON с данными игрока."""
    async with aiohttp.ClientSession() as session:
        async with session.get(API_URL, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            assert resp.status == 200, (
                f"API вернул {resp.status}. "
                f"Если 403/404 — публичный API закрыт, удали API-стратегию из scraper.py"
            )


@pytest.mark.asyncio
async def test_api_returns_valid_json():
    """Ответ должен содержать поля name и galactic_power."""
    async with aiohttp.ClientSession() as session:
        async with session.get(API_URL, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            assert resp.status == 200, f"HTTP {resp.status}"
            data = await resp.json(content_type=None)
            assert "name" in data, f"Нет поля 'name' в ответе: {list(data.keys())}"
            assert "galactic_power" in data, f"Нет поля 'galactic_power': {list(data.keys())}"
            assert data["galactic_power"] > 0, "galactic_power = 0"