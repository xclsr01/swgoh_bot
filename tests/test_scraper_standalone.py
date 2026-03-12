"""
Standalone scraper tests — only requires beautifulsoup4 + lxml (stdlib only).
Run with: python -m pytest tests/test_scraper_standalone.py
"""
import sys
import os
import re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Minimal stubs so we can import scraper without aiogram/sqlalchemy
import types

# Stub out missing modules
for mod_name in ["aiogram", "sqlalchemy", "openai", "aiohttp", "asyncpg"]:
    if mod_name not in sys.modules:
        sys.modules[mod_name] = types.ModuleType(mod_name)
        for sub in ["ext", "ext.asyncio", "orm", "types", "filters", "fsm",
                    "fsm.state", "fsm.context", "fsm.storage", "fsm.storage.memory"]:
            full = f"{mod_name}.{sub}"
            sys.modules[full] = types.ModuleType(full)


# Now import the scraper parsing logic directly (no async needed)
from bs4 import BeautifulSoup


# ---- Inline scrapers logic for isolated testing ----

def parse_number(text: str) -> int:
    cleaned = re.sub(r"[^\d]", "", text)
    return int(cleaned) if cleaned else 0


def clean_ally_code(code: str) -> str:
    return re.sub(r"[\s\-]", "", code.strip())


# ---- Test data ----

PROFILE_HTML = """
<html><body>
  <h1 class="player-name">Jedi Master Goher</h1>
  <div class="player-stat-label">Galactic Power</div>
  <div class="player-stat-value">5,123,456</div>
  <div class="player-stat-label">Character Galactic Power</div>
  <div class="player-stat-value">3,500,000</div>
  <div class="player-stat-label">Ship Galactic Power</div>
  <div class="player-stat-value">1,623,456</div>
</body></html>
"""

CHARS_HTML = """
<html><body>
  <div class="collection-char" data-unit-name="Emperor Palpatine">
    <div class="collection-char-name">Emperor Palpatine</div>
    <div class="stars">7</div>
    <div class="char-portrait-full-gear-level">G13</div>
    <div class="relic-tier">R8</div>
    <div class="char-portrait-full-power">58,000</div>
    <span class="zeta"></span><span class="zeta"></span><span class="zeta"></span>
    <span class="omicron"></span>
  </div>
  <div class="collection-char" data-unit-name="Darth Revan">
    <div class="collection-char-name">Darth Revan</div>
    <div class="stars">7</div>
    <div class="char-portrait-full-gear-level">G13</div>
    <div class="relic-tier">R5</div>
    <div class="char-portrait-full-power">47,000</div>
    <span class="zeta"></span>
  </div>
  <div class="collection-char" data-unit-name="Weak Unit">
    <div class="collection-char-name">Weak Unit</div>
    <div class="stars">3</div>
    <div class="char-portrait-full-gear-level">G7</div>
    <div class="char-portrait-full-power">8,000</div>
  </div>
</body></html>
"""

SHIPS_HTML = """
<html><body>
  <div class="collection-char" data-unit-name="Executor">
    <div class="collection-char-name">Executor</div>
    <div class="stars">5</div>
    <div class="char-portrait-full-power">150,000</div>
  </div>
  <div class="collection-char" data-unit-name="Tie Advanced">
    <div class="collection-char-name">Tie Advanced</div>
    <div class="stars">7</div>
    <div class="char-portrait-full-power">22,000</div>
  </div>
</body></html>
"""


# ========================
# TEST: parse_number
# ========================

class TestParseNumber:
    def test_simple(self):
        assert parse_number("12345") == 12345

    def test_comma_separated(self):
        assert parse_number("5,123,456") == 5123456

    def test_empty(self):
        assert parse_number("") == 0

    def test_with_spaces(self):
        assert parse_number("1 234 567") == 1234567

    def test_mixed(self):
        assert parse_number("GP: 3,456,789") == 3456789


# ========================
# TEST: clean_ally_code
# ========================

