import app.llm as llm
from app.core.config import Settings
from app.llm import get_configured_provider, get_provider
from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAIProvider


def test_mock_provider_is_default_and_deterministic():
    p = get_provider("mock")
    assert isinstance(p, MockLLMProvider)
    a = p.complete("email", "urgent refund please")
    b = p.complete("email", "urgent refund please")
    assert a.data == b.data
    assert a.deterministic is True


def test_configured_provider_factory_uses_local_demo_default():
    provider = get_configured_provider()
    assert isinstance(provider, MockLLMProvider)


def test_configured_provider_factory_keeps_provider_urls_separate(monkeypatch):
    settings = Settings(
        llm_provider="OPENAI",
        openai_api_key="test-key",
        openai_base_url="https://gateway.example/v1",
        ollama_base_url="http://ollama.example:11434",
        llm_model="test-model",
    )
    monkeypatch.setattr(llm, "get_settings", lambda: settings)

    provider = get_configured_provider()

    assert isinstance(provider, OpenAIProvider)
    assert provider.base_url == "https://gateway.example/v1"
    assert provider.default_model == "test-model"


def test_provider_factory_normalizes_provider_name():
    assert isinstance(get_provider("  MoCk  "), MockLLMProvider)
