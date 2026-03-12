"""
SWGOH.GG scraper — collects player profile, characters and ships data.
Uses aiohttp + BeautifulSoup. Handles rate-limiting with retries.
"""
import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Optional

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://swgoh.gg/p/{ally_code}"
CHARS_URL = "https://swgoh.gg/p/{ally_code}/characters/"
SHIPS_URL = "https://swgoh.gg/p/{ally_code}/ships/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Cache-Control": "max-age=0",
}

KNOWN_LEGENDS = {
    "SITH_ETERNAL_EMPEROR", "LORDVADER", "GLEADER", "EXECUTOR",
    "CAPITALCHIMAERA", "SUPREMELEADERKYLOREN", "JABBATHEHUTT",
    "BENKENOBI", "PROFUNDITY", "CAPITALMOTHMA", "COMMANDERluke",
    "OLDREPUBLICKENOBI", "MAULS_SCIMITAR",
}

LEGEND_NAMES = {
    "SITH_ETERNAL_EMPEROR": "Sith Eternal Emperor",
    "LORDVADER": "Lord Vader",
    "GLEADER": "Galactic Legend Rey",
    "EXECUTOR": "Executor (Capital Ship)",
    "CAPITALCHIMAERA": "Chimaera (Capital Ship)",
    "SUPREMELEADERKYLOREN": "Supreme Leader Kylo Ren",
    "JABBATHEHUTT": "Jabba the Hutt",
    "BENKENOBI": "Ben Solo",
    "PROFUNDITY": "Profundity (Capital Ship)",
    "CAPITALMOTHMA": "Mon Mothma (Capital Ship)",
    "COMMANDERluke": "Commander Luke Skywalker",
    "OLDREPUBLICKENOBI": "Old Republic Obi-Wan",
    "MAULS_SCIMITAR": "Scimitar (Capital Ship)",
}


@dataclass
class CharacterData:
    name: str
    gear_level: int = 0
    relic_tier: int = 0
    power: int = 0
    stars: int = 0
    is_legend: bool = False


@dataclass
class ShipData:
    name: str
    stars: int = 0
    power: int = 0


@dataclass
class SwgohAccountData:
    ally_code: str
    player_name: str = ""
    gp: int = 0
    gp_characters: int = 0
    gp_ships: int = 0
    squad_rank: Optional[int] = None
    fleet_rank: Optional[int] = None
    skill_rating: Optional[int] = None
    characters: list[CharacterData] = field(default_factory=list)
    ships: list[ShipData] = field(default_factory=list)
    zetas: int = 0
    omicrons: int = 0
    datacrons: int = 0
    legends_unlocked: list[str] = field(default_factory=list)

    @property
    def total_relics(self) -> int:
        return sum(1 for c in self.characters if c.relic_tier > 0)

    @property
    def relic_low(self) -> int:
        return sum(1 for c in self.characters if 1 <= c.relic_tier <= 5)

    @property
    def relic_high(self) -> int:
        return sum(1 for c in self.characters if c.relic_tier >= 6)

    @property
    def game_stage(self) -> str:
        legend_count = len(self.legends_unlocked)
        gp_m = self.gp / 1_000_000
        if gp_m >= 10 and legend_count >= 5:
            return "late"
        elif gp_m >= 5 and legend_count >= 2:
            return "mid"
        else:
            return "early"

    @property
    def top_chars(self) -> list[str]:
        sorted_chars = sorted(self.characters, key=lambda c: c.power, reverse=True)
        return [c.name for c in sorted_chars[:10]]

    @property
    def top_ships(self) -> list[str]:
        sorted_ships = sorted(self.ships, key=lambda s: s.power, reverse=True)
        return [s.name for s in sorted_ships[:5]]