class TestCleanAllyCode:
    def test_strips_dashes(self):
        assert clean_ally_code("123-456-789") == "123456789"

    def test_strips_spaces(self):
        assert clean_ally_code("123 456 789") == "123456789"

    def test_already_clean(self):
        assert clean_ally_code("123456789") == "123456789"

    def test_strips_leading_trailing_spaces(self):
        assert clean_ally_code("  123456789  ") == "123456789"


# ========================
# TEST: Profile parsing
# ========================

class TestProfileParsing:
    def setup_method(self):
        self.soup = BeautifulSoup(PROFILE_HTML, "lxml")

    def test_parse_player_name(self):
        name_el = self.soup.select_one("h1.player-name")
        assert name_el is not None
        assert name_el.get_text(strip=True) == "Jedi Master Goher"

    def test_parse_gp_from_stat_block(self):
        labels = self.soup.select(".player-stat-label")
        values = self.soup.select(".player-stat-value")
        gp = 0
        for label, value in zip(labels, values):
            if "galactic power" in label.get_text(strip=True).lower():
                gp = parse_number(value.get_text(strip=True))
                break
        assert gp == 5_123_456

    def test_parse_character_gp(self):
        labels = self.soup.select(".player-stat-label")
        values = self.soup.select(".player-stat-value")
        char_gp = 0
        for label, value in zip(labels, values):
            if "character" in label.get_text(strip=True).lower():
                char_gp = parse_number(value.get_text(strip=True))
                break
        assert char_gp == 3_500_000


# ========================
# TEST: Characters parsing
# ========================

class TestCharactersParsing:
    def setup_method(self):
        self.soup = BeautifulSoup(CHARS_HTML, "lxml")

    def test_finds_all_character_cards(self):
        cards = self.soup.select(".collection-char")
        assert len(cards) == 3

    def test_parses_character_names(self):
        cards = self.soup.select(".collection-char")
        names = [c.get("data-unit-name") for c in cards]
        assert "Emperor Palpatine" in names
        assert "Darth Revan" in names

    def test_parses_relic_tiers(self):
        cards = self.soup.select(".collection-char")
        for card in cards:
            name = card.get("data-unit-name", "")
            relic_el = card.select_one(".relic-tier")
            if relic_el and "Palpatine" in name:
                match = re.search(r"R?(\d+)", relic_el.get_text(strip=True), re.I)
                assert match and int(match.group(1)) == 8

    def test_counts_zetas_across_all_chars(self):
        total_zetas = len(self.soup.select(".zeta"))
        assert total_zetas == 4  # 3 on Palp + 1 on Revan

    def test_counts_omicrons(self):
        total_omicrons = len(self.soup.select(".omicron"))
        assert total_omicrons == 1

    def test_parses_power_values(self):
        cards = self.soup.select(".collection-char")
        powers = []
        for card in cards:
            power_el = card.select_one(".char-portrait-full-power")
            if power_el:
                powers.append(parse_number(power_el.get_text(strip=True)))
        assert 58000 in powers
        assert 47000 in powers

    def test_top_chars_sorted_descending(self):
        cards = self.soup.select(".collection-char")
        char_powers = []
        for card in cards:
            name = card.get("data-unit-name", "")
            power_el = card.select_one(".char-portrait-full-power")
            if power_el:
                char_powers.append((name, parse_number(power_el.get_text(strip=True))))
        sorted_chars = sorted(char_powers, key=lambda x: x[1], reverse=True)
        assert sorted_chars[0][0] == "Emperor Palpatine"


# ========================
# TEST: Ships parsing
# ========================

class TestShipsParsing:
    def setup_method(self):
        self.soup = BeautifulSoup(SHIPS_HTML, "lxml")

    def test_finds_all_ships(self):
        cards = self.soup.select(".collection-char")
        assert len(cards) == 2

    def test_parses_ship_names(self):
        cards = self.soup.select(".collection-char")
        names = [c.get("data-unit-name") for c in cards]
        assert "Executor" in names

    def test_parses_ship_stars(self):
        cards = self.soup.select(".collection-char")
        for card in cards:
            if card.get("data-unit-name") == "Executor":
                stars_el = card.select_one(".stars")
                if stars_el:
                    match = re.search(r"(\d)", stars_el.get_text(strip=True))
                    assert match and int(match.group(1)) == 5

    def test_top_ship_has_highest_power(self):
        cards = self.soup.select(".collection-char")
        ship_powers = {}
        for card in cards:
            name = card.get("data-unit-name", "")
            power_el = card.select_one(".char-portrait-full-power")
            if power_el:
                ship_powers[name] = parse_number(power_el.get_text(strip=True))
        top = max(ship_powers, key=ship_powers.get)
        assert top == "Executor"


