"""
Tests for SwgohScraper — unit tests using mocked HTTP responses.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from bot.services.scraper import SwgohScraper, SwgohAccountData


# --- Fixtures ---

MOCK_PROFILE_HTML = """
<html>
<body>
  <h1 class="player-name">TestGohPlayer</h1>
  <div class="player-stat-label">Galactic Power</div>
  <div class="player-stat-value">3,456,789</div>
  <div class="player-stat-label">Character Galactic Power</div>
  <div class="player-stat-value">2,500,000</div>
  <div class="player-stat-label">Ship Galactic Power</div>
  <div class="player-stat-value">956,789</div>
</body>
</html>
"""

MOCK_CHARS_HTML = """
<html>
<body>
  <div class="collection-char" data-unit-name="Darth Vader">
    <div class="collection-char-name">Darth Vader</div>
    <div class="stars">7</div>
    <div class="char-portrait-full-gear-level">G13</div>
    <div class="relic-tier">R7</div>
    <div class="char-portrait-full-power">52,000</div>
    <span class="zeta"></span>
    <span class="zeta"></span>
    <span class="omicron"></span>
  </div>
  <div class="collection-char" data-unit-name="Moff Gideon">
    <div class="collection-char-name">Moff Gideon</div>
    <div class="stars">7</div>
    <div class="char-portrait-full-gear-level">G12</div>
    <div class="relic-tier">R3</div>
    <div class="char-portrait-full-power">31,000</div>
  </div>
</body>
</html>
"""

MOCK_SHIPS_HTML = """
<html>
<body>
  <div class="collection-char" data-unit-name="Executor">
    <div class="collection-char-name">Executor</div>
    <div class="stars">5</div>
    <div class="char-portrait-full-power">120,000</div>
  </div>
