"""
Tests for AIAnalyzer — mock OpenAI client.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from tests.conftest import make_account_data
from bot.services.ai_analyzer import AIAnalyzer, _build_analysis_prompt


class TestBuildAnalysisPrompt:
    def test_prompt_contains_ally_code(self):
        data = make_account_data(ally_code="123456789")
        prompt = _build_analysis_prompt(data, "")
        assert "123456789" in prompt

    def test_prompt_contains_gp(self):
        data = make_account_data(gp=4_500_000)
        prompt = _build_analysis_prompt(data, "")
        assert "4,500,000" in prompt or "4500000" in prompt

    def test_prompt_includes_preferences(self):
        data = make_account_data()
        prompt = _build_analysis_prompt(data, "хочу собрать Executor")
        assert "хочу собрать Executor" in prompt

    def test_trust_master_triggers_auto_strategy(self):
        data = make_account_data()
        prompt = _build_analysis_prompt(data, "я доверяю твоему выбору, мастер")
        assert "доверяет твоему выбору" in prompt

    def test_empty_preferences_triggers_auto_strategy(self):
        data = make_account_data()
        prompt = _build_analysis_prompt(data, "")
        assert "доверяет твоему выбору" in prompt

    def test_prompt_contains_character_names(self):
        data = make_account_data()
        prompt = _build_analysis_prompt(data, "")
        assert "Darth Vader" in prompt

    def test_prompt_contains_game_stage(self):
        data = make_account_data(gp=3_000_000)
        prompt = _build_analysis_prompt(data, "")
        stage = data.game_stage.upper()
        assert stage in prompt


@pytest.mark.asyncio
class TestAIAnalyzer:
    async def test_analyze_returns_string(self):
        analyzer = AIAnalyzer(api_key="test_key")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Это анализ твоего аккаунта!"
        mock_response.usage.total_tokens = 500

        analyzer.client = AsyncMock()
        analyzer.client.chat.completions.create = AsyncMock(return_value=mock_response)

        data = make_account_data()
        result = await analyzer.analyze(data, "")

        assert isinstance(result, str)
        assert "анализ" in result.lower()

    async def test_analyze_calls_openai_with_correct_model(self):
        analyzer = AIAnalyzer(api_key="test_key", model="gpt-4o")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test analysis"
        mock_response.usage.total_tokens = 100

        analyzer.client = AsyncMock()
        analyzer.client.chat.completions.create = AsyncMock(return_value=mock_response)

        data = make_account_data()
        await analyzer.analyze(data, "test prefs")

        call_kwargs = analyzer.client.chat.completions.create.call_args[1]
        assert call_kwargs["model"] == "gpt-4o"

    async def test_analyze_sends_system_and_user_messages(self):
        analyzer = AIAnalyzer(api_key="test_key")

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Result"
        mock_response.usage.total_tokens = 100

        analyzer.client = AsyncMock()
        analyzer.client.chat.completions.create = AsyncMock(return_value=mock_response)

        data = make_account_data()
        await analyzer.analyze(data)

        call_kwargs = analyzer.client.chat.completions.create.call_args[1]
        messages = call_kwargs["messages"]
        roles = [m["role"] for m in messages]
        assert "system" in roles
        assert "user" in roles

    async def test_analyze_with_streaming_yields_chunks(self):
        analyzer = AIAnalyzer(api_key="test_key")

        # Build mock streaming response
        chunks = ["Вот ", "твой ", "анализ!"]
        mock_chunks = []
        for text in chunks:
            chunk = MagicMock()
            chunk.choices = [MagicMock()]
            chunk.choices[0].delta = MagicMock()
            chunk.choices[0].delta.content = text
            mock_chunks.append(chunk)

        async def mock_stream():
            for c in mock_chunks:
                yield c

        analyzer.client = AsyncMock()
        analyzer.client.chat.completions.create = AsyncMock(return_value=mock_stream())

        data = make_account_data()
        result_parts = []
        async for chunk in analyzer.analyze_with_streaming(data, ""):
            result_parts.append(chunk)

        assert result_parts == chunks
        assert "".join(result_parts) == "Вот твой анализ!"