# ========================
# TEST: Game stage logic
# ========================

class TestGameStageLogic:
    def _stage(self, gp_millions: float, legend_count: int) -> str:
        gp = gp_millions * 1_000_000
        if gp >= 10_000_000 and legend_count >= 5:
            return "late"
        elif gp >= 5_000_000 and legend_count >= 2:
            return "mid"
        return "early"

    def test_early_game_low_gp(self):
        assert self._stage(2.0, 0) == "early"

    def test_early_game_high_gp_no_legends(self):
        assert self._stage(6.0, 1) == "early"

    def test_mid_game(self):
        assert self._stage(5.5, 2) == "mid"

    def test_late_game(self):
        assert self._stage(12.0, 5) == "late"

    def test_boundary_mid_needs_both_conditions(self):
        # High GP but only 1 legend -> still early
        assert self._stage(8.0, 1) == "early"


# ========================
# TEST: Relic counting
# ========================

class TestRelicCounting:
    def _count_relics(self, tiers: list[int]) -> dict:
        high = sum(1 for t in tiers if t >= 6)
        low = sum(1 for t in tiers if 1 <= t <= 5)
        total = sum(1 for t in tiers if t > 0)
        return {"high": high, "low": low, "total": total}

    def test_count_high_relics(self):
        result = self._count_relics([7, 8, 6, 5, 3, 0])
        assert result["high"] == 3

    def test_count_low_relics(self):
        result = self._count_relics([7, 8, 6, 5, 3, 0])
        assert result["low"] == 2

    def test_total_relics_excludes_zero(self):
        result = self._count_relics([7, 0, 3, 0])
        assert result["total"] == 2

    def test_all_zero(self):
        result = self._count_relics([0, 0, 0])
        assert result["high"] == 0
        assert result["low"] == 0
        assert result["total"] == 0


# ========================
# TEST: Ally code validation
# ========================

class TestAllyCodeValidation:
    PATTERN = re.compile(r"^\d{3}[-\s]?\d{3}[-\s]?\d{3}$")

    def _is_valid(self, code: str) -> bool:
        clean = clean_ally_code(code)
        return bool(re.match(r"^\d{9}$", clean))

    def test_valid_plain(self):
        assert self._is_valid("123456789")

    def test_valid_with_dashes(self):
        assert self._is_valid("123-456-789")

    def test_valid_with_spaces(self):
        assert self._is_valid("123 456 789")

    def test_invalid_letters(self):
        assert not self._is_valid("abc123456")

    def test_invalid_too_short(self):
        assert not self._is_valid("12345")

    def test_invalid_too_long(self):
        assert not self._is_valid("1234567890")

    def test_invalid_empty(self):
        assert not self._is_valid("")


if __name__ == "__main__":
    import unittest

    # Run tests without pytest if needed
    classes = [
        TestParseNumber, TestCleanAllyCode, TestProfileParsing,
        TestCharactersParsing, TestShipsParsing, TestGameStageLogic,
        TestRelicCounting, TestAllyCodeValidation,
    ]
    total = passed = failed = 0
    for cls in classes:
        obj = cls()
        for name in dir(cls):
            if name.startswith("test_"):
                total += 1
                try:
                    if hasattr(obj, "setup_method"):
                        obj.setup_method()
                    getattr(obj, name)()
                    passed += 1
                    print(f"  ✅ {cls.__name__}::{name}")
                except AssertionError as e:
                    failed += 1
                    print(f"  ❌ {cls.__name__}::{name}: {e}")
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed")
