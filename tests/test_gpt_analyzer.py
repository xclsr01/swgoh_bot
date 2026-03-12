"""
Tests for bot/services/gpt_analyzer.py

Covers:
- determine_game_stage logic
- build_analysis_prompt content
- GptAnalyzer.analyze (mocked OpenAI)
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from bot.services.scraper import SwgohAccountData, CharacterData, ShipData
from bot.services.gpt_analyzer import (
    determine_game_stage,
    build_analysis_prompt,
    GptAnalyzer,
    GameStage,
    SYSTEM_PROMPT,
)


# ------------------------------------------------------------------ #
#  Fixtures                                                            #
# ------------------------------------------------------------------ #

def make_profile(
    gp: int = 3_000_000,
    legends: list[str] | None = None,
    top_ships_names: list[str] | None = None,
) -> SwgohAccountData:
    ships = [ShipData(name=n, stars=5, power=50_000) for n in (top_ships_names or [])]
    data = SwgohAccountData(
        ally_code="123456789",
        player_name="TestPlayer",
        gp=gp,
        gp_characters=int(gp * 0.7),
        gp_ships=int(gp * 0.3),
        squad_rank=100,
        fleet_rank=50,
        skill_rating=8000,
    )
    data.characters = [
        CharacterData(name="Darth Vader", gear_level=13, relic_tier=7, power=50_000, stars=7),
        CharacterData(name="Darth Revan", gear_level=13, relic_tier=8, power=48_000, stars=7),
    ]
    data.ships = ships
    data.zetas = 20
    data.omicrons = 5
    data.datacrons = 10
    data.legends_unlocked = legends or []
    return data


# ------------------------------------------------------------------ #
#  Tests: determine_game_stage                                         #
# ------------------------------------------------------------------ #

class TestDetermineGameStage:
    def test_early_game_low_gp(self):
        profile = make_profile(gp=2_000_000, legends=[])
        assert determine_game_stage(profile) == GameStage.EARLY

    def test_early_game_one_legend(self):
        profile = make_profile(gp=4_999_999, legends=["GL Rey"])
        assert determine_game_stage(profile) == GameStage.EARLY

    def test_mid_game_threshold(self):
        profile = make_profile(gp=5_500_000, legends=["GL Rey", "GL JML"])
        assert determine_game_stage(profile) == GameStage.MID

    def test_late_game_all_conditions(self):
        profile = make_profile(
            gp=12_000_000,
            legends=["GL Rey", "GL JML", "GL SEE", "GL LV", "GL Leia"],
            top_ships_names=["Executor", "Leviathan", "Profundity"],
        )
        assert determine_game_stage(profile) == GameStage.LATE

    def test_late_game_requires_5_legends(self):
        """10M+ GP but only 3 legends => NOT late game"""
        profile = make_profile(
            gp=11_000_000,
            legends=["GL Rey", "GL JML", "GL SEE"],
            top_ships_names=["Executor", "Leviathan"],
        )
        assert determine_game_stage(profile) != GameStage.LATE

    def test_late_game_requires_2_top_fleets(self):
        """10M+ GP, 5 legends, but only 1 top fleet => NOT late"""
        profile = make_profile(
            gp=11_000_000,
            legends=["GL Rey", "GL JML", "GL SEE", "GL LV", "GL Leia"],
            top_ships_names=["Executor"],
        )
        assert determine_game_stage(profile) != GameStage.LATE

    def test_early_game_boundary_exactly_5m(self):
        """Exactly 5M GP with 2 legends should be MID"""
        profile = make_profile(gp=5_000_000, legends=["GL Rey", "GL JML"])
        assert determine_game_stage(profile) == GameStage.MID


# ------------------------------------------------------------------ #
#  Tests: build_analysis_prompt                                        #
# ------------------------------------------------------------------ #

class TestBuildAnalysisPrompt:
    def test_prompt_contains_ally_code(self):
        profile = make_profile()
        prompt = build_analysis_prompt(profile)
        assert "123456789" in prompt

    def test_prompt_contains_gp(self):
        profile = make_profile(gp=7_654_321)
        prompt = build_analysis_prompt(profile)
        assert "7,654,321" in prompt

    def test_prompt_contains_game_stage(self):
        profile = make_profile(gp=2_000_000)
        prompt = build_analysis_prompt(profile)
        assert "EARLY" in prompt

    def test_prompt_includes_preferences(self):
        profile = make_profile()
        prompt = build_analysis_prompt(profile, preferences="Хочу открыть GL Rey")
        assert "Хочу открыть GL Rey" in prompt

    def test_prompt_without_preferences_has_no_prefs_block(self):
        profile = make_profile()
        prompt = build_analysis_prompt(profile, preferences=None)
        assert "Пожелания игрока" not in prompt

    def test_prompt_contains_legends(self):
        profile = make_profile(legends=["GL Rey", "GL JML"])
        prompt = build_analysis_prompt(profile)
        assert "GL Rey" in prompt
        assert "GL JML" in prompt

    def test_prompt_highlights_high_relic_chars(self):
        profile = make_profile()
        profile.characters = [
            CharacterData(name="Darth Revan", gear_level=13, relic_tier=8, power=82_000, stars=7),
            CharacterData(name="GL Rey", gear_level=13, relic_tier=7, power=85_000, stars=7),
            CharacterData(name="Palpatine", gear_level=12, relic_tier=4, power=50_000, stars=7),
        ]
        prompt = build_analysis_prompt(profile)
        assert "Darth Revan" in prompt
        assert "GL Rey" in prompt


# ------------------------------------------------------------------ #
#  Tests: GptAnalyzer.analyze                                          #
# ------------------------------------------------------------------ #

class TestGptAnalyzer:
    @pytest.mark.asyncio
    async def test_analyze_returns_string(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "## Анализ\nОтличный аккаунт!"
        mock_response.usage.total_tokens = 500
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = GptAnalyzer(client=mock_client)
        profile = make_profile()
        result = await analyzer.analyze(profile)

        assert isinstance(result, str)
        assert "Анализ" in result

    @pytest.mark.asyncio
    async def test_analyze_passes_system_prompt(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test analysis"
        mock_response.usage.total_tokens = 100
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = GptAnalyzer(client=mock_client)
        await analyzer.analyze(make_profile())

        messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
        system_msgs = [m for m in messages if m["role"] == "system"]
        assert len(system_msgs) == 1
        assert "SWGOH" in system_msgs[0]["content"]

    @pytest.mark.asyncio
    async def test_analyze_includes_preferences_in_prompt(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Analysis with preferences"
        mock_response.usage.total_tokens = 200
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        analyzer = GptAnalyzer(client=mock_client)
        await analyzer.analyze(make_profile(), preferences="Хочу топ флот")

        messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
        user_msg = next(m for m in messages if m["role"] == "user")
        assert "Хочу топ флот" in user_msg["content"]

    @pytest.mark.asyncio
    async def test_analyze_uses_correct_model(self):
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "OK"
        mock_response.usage.total_tokens = 50
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch("bot.services.gpt_analyzer.settings") as mock_settings:
            mock_settings.gpt_model = "gpt-4o"
            mock_settings.gpt_max_tokens = 4096
            mock_settings.openai_api_key = "test-key"

            analyzer = GptAnalyzer(client=mock_client)
            await analyzer.analyze(make_profile())

        assert mock_client.chat.completions.create.call_args.kwargs["model"] == "gpt-4o"