</body>
</html>
"""


# --- Helper ---

def make_mock_response(html: str, status: int = 200):
    mock_resp = AsyncMock()
    mock_resp.status = status
    mock_resp.text = AsyncMock(return_value=html)
    ctx_manager = MagicMock()
    ctx_manager.__aenter__ = AsyncMock(return_value=mock_resp)
    ctx_manager.__aexit__ = AsyncMock(return_value=None)
    return ctx_manager


# --- Tests ---

class TestAllyCodeValidation:
    def test_clean_ally_code_strips_dashes(self):
        scraper = SwgohScraper.__new__(SwgohScraper)
        scraper._session = None
        assert scraper._clean_ally_code("123-456-789") == "123456789"

    def test_clean_ally_code_strips_spaces(self):
        scraper = SwgohScraper.__new__(SwgohScraper)
        scraper._session = None
        assert scraper._clean_ally_code("123 456 789") == "123456789"

    def test_clean_ally_code_already_clean(self):
        scraper = SwgohScraper.__new__(SwgohScraper)
        scraper._session = None
        assert scraper._clean_ally_code("123456789") == "123456789"


class TestParseNumber:
    def setup_method(self):
        self.scraper = SwgohScraper.__new__(SwgohScraper)
        self.scraper._session = None

    def test_parse_simple_number(self):
        assert self.scraper._parse_number("12345") == 12345

    def test_parse_comma_separated(self):
        assert self.scraper._parse_number("12,345,678") == 12345678

    def test_parse_empty_string(self):
        assert self.scraper._parse_number("") == 0

    def test_parse_with_spaces(self):
        assert self.scraper._parse_number("1 234 567") == 1234567


class TestProfilePageParsing:
    def setup_method(self):
        self.scraper = SwgohScraper.__new__(SwgohScraper)
        self.scraper._session = None

    def test_parse_player_name(self):
        data = self.scraper._parse_profile_page(MOCK_PROFILE_HTML, "123456789")
        assert data.player_name == "TestGohPlayer"

    def test_parse_ally_code_stored(self):
        data = self.scraper._parse_profile_page(MOCK_PROFILE_HTML, "123456789")
        assert data.ally_code == "123456789"


class TestCharactersPageParsing:
    def setup_method(self):
        self.scraper = SwgohScraper.__new__(SwgohScraper)
        self.scraper._session = None

    def test_parses_character_count(self):
        chars, legends, zetas, omicrons, _ = self.scraper._parse_characters_page(MOCK_CHARS_HTML)
        assert len(chars) == 2

    def test_parses_character_names(self):
        chars, _, _, _, _ = self.scraper._parse_characters_page(MOCK_CHARS_HTML)
        names = [c.name for c in chars]
        assert "Darth Vader" in names

    def test_parses_relic_tier(self):
        chars, _, _, _, _ = self.scraper._parse_characters_page(MOCK_CHARS_HTML)
        vader = next(c for c in chars if "Vader" in c.name)
        assert vader.relic_tier == 7

    def test_counts_zetas(self):
        _, _, zetas, _, _ = self.scraper._parse_characters_page(MOCK_CHARS_HTML)
        assert zetas == 2

    def test_counts_omicrons(self):
        _, _, _, omicrons, _ = self.scraper._parse_characters_page(MOCK_CHARS_HTML)
        assert omicrons == 1


class TestShipsPageParsing:
    def setup_method(self):
        self.scraper = SwgohScraper.__new__(SwgohScraper)
        self.scraper._session = None

    def test_parses_ships(self):
        ships = self.scraper._parse_ships_page(MOCK_SHIPS_HTML)
        assert len(ships) == 1
        assert ships[0].name == "Executor"

    def test_parses_ship_stars(self):
        ships = self.scraper._parse_ships_page(MOCK_SHIPS_HTML)
        assert ships[0].stars == 5


@pytest.mark.asyncio
class TestGetAccountData:
    async def test_invalid_ally_code_raises(self):
        async with SwgohScraper() as scraper:
            with pytest.raises(ValueError, match="Invalid ally code"):
                await scraper.get_account_data("abc123")

    async def test_too_short_code_raises(self):
        async with SwgohScraper() as scraper:
            with pytest.raises(ValueError, match="Invalid ally code"):
                await scraper.get_account_data("12345")

    async def test_fetches_and_aggregates_data(self):
        """Full integration: mocked HTTP -> parsed SwgohAccountData."""
        mock_session = AsyncMock()
        mock_session.get = MagicMock(side_effect=[
            make_mock_response(MOCK_PROFILE_HTML),
            make_mock_response(MOCK_CHARS_HTML),
            make_mock_response(MOCK_SHIPS_HTML),
        ])

        scraper = SwgohScraper(session=mock_session)
        data = await scraper.get_account_data("123456789")

        assert isinstance(data, SwgohAccountData)
        assert data.ally_code == "123456789"
        assert data.player_name == "TestGohPlayer"
        assert len(data.characters) == 2
        assert len(data.ships) == 1

    async def test_404_raises_value_error(self):
        mock_session = AsyncMock()
        mock_session.get = MagicMock(return_value=make_mock_response("", 404))

        scraper = SwgohScraper(session=mock_session)
        with pytest.raises(ValueError, match="not found"):
            await scraper.get_account_data("123456789")


class TestAccountDataProperties:
    def test_game_stage_early(self):
        from bot.services.scraper import SwgohAccountData
        data = SwgohAccountData(ally_code="123456789", gp=2_000_000)
        data.characters = []
        data.legends_unlocked = []
        assert data.game_stage == "early"

    def test_game_stage_mid(self):
        from bot.services.scraper import SwgohAccountData
        data = SwgohAccountData(ally_code="123456789", gp=6_000_000)
        data.characters = []
        data.legends_unlocked = ["Lord Vader", "GL Rey"]
        assert data.game_stage == "mid"

    def test_game_stage_late(self):
        from bot.services.scraper import SwgohAccountData
        data = SwgohAccountData(ally_code="123456789", gp=12_000_000)
        data.characters = []
        data.legends_unlocked = ["L1", "L2", "L3", "L4", "L5"]
        assert data.game_stage == "late"

    def test_relic_high_counts_r6_plus(self):
        from bot.services.scraper import SwgohAccountData, CharacterData
        data = SwgohAccountData(ally_code="123456789")
        data.characters = [
            CharacterData(name="A", relic_tier=7),
            CharacterData(name="B", relic_tier=6),
            CharacterData(name="C", relic_tier=5),
            CharacterData(name="D", relic_tier=3),
            CharacterData(name="E", relic_tier=0),
        ]
        data.legends_unlocked = []
        assert data.relic_high == 2
        assert data.relic_low == 2
        assert data.total_relics == 4

    def test_top_chars_sorted_by_power(self):
        from bot.services.scraper import SwgohAccountData, CharacterData
        data = SwgohAccountData(ally_code="123456789")
        data.characters = [
            CharacterData(name="Weak", power=1000),
            CharacterData(name="Strong", power=50000),
            CharacterData(name="Medium", power=25000),
        ]
        data.legends_unlocked = []
        top = data.top_chars
        assert top[0] == "Strong"
        assert top[1] == "Medium"