class SwgohScraper:
    def __init__(self, session: Optional[aiohttp.ClientSession] = None):
        self._session = session
        self._own_session = session is None

    async def __aenter__(self):
        if self._own_session:
            connector = aiohttp.TCPConnector(ssl=True, limit=5)
            self._session = aiohttp.ClientSession(
                headers=HEADERS,
                connector=connector,
                cookie_jar=aiohttp.CookieJar(),
            )
        return self

    async def __aexit__(self, *args):
        if self._own_session and self._session:
            await self._session.close()

    async def _fetch(self, url: str, retries: int = 4) -> str:
        """Fetch URL with retry + exponential backoff."""
        for attempt in range(retries):
            try:
                logger.info(f"Fetching (attempt {attempt + 1}): {url}")
                async with self._session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=45),
                    allow_redirects=True,
                ) as resp:
                    logger.info(f"HTTP {resp.status} for {url}")
                    if resp.status == 200:
                        return await resp.text()
                    elif resp.status == 429:
                        wait = 5 * (2 ** attempt)  # 5s, 10s, 20s, 40s
                        logger.warning(f"Rate limited (429) on {url}, waiting {wait}s")
                        await asyncio.sleep(wait)
                    elif resp.status == 403:
                        wait = 3 * (attempt + 1)
                        logger.warning(f"Forbidden (403) on {url}, waiting {wait}s")
                        await asyncio.sleep(wait)
                    elif resp.status == 404:
                        raise ValueError(f"Profile not found: {url}")
                    else:
                        logger.warning(f"Unexpected HTTP {resp.status} for {url}")
                        await asyncio.sleep(2)
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                if attempt == retries - 1:
                    raise RuntimeError(f"Failed to fetch {url} after {retries} retries: {e}")
                wait = 3 * (attempt + 1)
                logger.warning(f"Request error ({e}), retry {attempt + 1}/{retries} in {wait}s")
                await asyncio.sleep(wait)
        raise RuntimeError(f"Failed to fetch {url} after {retries} retries")

    def _clean_ally_code(self, ally_code: str) -> str:
        """Strip dashes/spaces from ally code."""
        return re.sub(r"[\s\-]", "", ally_code.strip())

    def _parse_number(self, text: str) -> int:
        """Parse number string like '12,345,678' -> 12345678."""
        cleaned = re.sub(r"[^\d]", "", text)
        return int(cleaned) if cleaned else 0

    def _parse_profile_page(self, html: str, ally_code: str) -> SwgohAccountData:
        """Parse main profile page for GP, rank, player name."""
        soup = BeautifulSoup(html, "lxml")
        data = SwgohAccountData(ally_code=ally_code)

        # Player name
        name_el = soup.select_one("h1.player-name, .player-name, h1")
        if name_el:
            data.player_name = name_el.get_text(strip=True)

        # Galactic Power — look for stat blocks
        gp_blocks = soup.find_all(string=re.compile(r"Galactic Power", re.I))
        for block in gp_blocks:
            parent = block.find_parent()
            if parent:
                # Try to find sibling or nearby number
                container = parent.find_parent()
                if container:
                    nums = container.find_all(string=re.compile(r"[\d,]{4,}"))
                    if nums:
                        data.gp = self._parse_number(nums[0])
                        break

        # GP from stat grid (newer swgoh.gg layout)
        stat_items = soup.select(".player-stat-value, .collection-info-stat-value")
        stat_labels = soup.select(".player-stat-label, .collection-info-stat-label")
        for label, value in zip(stat_labels, stat_items):
            label_text = label.get_text(strip=True).lower()
            value_text = value.get_text(strip=True)
            if "galactic power" in label_text:
                data.gp = self._parse_number(value_text)
            elif "character" in label_text and "power" in label_text:
                data.gp_characters = self._parse_number(value_text)
            elif "ship" in label_text and "power" in label_text:
                data.gp_ships = self._parse_number(value_text)

        # Fallback: search for large numbers near "GP"
        if data.gp == 0:
            all_text = soup.get_text()
            gp_match = re.search(r"Galactic Power[^\d]*?([\d,]+)", all_text, re.I)
            if gp_match:
                data.gp = self._parse_number(gp_match.group(1))

        # Arena ranks
        arena_blocks = soup.find_all(string=re.compile(r"Squad Arena|Character Arena", re.I))
        for block in arena_blocks:
            container = block.find_parent()
            if container:
                rank_match = re.search(r"#?([\d,]+)", container.get_text())
                if rank_match:
                    data.squad_rank = int(rank_match.group(1).replace(",", ""))
                    break

        fleet_blocks = soup.find_all(string=re.compile(r"Fleet Arena", re.I))
        for block in fleet_blocks:
            container = block.find_parent()
            if container:
                rank_match = re.search(r"#?([\d,]+)", container.get_text())
                if rank_match:
                    data.fleet_rank = int(rank_match.group(1).replace(",", ""))
                    break

        return data

    def _parse_characters_page(self, html: str) -> tuple[list[CharacterData], list[str], int, int, int]:
        """
        Returns: (characters, legends_unlocked, zetas, omicrons, datacrons)
        """
        soup = BeautifulSoup(html, "lxml")
        characters = []
        legends_unlocked = []
        zetas = 0
        omicrons = 0
        datacrons = 0

        # Each character card
        char_cards = soup.select(".collection-char, .character-card, [data-unit-name]")

        for card in char_cards:
            name = ""
            # Try multiple selectors
            name_el = card.select_one(".collection-char-name, .character-name, [data-unit-name]")
            if name_el:
                name = name_el.get("data-unit-name") or name_el.get_text(strip=True)

            if not name:
                continue

            char = CharacterData(name=name)

            # Stars
            stars_el = card.select_one(".stars, .unit-stars")
            if stars_el:
                star_text = stars_el.get_text(strip=True)
                star_match = re.search(r"(\d)", star_text)
                if star_match:
                    char.stars = int(star_match.group(1))

            # Gear level
            gear_el = card.select_one(".char-portrait-full-gear-level, .gear-level")
            if gear_el:
                gear_text = gear_el.get_text(strip=True)
                gear_match = re.search(r"(\d+)", gear_text)
                if gear_match:
                    char.gear_level = int(gear_match.group(1))

            # Relic tier
            relic_el = card.select_one(".relic-tier, [class*='relic']")
            if relic_el:
                relic_text = relic_el.get_text(strip=True)
                relic_match = re.search(r"R?(\d+)", relic_text, re.I)
                if relic_match:
                    char.relic_tier = int(relic_match.group(1))

            # Power
            power_el = card.select_one(".char-portrait-full-power, .unit-power")
            if power_el:
                char.power = self._parse_number(power_el.get_text(strip=True))

            # Check for legend
            char_upper = name.upper().replace(" ", "_").replace("'", "").replace("-", "_")
            if any(leg in char_upper for leg in KNOWN_LEGENDS):
                char.is_legend = True
                if char.stars >= 7:
                    legends_unlocked.append(name)

            # Zeta count
            zeta_els = card.select(".zeta, [class*='zeta']")
            zetas += len(zeta_els)

            # Omicron count
            omi_els = card.select(".omicron, [class*='omicron']")
            omicrons += len(omi_els)

            characters.append(char)

        # Datacrons - usually on profile page but check here too
        datacron_els = soup.select("[class*='datacron']")
        datacrons = len(datacron_els)

        return characters, legends_unlocked, zetas, omicrons, datacrons

    def _parse_ships_page(self, html: str) -> list[ShipData]:
        """Parse ships page."""
        soup = BeautifulSoup(html, "lxml")
        ships = []

        ship_cards = soup.select(".collection-char, .ship-card, [data-unit-name]")
        for card in ship_cards:
            name = ""
            name_el = card.select_one(".collection-char-name, .ship-name, [data-unit-name]")
            if name_el:
                name = name_el.get("data-unit-name") or name_el.get_text(strip=True)

            if not name:
                continue

            ship = ShipData(name=name)

            stars_el = card.select_one(".stars, .unit-stars")
            if stars_el:
                star_text = stars_el.get_text(strip=True)
                star_match = re.search(r"(\d)", star_text)
                if star_match:
                    ship.stars = int(star_match.group(1))

            power_el = card.select_one(".char-portrait-full-power, .unit-power")
            if power_el:
                ship.power = self._parse_number(power_el.get_text(strip=True))

            ships.append(ship)

        return ships

    async def get_account_data(self, ally_code: str) -> SwgohAccountData:
        """
        Main method: fetch and parse all pages for an ally code.
        Returns SwgohAccountData with full roster info.
        """
        clean_code = self._clean_ally_code(ally_code)
        if not re.match(r"^\d{9}$", clean_code):
            raise ValueError(f"Invalid ally code format: {ally_code!r}. Must be 9 digits.")

        profile_url = BASE_URL.format(ally_code=clean_code)
        chars_url = CHARS_URL.format(ally_code=clean_code)
        ships_url = SHIPS_URL.format(ally_code=clean_code)

        logger.info(f"Fetching profile for {clean_code}")

        # Fetch pages sequentially with delays — prevents bot-detection on swgoh.gg
        profile_html = await self._fetch(profile_url)
        await asyncio.sleep(1.5)
        chars_html = await self._fetch(chars_url)
        await asyncio.sleep(1.5)
        ships_html = await self._fetch(ships_url)

        data = self._parse_profile_page(profile_html, clean_code)
        characters, legends, zetas, omicrons, datacrons = self._parse_characters_page(chars_html)
        ships = self._parse_ships_page(ships_html)

        data.characters = characters
        data.legends_unlocked = legends
        data.zetas = zetas
        data.omicrons = omicrons
        data.datacrons = datacrons
        data.ships = ships

        logger.info(
            f"Parsed {clean_code}: GP={data.gp}, chars={len(characters)}, "
            f"ships={len(ships)}, legends={legends}"
        )
        return data