from unittest.mock import MagicMock

import pytest

import mealie.services.openai.openai as openai_module
from mealie.core import exceptions
from mealie.schema.openai.recipe_ingredient import OpenAIIngredients
from mealie.services.openai.openai import OpenAIService


class _SettingsStub:
    OPENAI_ENABLED = True
    OPENAI_MODEL = "gpt-4o"
    OPENAI_AUDIO_MODEL = "whisper-1"
    OPENAI_WORKERS = 1
    OPENAI_SEND_DATABASE_DATA = False
    OPENAI_ENABLE_IMAGE_SERVICES = True
    OPENAI_ENABLE_TRANSCRIPTION_SERVICES = True
    OPENAI_CUSTOM_PROMPT_DIR: str | None = None
    OPENAI_BASE_URL: str | None = None
    OPENAI_API_KEY = "dummy"
    OPENAI_REQUEST_TIMEOUT = 30
    OPENAI_MAX_VALIDATION_RETRIES = 1
    OPENAI_CUSTOM_HEADERS: dict = {}
    OPENAI_CUSTOM_PARAMS: dict = {}


@pytest.fixture()
def settings_stub(tmp_path, monkeypatch):
    s = _SettingsStub()

    prompts_dir = tmp_path / "prompts"
    (prompts_dir / "recipes").mkdir(parents=True)
    default_prompt = prompts_dir / "recipes" / "parse-recipe-ingredients.txt"
    default_prompt.write_text("DEFAULT PROMPT")

    monkeypatch.setattr(OpenAIService, "PROMPTS_DIR", prompts_dir)

    def _fake_get_app_settings():
        return s

    monkeypatch.setattr(openai_module, "get_app_settings", _fake_get_app_settings)
    return s


def test_get_prompt_default_only(settings_stub):
    svc = OpenAIService()
    out = svc.get_prompt("recipes.parse-recipe-ingredients")
    assert out == "DEFAULT PROMPT"


def test_get_prompt_custom_dir_used(settings_stub, tmp_path):
    custom_dir = tmp_path / "custom"
    (custom_dir / "recipes").mkdir(parents=True)
    (custom_dir / "recipes" / "parse-recipe-ingredients.txt").write_text("CUSTOM PROMPT")

    settings_stub.OPENAI_CUSTOM_PROMPT_DIR = str(custom_dir)

    svc = OpenAIService()
    out = svc.get_prompt("recipes.parse-recipe-ingredients")
    assert out == "CUSTOM PROMPT"


def test_get_prompt_custom_empty_falls_back_to_default(settings_stub, tmp_path):
    custom_dir = tmp_path / "custom"
    (custom_dir / "recipes").mkdir(parents=True)
    (custom_dir / "recipes" / "parse-recipe-ingredients.txt").write_text("")

    settings_stub.OPENAI_CUSTOM_PROMPT_DIR = str(custom_dir)
    svc = OpenAIService()
    out = svc.get_prompt("recipes.parse-recipe-ingredients")
    assert out == "DEFAULT PROMPT"


def test_get_prompt_raises_when_no_files(settings_stub, monkeypatch):
    # Point PROMPTS_DIR to an empty temp folder (already done in fixture) but remove default file
    prompts_dir = OpenAIService.PROMPTS_DIR
    for p in prompts_dir.rglob("*.txt"):
        p.unlink()

    svc = OpenAIService()
    with pytest.raises(OSError) as ei:
        svc.get_prompt("recipes.parse-recipe-ingredients")
    assert "Unable to load prompt" in str(ei.value)


def _make_choice(text: str) -> MagicMock:
    raw = MagicMock()
    choice = MagicMock()
    choice.message.content = text
    raw.choices = [choice]
    return raw


@pytest.mark.asyncio
async def test_validation_error_triggers_retry(settings_stub, monkeypatch):
    """ADR-0003: when the first response fails Pydantic validation, the wrapper
    appends an assistant + feedback turn and retries. The second valid response
    is returned to the caller; the call count is exactly 2."""
    bad = _make_choice('{"ingredients": [{"food": 42}]}')  # quantity-coerce ok, food=int → ValidationError
    good = _make_choice('{"ingredients":[{"quantity":2,"unit":"cups","food":"flour","note":""}]}')

    sequence = [bad, good]
    captured_messages: list[list[dict]] = []

    async def mock_raw(self, messages, response_schema):
        captured_messages.append(list(messages))
        return sequence.pop(0)

    monkeypatch.setattr(OpenAIService, "_get_raw_response", mock_raw)

    svc = OpenAIService()
    result = await svc.get_response("system prompt", "parse this", response_schema=OpenAIIngredients)

    assert isinstance(result, OpenAIIngredients)
    assert result.ingredients[0].food == "flour"
    assert len(captured_messages) == 2, "expected one retry after the initial bad response"
    # Retry message thread carries the bad assistant content plus a feedback user turn
    second_call = captured_messages[1]
    roles = [m["role"] for m in second_call]
    assert roles == ["system", "user", "assistant", "user"]
    assert "failed schema validation" in second_call[-1]["content"]


@pytest.mark.asyncio
async def test_validation_retry_exhaustion_raises_typed_error(settings_stub, monkeypatch):
    """With max_validation_retries=0, a single bad response surfaces as OpenAIServiceError —
    operators with strict cost ceilings can opt out of retry (ADR-0003)."""
    settings_stub.OPENAI_MAX_VALIDATION_RETRIES = 0
    bad = _make_choice('{"ingredients": [{"food": 42}]}')

    async def mock_raw(self, messages, response_schema):
        return bad

    monkeypatch.setattr(OpenAIService, "_get_raw_response", mock_raw)

    svc = OpenAIService()
    with pytest.raises(exceptions.OpenAIServiceError) as ei:
        await svc.get_response("system", "parse", response_schema=OpenAIIngredients)
    assert "validation after 1 attempts" in str(ei.value)


@pytest.mark.asyncio
async def test_no_choices_returns_none(settings_stub, monkeypatch):
    """A response with an empty choices list returns None — preserved from pre-step-2.4."""
    empty = MagicMock()
    empty.choices = []

    async def mock_raw(self, messages, response_schema):
        return empty

    monkeypatch.setattr(OpenAIService, "_get_raw_response", mock_raw)

    svc = OpenAIService()
    result = await svc.get_response("system", "parse", response_schema=OpenAIIngredients)
    assert result is None
